"""Relational database models for canteen menu, daily prep/leftover/waste, ingredients, and recipes."""
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import CheckConstraint, F, Q


class MenuCategory(models.Model):
    name = models.CharField(max_length=60, unique=True)
    description = models.CharField(max_length=180, blank=True, default="")

    def __str__(self) -> str:
        return self.name


class MenuItem(models.Model):
    session_key = models.CharField(max_length=64, db_index=True)
    category = models.ForeignKey(MenuCategory, on_delete=models.PROTECT)
    name = models.CharField(max_length=80)
    cost_per_meal = models.FloatField(validators=[MinValueValidator(0.01)])
    selling_price = models.FloatField(validators=[MinValueValidator(0.01)])
    is_active = models.BooleanField(default=True)

    class Meta:
        unique_together = [("session_key", "name")]
        ordering = ["name"]

    def __str__(self) -> str:
        return f"{self.name} (₹{self.cost_per_meal:.0f})"


class Ingredient(models.Model):
    session_key = models.CharField(max_length=64, db_index=True)
    name = models.CharField(max_length=80)
    unit = models.CharField(max_length=20, default="kg")
    current_stock = models.FloatField(default=0.0, validators=[MinValueValidator(0.0)])
    reorder_level = models.FloatField(default=5.0, validators=[MinValueValidator(0.0)])
    unit_cost = models.FloatField(default=50.0, validators=[MinValueValidator(0.0)])
    expiry_date = models.DateField(null=True, blank=True)

    class Meta:
        unique_together = [("session_key", "name")]
        constraints = [
            CheckConstraint(condition=Q(current_stock__gte=0.0), name="ingredient_non_negative_stock"),
        ]
        ordering = ["name"]

    @property
    def is_low_stock(self) -> bool:
        return self.current_stock <= self.reorder_level

    def __str__(self) -> str:
        return f"{self.name} ({self.current_stock} {self.unit})"


class RecipeItem(models.Model):
    menu_item = models.ForeignKey(MenuItem, on_delete=models.CASCADE, related_name="recipe_items")
    ingredient = models.ForeignKey(Ingredient, on_delete=models.CASCADE)
    quantity_per_meal = models.FloatField(validators=[MinValueValidator(0.0001)])

    class Meta:
        unique_together = [("menu_item", "ingredient")]


class StockMovement(models.Model):
    TYPES = [
        ("purchase", "Purchase"),
        ("consumption", "Consumption"),
        ("adjustment", "Adjustment"),
        ("expired_discard", "Expired / Discarded"),
    ]
    session_key = models.CharField(max_length=64, db_index=True)
    ingredient = models.ForeignKey(Ingredient, on_delete=models.CASCADE, related_name="movements")
    movement_type = models.CharField(max_length=24, choices=TYPES)
    quantity_delta = models.FloatField()
    total_cost = models.FloatField(default=0.0)
    note = models.CharField(max_length=180, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class DailyPrepRecord(models.Model):
    session_key = models.CharField(max_length=64, db_index=True)
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    record_date = models.DateField(db_index=True)
    menu_item = models.ForeignKey(MenuItem, on_delete=models.PROTECT)
    expected_attendance = models.PositiveIntegerField()
    actual_attendance = models.PositiveIntegerField()
    prepared_meals = models.PositiveIntegerField()
    consumed_meals = models.PositiveIntegerField()
    discarded_meals = models.PositiveIntegerField(default=0)
    cost_per_meal = models.FloatField(validators=[MinValueValidator(0.01)])
    predicted_meals = models.PositiveIntegerField(null=True, blank=True)
    notes = models.CharField(max_length=200, blank=True, default="")
    is_demo = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            CheckConstraint(condition=Q(consumed_meals__lte=F("prepared_meals")), name="consumed_lte_prepared"),
        ]
        ordering = ["-record_date", "-id"]

    @property
    def leftover_meals(self) -> int:
        return max(0, self.prepared_meals - self.consumed_meals)

    @property
    def leftover_cost(self) -> float:
        return round(self.leftover_meals * self.cost_per_meal, 2)

    @property
    def discarded_cost(self) -> float:
        return round(self.discarded_meals * self.cost_per_meal, 2)

    @property
    def prep_cost(self) -> float:
        return round(self.prepared_meals * self.cost_per_meal, 2)

    @property
    def leftover_pct(self) -> float:
        return round(100.0 * self.leftover_meals / self.prepared_meals, 2) if self.prepared_meals else 0.0

    @property
    def discarded_pct(self) -> float:
        return round(100.0 * self.discarded_meals / self.prepared_meals, 2) if self.prepared_meals else 0.0


class DemoWorkspace(models.Model):
    session_key = models.CharField(max_length=64, primary_key=True)
    last_active_at = models.DateTimeField(auto_now=True)
    expires_at = models.DateTimeField(db_index=True)
