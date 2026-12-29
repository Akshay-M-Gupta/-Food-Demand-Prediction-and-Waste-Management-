"""FoodWise views: operations, inventory, demand forecasting, auth, live demo & APIs."""
from datetime import date, timedelta
import io
import csv
import json
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.db import transaction
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from .dataset import COLUMN_DESCRIPTIONS, load_metadata, parse_operational_csv, query_real_records
from .forecasting import forecast_demand, study
from .forms import DemandForecastForm, PrepRecordForm, StockMovementForm, UploadCSVForm
from .models import DailyPrepRecord, Ingredient, MenuCategory, MenuItem, StockMovement
from .reports import build_operations_csv, build_operations_pdf
from .services import apply_stock_movement, compute_operations_summary, ensure_workspace_seeded, get_workspace_key, plan_recipe_ingredients


@require_GET
def health(request):
    return JsonResponse({"status": "ok", "app": "FoodWise", "version": "2.0.0"})


@require_GET
def dashboard(request):
    key, is_demo = get_workspace_key(request)
    _, _, ml_meta = study()
    ds_meta = load_metadata()

    q = request.GET.get("q", "").strip()
    cat_filter = request.GET.get("category", "all")

    records_qs = DailyPrepRecord.objects.filter(session_key=key).select_related("menu_item", "menu_item__category")
    if cat_filter != "all":
        records_qs = records_qs.filter(menu_item__category__name=cat_filter)
    if q:
        records_qs = records_qs.filter(menu_item__name__icontains=q)
    records = list(records_qs)

    ingredients = list(Ingredient.objects.filter(session_key=key))
    movements = list(StockMovement.objects.filter(session_key=key).select_related("ingredient")[:25])
    menu_items = list(MenuItem.objects.filter(session_key=key).select_related("category"))
    categories = list(MenuCategory.objects.all())
    summary = compute_operations_summary(records, ingredients, movements)

    # Chart series (up to 14 recent records chronological)
    recent = list(reversed(records[:14]))
    peak = max(1, *(max(r.prepared_meals, r.consumed_meals) for r in recent)) if recent else 1
    chart = [
        {
            "label": f"{r.record_date.strftime('%m-%d')} {r.menu_item.name[:10]}",
            "prepared_pct": round(100 * r.prepared_meals / peak, 1),
            "consumed_pct": round(100 * r.consumed_meals / peak, 1),
            "prepared": r.prepared_meals,
            "consumed": r.consumed_meals,
            "leftover": r.leftover_meals,
        }
        for r in recent
    ]

    forecast_form = DemandForecastForm(
        categories=ml_meta["categories"],
        cuisines=ml_meta["cuisines"],
        center_types=ml_meta["center_types"],
        menu_items=menu_items,
    )
    prep_form = PrepRecordForm(session_key=key, initial={"record_date": date.today()})
    stock_form = StockMovementForm(session_key=key)
    upload_form = UploadCSVForm()

    forecast_result = request.session.pop("fw_last_forecast", None)
    recipe_plan = request.session.pop("fw_last_recipe_plan", None)

    return render(
        request,
        "planner/dashboard.html",
        {
            "is_demo": is_demo,
            "summary": summary,
            "records": records,
            "ingredients": ingredients,
            "movements": movements,
            "menu_items": menu_items,
            "categories": categories,
            "chart": chart,
            "forecast_form": forecast_form,
            "prep_form": prep_form,
            "stock_form": stock_form,
            "upload_form": upload_form,
            "forecast_result": forecast_result,
            "recipe_plan": recipe_plan,
            "ml_meta": ml_meta,
            "ds_meta": ds_meta,
            "q": q,
            "cat_filter": cat_filter,
        },
    )


@require_POST
def demo_start(request):
    if request.user.is_authenticated:
        logout(request)
    key, _ = get_workspace_key(request)
    ensure_workspace_seeded(key, is_demo=True)
    messages.success(request, "Isolated Try Live Demo workspace is active (auto-expires after 2h inactivity).")
    return redirect("dashboard")


@require_POST
def demo_reset(request):
    key, is_demo = get_workspace_key(request)
    ensure_workspace_seeded(key, is_demo=is_demo, force_reset=True)
    messages.success(request, "Workspace reset to clean demonstration records.")
    return redirect("dashboard")


