"""Transactional services, isolated demo seeding, recipe planning, and waste analytics."""
from datetime import date, timedelta
import secrets
from django.db import transaction
from django.utils import timezone
from .models import DailyPrepRecord, DemoWorkspace, Ingredient, MenuCategory, MenuItem, RecipeItem, StockMovement


def cleanup_expired_demos() -> int:
    now = timezone.now()
    expired_keys = list(
        DemoWorkspace.objects.filter(expires_at__lt=now).values_list("session_key", flat=True)
    )
    if not expired_keys:
        return 0
    with transaction.atomic():
        DailyPrepRecord.objects.filter(session_key__in=expired_keys).delete()
        StockMovement.objects.filter(session_key__in=expired_keys).delete()
        MenuItem.objects.filter(session_key__in=expired_keys).delete()
        Ingredient.objects.filter(session_key__in=expired_keys).delete()
        DemoWorkspace.objects.filter(session_key__in=expired_keys).delete()
    return len(expired_keys)


def get_workspace_key(request) -> tuple[str, bool]:
    """Return isolated workspace key: manager user key when logged in, else per-visitor demo session key."""
    cleanup_expired_demos()
    if request.user.is_authenticated:
        key = f"mgr-{request.user.id}"
        is_demo = False
    else:
        key = request.session.get("fw_demo_key")
        if not key:
            key = f"fw-demo-{secrets.token_hex(8)}"
            request.session["fw_demo_key"] = key
        is_demo = True
        DemoWorkspace.objects.update_or_create(
            session_key=key,
            defaults={"expires_at": timezone.now() + timedelta(hours=2)},
        )
    ensure_workspace_seeded(key, is_demo=is_demo)
    return key, is_demo


def ensure_workspace_seeded(key: str, *, is_demo: bool = True, force_reset: bool = False) -> None:
    if force_reset:
        with transaction.atomic():
            DailyPrepRecord.objects.filter(session_key=key).delete()
            StockMovement.objects.filter(session_key=key).delete()
            MenuItem.objects.filter(session_key=key).delete()
            Ingredient.objects.filter(session_key=key).delete()

    if MenuItem.objects.filter(session_key=key).exists():
        return

    with transaction.atomic():
        cats = {}
        for cname, cdesc in [
            ("Rice Bowl", "Main grain and curry bowls"),
            ("Sandwich", "Freshly prepared canteen sandwiches"),
            ("Beverages", "Hot and cold beverages"),
            ("Salad", "Fresh seasonal bowls"),
        ]:
            cat, _ = MenuCategory.objects.get_or_create(name=cname, defaults={"description": cdesc})
            cats[cname] = cat

        rice_bowl = MenuItem.objects.create(session_key=key, category=cats["Rice Bowl"], name="Veg Masala Rice Bowl", cost_per_meal=40.0, selling_price=75.0)
        sandwich = MenuItem.objects.create(session_key=key, category=cats["Sandwich"], name="Grilled Paneer Sandwich", cost_per_meal=35.0, selling_price=65.0)
        salad = MenuItem.objects.create(session_key=key, category=cats["Salad"], name="Sprouts Protein Salad", cost_per_meal=30.0, selling_price=60.0)

        today = date.today()
        rice = Ingredient.objects.create(session_key=key, name="Basmati Rice", unit="kg", current_stock=42.0, reorder_level=15.0, unit_cost=72.0, expiry_date=today + timedelta(days=45))
        paneer = Ingredient.objects.create(session_key=key, name="Fresh Paneer", unit="kg", current_stock=6.0, reorder_level=8.0, unit_cost=340.0, expiry_date=today + timedelta(days=3))
        veggies = Ingredient.objects.create(session_key=key, name="Mixed Vegetables", unit="kg", current_stock=18.0, reorder_level=10.0, unit_cost=60.0, expiry_date=today + timedelta(days=4))
        bread = Ingredient.objects.create(session_key=key, name="Whole Wheat Bread", unit="loaf", current_stock=12.0, reorder_level=15.0, unit_cost=40.0, expiry_date=today + timedelta(days=2))

        RecipeItem.objects.create(menu_item=rice_bowl, ingredient=rice, quantity_per_meal=0.18)
        RecipeItem.objects.create(menu_item=rice_bowl, ingredient=veggies, quantity_per_meal=0.12)
        RecipeItem.objects.create(menu_item=sandwich, ingredient=paneer, quantity_per_meal=0.10)
        RecipeItem.objects.create(menu_item=sandwich, ingredient=bread, quantity_per_meal=0.25)
        RecipeItem.objects.create(menu_item=salad, ingredient=veggies, quantity_per_meal=0.15)

        StockMovement.objects.create(session_key=key, ingredient=rice, movement_type="purchase", quantity_delta=42.0, total_cost=3024.0, note="Demo initial stock")
        StockMovement.objects.create(session_key=key, ingredient=paneer, movement_type="purchase", quantity_delta=6.0, total_cost=2040.0, note="Demo initial stock")

        # Seed 7 days of realistic fictional demonstration canteen logs (including the 200/150/40 reference case!)
        samples = [
            (today - timedelta(days=1), rice_bowl, 210, 195, 200, 150, 10, 40.0, 190, "Regular lunch service; 40 leftover meals repurposed, 10 discarded."),
            (today - timedelta(days=2), sandwich, 150, 142, 160, 140, 5, 35.0, 155, "Afternoon snack batch."),
            (today - timedelta(days=3), salad, 110, 105, 115, 105, 2, 30.0, 112, "Well-matched preparation."),
            (today - timedelta(days=4), rice_bowl, 220, 212, 225, 210, 4, 40.0, 215, "High attendance day."),
            (today - timedelta(days=5), sandwich, 140, 130, 145, 128, 6, 35.0, 138, "Moderate leftover tracked."),
            (today - timedelta(days=6), rice_bowl, 180, 175, 185, 172, 3, 40.0, 180, "Baseline service."),
        ]
        for rdate, item, exp_att, act_att, prep, cons, disc, cost, pred, note in samples:
            DailyPrepRecord.objects.create(
                session_key=key,
                record_date=rdate,
                menu_item=item,
                expected_attendance=exp_att,
                actual_attendance=act_att,
                prepared_meals=prep,
                consumed_meals=cons,
                discarded_meals=disc,
                cost_per_meal=cost,
                predicted_meals=pred,
                notes=note,
                is_demo=is_demo,
            )


