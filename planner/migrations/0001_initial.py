from django.conf import settings
import django.core.validators
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    initial = True
    dependencies = [migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(
            name="DemoWorkspace",
            fields=[
                ("session_key", models.CharField(max_length=64, primary_key=True, serialize=False)),
                ("last_active_at", models.DateTimeField(auto_now=True)),
                ("expires_at", models.DateTimeField(db_index=True)),
            ],
        ),
        migrations.CreateModel(
            name="MenuCategory",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=60, unique=True)),
                ("description", models.CharField(blank=True, default="", max_length=180)),
            ],
        ),
        migrations.CreateModel(
            name="Ingredient",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("session_key", models.CharField(db_index=True, max_length=64)),
                ("name", models.CharField(max_length=80)),
                ("unit", models.CharField(default="kg", max_length=20)),
                ("current_stock", models.FloatField(default=0.0, validators=[django.core.validators.MinValueValidator(0.0)])),
                ("reorder_level", models.FloatField(default=5.0, validators=[django.core.validators.MinValueValidator(0.0)])),
                ("unit_cost", models.FloatField(default=50.0, validators=[django.core.validators.MinValueValidator(0.0)])),
                ("expiry_date", models.DateField(blank=True, null=True)),
            ],
            options={"ordering": ["name"], "unique_together": {("session_key", "name")}},
        ),
        migrations.AddConstraint(
            model_name="ingredient",
            constraint=models.CheckConstraint(condition=models.Q(("current_stock__gte", 0.0)), name="ingredient_non_negative_stock"),
        ),
        migrations.CreateModel(
            name="MenuItem",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("session_key", models.CharField(db_index=True, max_length=64)),
                ("name", models.CharField(max_length=80)),
                ("cost_per_meal", models.FloatField(validators=[django.core.validators.MinValueValidator(0.01)])),
                ("selling_price", models.FloatField(validators=[django.core.validators.MinValueValidator(0.01)])),
                ("is_active", models.BooleanField(default=True)),
                ("category", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="planner.menucategory")),
            ],
            options={"ordering": ["name"], "unique_together": {("session_key", "name")}},
        ),
        migrations.CreateModel(
            name="StockMovement",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("session_key", models.CharField(db_index=True, max_length=64)),
                ("movement_type", models.CharField(choices=[("purchase", "Purchase"), ("consumption", "Consumption"), ("adjustment", "Adjustment"), ("expired_discard", "Expired / Discarded")], max_length=24)),
                ("quantity_delta", models.FloatField()),
                ("total_cost", models.FloatField(default=0.0)),
                ("note", models.CharField(blank=True, default="", max_length=180)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("ingredient", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="movements", to="planner.ingredient")),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.CreateModel(
            name="DailyPrepRecord",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("session_key", models.CharField(db_index=True, max_length=64)),
                ("record_date", models.DateField(db_index=True)),
                ("expected_attendance", models.PositiveIntegerField()),
                ("actual_attendance", models.PositiveIntegerField()),
                ("prepared_meals", models.PositiveIntegerField()),
                ("consumed_meals", models.PositiveIntegerField()),
                ("discarded_meals", models.PositiveIntegerField(default=0)),
                ("cost_per_meal", models.FloatField(validators=[django.core.validators.MinValueValidator(0.01)])),
                ("predicted_meals", models.PositiveIntegerField(blank=True, null=True)),
                ("notes", models.CharField(blank=True, default="", max_length=200)),
                ("is_demo", models.BooleanField(default=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL)),
                ("menu_item", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="planner.menuitem")),
            ],
            options={"ordering": ["-record_date", "-id"]},
        ),
        migrations.AddConstraint(
            model_name="dailypreprecord",
            constraint=models.CheckConstraint(condition=models.Q(("consumed_meals__lte", models.F("prepared_meals"))), name="consumed_lte_prepared"),
        ),
        migrations.CreateModel(
            name="RecipeItem",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("quantity_per_meal", models.FloatField(validators=[django.core.validators.MinValueValidator(0.0001)])),
                ("ingredient", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to="planner.ingredient")),
                ("menu_item", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="recipe_items", to="planner.menuitem")),
            ],
            options={"unique_together": {("menu_item", "ingredient")}},
        ),
    ]