@require_POST
def forecast(request):
    key, _ = get_workspace_key(request)
    _, _, ml_meta = study()
    menu_items = list(MenuItem.objects.filter(session_key=key))
    form = DemandForecastForm(
        request.POST,
        categories=ml_meta["categories"],
        cuisines=ml_meta["cuisines"],
        center_types=ml_meta["center_types"],
        menu_items=menu_items,
    )
    if form.is_valid():
        res = forecast_demand(form.cleaned_data)
        request.session["fw_last_forecast"] = res
        mid = form.cleaned_data.get("menu_item_id")
        if mid:
            item = MenuItem.objects.filter(id=int(mid), session_key=key).first()
            if item:
                request.session["fw_last_recipe_plan"] = {
                    "menu_item": item.name,
                    "planned_meals": res["recommended_daily_prep"],
                    "items": plan_recipe_ingredients(item, res["recommended_daily_prep"]),
                }
        messages.success(request, f"Forecast generated: {res['predicted_orders']} weekly orders (~{res['recommended_daily_prep']} meals/day).")
    else:
        messages.error(request, "Please check your forecast input fields.")
    return redirect("dashboard")


@require_POST
def add_prep_record(request):
    key, is_demo = get_workspace_key(request)
    form = PrepRecordForm(request.POST, session_key=key)
    if form.is_valid():
        rec = form.save(commit=False)
        rec.session_key = key
        rec.is_demo = is_demo
        if request.user.is_authenticated:
            rec.created_by = request.user
        rec.save()
        messages.success(
            request,
            f"Saved record: {rec.prepared_meals} prepared, {rec.consumed_meals} consumed, "
            f"{rec.leftover_meals} leftover ({rec.leftover_pct}%, INR {rec.leftover_cost:.2f}).",
        )
    else:
        messages.error(request, "; ".join(str(e) for errs in form.errors.values() for e in errs))
    return redirect("dashboard")


@require_http_methods(["GET", "POST"])
def edit_prep_record(request, record_id: int):
    key, _ = get_workspace_key(request)
    rec = get_object_or_404(DailyPrepRecord, id=record_id, session_key=key)
    if request.method == "POST":
        form = PrepRecordForm(request.POST, instance=rec, session_key=key)
        if form.is_valid():
            form.save()
            messages.success(request, "Preparation record updated.")
            return redirect("dashboard")
    else:
        form = PrepRecordForm(instance=rec, session_key=key)
    return render(request, "planner/edit_record.html", {"form": form, "record": rec})


@require_POST
def stock_move(request):
    key, _ = get_workspace_key(request)
    form = StockMovementForm(request.POST, session_key=key)
    if form.is_valid():
        try:
            ing = apply_stock_movement(
                session_key=key,
                ingredient_id=form.cleaned_data["ingredient"].id,
                movement_type=form.cleaned_data["movement_type"],
                quantity=form.cleaned_data["quantity"],
                note=form.cleaned_data["note"],
            )
            messages.success(request, f"Updated {ing.name} stock to {ing.current_stock} {ing.unit}.")
        except ValueError as exc:
            messages.error(request, str(exc))
    else:
        messages.error(request, "Invalid stock movement input.")
    return redirect("dashboard")


@require_POST
def upload_csv(request):
    key, is_demo = get_workspace_key(request)
    form = UploadCSVForm(request.POST, request.FILES)
    if form.is_valid():
        f = form.cleaned_data["file"]
        try:
            rows = parse_operational_csv(f.read())
            default_cat, _ = MenuCategory.objects.get_or_create(name="Rice Bowl")
            with transaction.atomic():
                for row in rows:
                    cat, _ = MenuCategory.objects.get_or_create(name=row["category"] or default_cat.name)
                    item, _ = MenuItem.objects.get_or_create(
                        session_key=key,
                        name=row["menu_item"],
                        defaults={"category": cat, "cost_per_meal": row["cost_per_meal"], "selling_price": round(row["cost_per_meal"] * 1.8, 2)},
                    )
                    DailyPrepRecord.objects.create(
                        session_key=key,
                        record_date=row["record_date"],
                        menu_item=item,
                        expected_attendance=row["expected_attendance"],
                        actual_attendance=row["actual_attendance"],
                        prepared_meals=row["prepared_meals"],
                        consumed_meals=row["consumed_meals"],
                        discarded_meals=row["discarded_meals"],
                        cost_per_meal=row["cost_per_meal"],
                        is_demo=is_demo,
                    )
            messages.success(request, f"Imported {len(rows)} operational record(s) from CSV.")
        except ValueError as exc:
            messages.error(request, str(exc))
    else:
        messages.error(request, "Please upload a valid CSV file.")
    return redirect("dashboard")