def apply_stock_movement(*, session_key: str, ingredient_id: int, movement_type: str, quantity: float, note: str = "") -> Ingredient:
    if quantity <= 0:
        raise ValueError("Quantity must be greater than zero.")
    with transaction.atomic():
        ing = Ingredient.objects.select_for_update().get(id=ingredient_id, session_key=session_key)
        delta = quantity if movement_type == "purchase" else -quantity
        if movement_type == "adjustment":
            # Adjustment can be positive via note/type or explicit signed amount; keep safe non-negative guard
            new_stock = round(ing.current_stock + delta, 3)
        else:
            new_stock = round(ing.current_stock + delta, 3)
        if new_stock < 0:
            raise ValueError(f"Insufficient stock for {ing.name}: available {ing.current_stock} {ing.unit}, requested deduction {quantity} {ing.unit}.")
        ing.current_stock = new_stock
        ing.save(update_fields=["current_stock"])
        StockMovement.objects.create(
            session_key=session_key,
            ingredient=ing,
            movement_type=movement_type,
            quantity_delta=round(delta, 3),
            total_cost=round(abs(delta) * ing.unit_cost, 2) if movement_type == "purchase" else 0.0,
            note=note[:180],
        )
        return ing


def compute_operations_summary(records: list[DailyPrepRecord], ingredients: list[Ingredient], movements: list[StockMovement]) -> dict:
    total_prepared = sum(r.prepared_meals for r in records)
    total_consumed = sum(r.consumed_meals for r in records)
    total_leftover = sum(r.leftover_meals for r in records)
    total_discarded = sum(r.discarded_meals for r in records)
    total_prep_cost = round(sum(r.prep_cost for r in records), 2)
    total_leftover_cost = round(sum(r.leftover_cost for r in records), 2)
    total_discarded_cost = round(sum(r.discarded_cost for r in records), 2)
    leftover_pct = round(100.0 * total_leftover / total_prepared, 2) if total_prepared else 0.0
    discarded_pct = round(100.0 * total_discarded / total_prepared, 2) if total_prepared else 0.0
    purchase_expense = round(sum(m.total_cost for m in movements if m.movement_type == "purchase"), 2)
    low_stock_count = sum(1 for i in ingredients if i.is_low_stock)
    today = date.today()
    expiring_soon = [i for i in ingredients if i.expiry_date and i.expiry_date <= today + timedelta(days=5)]
    return {
        "record_count": len(records),
        "total_prepared": total_prepared,
        "total_consumed": total_consumed,
        "total_leftover": total_leftover,
        "total_discarded": total_discarded,
        "total_prep_cost": total_prep_cost,
        "total_leftover_cost": total_leftover_cost,
        "total_discarded_cost": total_discarded_cost,
        "leftover_pct": leftover_pct,
        "discarded_pct": discarded_pct,
        "purchase_expense": purchase_expense,
        "low_stock_count": low_stock_count,
        "expiring_soon_count": len(expiring_soon),
    }


def plan_recipe_ingredients(menu_item: MenuItem, planned_meals: int) -> list[dict]:
    plan = []
    for ri in menu_item.recipe_items.select_related("ingredient").all():
        req = round(ri.quantity_per_meal * planned_meals, 2)
        avail = round(ri.ingredient.current_stock, 2)
        shortfall = round(max(0.0, req - avail), 2)
        plan.append(
            {
                "ingredient": ri.ingredient.name,
                "unit": ri.ingredient.unit,
                "required": req,
                "available": avail,
                "shortfall": shortfall,
                "est_purchase_cost": round(shortfall * ri.ingredient.unit_cost, 2),
            }
        )
    return plan