@require_GET
def sample_csv(request):
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["date", "menu_item", "category", "expected_attendance", "actual_attendance", "prepared_meals", "consumed_meals", "discarded_meals", "cost_per_meal"])
    w.writerow([date.today().isoformat(), "Veg Masala Rice Bowl", "Rice Bowl", 210, 195, 200, 150, 10, 40])
    resp = HttpResponse(buf.getvalue().encode("utf-8"), content_type="text/csv")
    resp["Content-Disposition"] = "attachment; filename=foodwise_operations_sample.csv"
    return resp


@require_GET
def export_csv(request):
    key, _ = get_workspace_key(request)
    records = list(DailyPrepRecord.objects.filter(session_key=key).select_related("menu_item", "menu_item__category"))
    resp = HttpResponse(build_operations_csv(records), content_type="text/csv")
    resp["Content-Disposition"] = "attachment; filename=foodwise_operations_report.csv"
    return resp


@require_GET
def export_pdf(request):
    key, _ = get_workspace_key(request)
    records = list(DailyPrepRecord.objects.filter(session_key=key).select_related("menu_item", "menu_item__category"))
    ingredients = list(Ingredient.objects.filter(session_key=key))
    movements = list(StockMovement.objects.filter(session_key=key))
    summary = compute_operations_summary(records, ingredients, movements)
    resp = HttpResponse(build_operations_pdf(summary, records), content_type="application/pdf")
    resp["Content-Disposition"] = "attachment; filename=foodwise_operations_report.pdf"
    return resp


# ----------------------------
# Manager Authentication
# ----------------------------

@require_http_methods(["GET", "POST"])
def manager_register(request):
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        email = request.POST.get("email", "").strip()
        password = request.POST.get("password", "")
        if len(username) < 3 or len(password) < 8:
            messages.error(request, "Username (3+ chars) and password (8+ chars) are required.")
        elif User.objects.filter(username=username).exists():
            messages.error(request, "Username is already taken.")
        else:
            user = User.objects.create_user(username=username, email=email, password=password)
            login(request, user)
            get_workspace_key(request)
            messages.success(request, f"Manager account '{username}' created.")
            return redirect("dashboard")
    return render(request, "planner/auth.html", {"mode": "register"})


@require_http_methods(["GET", "POST"])
def manager_login(request):
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        user = authenticate(request, username=username, password=password)
        if user:
            login(request, user)
            get_workspace_key(request)
            messages.success(request, f"Signed in as manager {user.username}.")
            return redirect("dashboard")
        messages.error(request, "Invalid username or password.")
    return render(request, "planner/auth.html", {"mode": "login"})


@require_POST
def manager_logout(request):
    logout(request)
    messages.info(request, "Signed out of manager account.")
    return redirect("dashboard")


# ----------------------------
# Dataset Explorer, Methodology & API
# ----------------------------

@require_GET
def dataset_explorer(request):
    ds_meta = load_metadata()
    q = request.GET.get("q", "").strip()
    cat = request.GET.get("category", "all")
    page = int(request.GET.get("page", "1") or 1)
    result = query_real_records(search=q, category=cat, page=page, per_page=20)
    return render(
        request,
        "planner/dataset.html",
        {"ds_meta": ds_meta, "columns": COLUMN_DESCRIPTIONS, "result": result, "q": q, "category": cat},
    )


@require_GET
def methodology(request):
    _, _, ml_meta = study()
    ds_meta = load_metadata()
    return render(request, "planner/methodology.html", {"ml_meta": ml_meta, "ds_meta": ds_meta})


@require_GET
def api_models(request):
    _, _, ml_meta = study()
    ds_meta = load_metadata()
    return JsonResponse({"dataset": ds_meta["name"], "license": ds_meta["license"], **ml_meta})


@csrf_exempt
@require_POST
def api_forecast(request):
    try:
        payload = json.loads(request.body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return JsonResponse({"error": "Expected valid JSON body"}, status=400)
    if not isinstance(payload, dict) or "base_price" not in payload or "checkout_price" not in payload:
        return JsonResponse({"error": "Provide base_price and checkout_price"}, status=400)
    try:
        res = forecast_demand(payload)
    except (TypeError, ValueError) as exc:
        return JsonResponse({"error": str(exc)}, status=400)
    return JsonResponse(res)
