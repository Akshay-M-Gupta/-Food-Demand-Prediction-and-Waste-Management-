from datetime import date
import json
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase
from django.urls import reverse

from .dataset import load_metadata, load_real_records, parse_operational_csv
from .forecasting import forecast_demand, study
from .models import DailyPrepRecord, Ingredient, MenuCategory, MenuItem
from .services import apply_stock_movement, compute_operations_summary, plan_recipe_ingredients


class FoodWiseTests(TestCase):
    def test_real_dataset_and_chronological_ml(self):
        records = load_real_records()
        meta = load_metadata()
        self.assertEqual(len(records), 2030)
        self.assertEqual(meta["selected_records"], 2030)

        _, _, ml_meta = study()
        self.assertEqual(ml_meta["total"], 2030)
        self.assertEqual(ml_meta["train"] + ml_meta["validation"] + ml_meta["test"], 2030)
        self.assertEqual(len(ml_meta["results"]), 4)
        self.assertEqual(ml_meta["winner"], min(ml_meta["results"], key=lambda r: r["validation_mae"])["name"])

        pred = forecast_demand({
            "week": 146,
            "category": ml_meta["categories"][0],
            "cuisine": ml_meta["cuisines"][0],
            "center_type": ml_meta["center_types"][0],
            "op_area": 4.0,
            "base_price": 250.0,
            "checkout_price": 220.0,
            "emailer_for_promotion": 1,
            "homepage_featured": 0,
        })
        self.assertGreaterEqual(pred["predicted_orders"], 0)
        self.assertEqual(len(pred["seven_day_projection"]), 7)

    def test_mandatory_leftover_and_cost_calculation(self):
        """Verify 200 prepared, 150 consumed, INR 40/meal => 50 leftover, INR 2,000, 25% consistently."""
        cat = MenuCategory.objects.create(name="Test Rice")
        item = MenuItem.objects.create(session_key="calc-test", category=cat, name="Test Meal", cost_per_meal=40.0, selling_price=80.0)
        rec = DailyPrepRecord.objects.create(
            session_key="calc-test",
            record_date=date(2026, 12, 29),
            menu_item=item,
            expected_attendance=200,
            actual_attendance=150,
            prepared_meals=200,
            consumed_meals=150,
            discarded_meals=10,
            cost_per_meal=40.0,
        )
        self.assertEqual(rec.leftover_meals, 50)
        self.assertEqual(rec.leftover_cost, 2000.0)
        self.assertEqual(rec.leftover_pct, 25.0)
        self.assertEqual(rec.discarded_cost, 400.0)

        summary = compute_operations_summary([rec], [], [])
        self.assertEqual(summary["total_leftover"], 50)
        self.assertEqual(summary["total_leftover_cost"], 2000.0)
        self.assertEqual(summary["leftover_pct"], 25.0)

    def test_inventory_prevents_negative_stock(self):
        ing = Ingredient.objects.create(session_key="inv-test", name="Lentils", unit="kg", current_stock=10.0, reorder_level=3.0, unit_cost=90.0)
        updated = apply_stock_movement(session_key="inv-test", ingredient_id=ing.id, movement_type="consumption", quantity=4.0, note="Used")
        self.assertEqual(updated.current_stock, 6.0)
        with self.assertRaises(ValueError):
            apply_stock_movement(session_key="inv-test", ingredient_id=ing.id, movement_type="consumption", quantity=8.0, note="Too much")
        ing.refresh_from_db()
        self.assertEqual(ing.current_stock, 6.0)

    def test_dashboard_demo_isolation_reports_and_api(self):
        c1 = Client()
        c2 = Client()
        self.assertEqual(c1.get(reverse("health")).json()["status"], "ok")
        r1 = c1.get(reverse("dashboard"))
        self.assertEqual(r1.status_code, 200)
        # Seeded sample includes 200 prepared, 150 consumed, 50 leftover, 25.0%, 2000.00
        self.assertContains(r1, "2000.00")
        self.assertContains(r1, "25.0%")

        # Add a custom prep record in c1; verify c2 does NOT see it
        item = MenuItem.objects.filter(session_key=c1.session["fw_demo_key"]).first()
        c1.post(
            reverse("add_prep"),
            {
                "record_date": date.today().isoformat(),
                "menu_item": item.id,
                "expected_attendance": 90,
                "actual_attendance": 88,
                "prepared_meals": 100,
                "consumed_meals": 80,
                "discarded_meals": 5,
                "cost_per_meal": 50,
                "notes": "Isolated C1 Entry",
            },
        )
        self.assertContains(c1.get(reverse("dashboard")), "1000.00")
        self.assertNotContains(c2.get(reverse("dashboard")), "1000.00")

        # Export CSV and PDF
        csv_resp = c1.get(reverse("export_csv"))
        self.assertEqual(csv_resp.status_code, 200)
        self.assertIn(b"2000.0", csv_resp.content)

        pdf_resp = c1.get(reverse("export_pdf"))
        self.assertEqual(pdf_resp.status_code, 200)
        self.assertTrue(pdf_resp.content.startswith(b"%PDF-"))

        # Sample CSV import
        sample_bytes = c1.get(reverse("sample")).content
        parsed = parse_operational_csv(sample_bytes)
        self.assertEqual(len(parsed), 1)
        up_resp = c1.post(reverse("upload"), {"file": SimpleUploadedFile("ops.csv", sample_bytes)}, follow=True)
        self.assertContains(up_resp, "Imported 1 operational record")

        # Dataset, Methodology, API endpoints
        self.assertEqual(c1.get(reverse("dataset")).status_code, 200)
        self.assertEqual(c1.get(reverse("methodology")).status_code, 200)
        self.assertEqual(c1.get(reverse("api_models")).status_code, 200)
        api_f = c1.post(
            reverse("api_forecast"),
            data=json.dumps({"base_price": 250, "checkout_price": 200, "category": "Rice Bowl", "cuisine": "Indian", "center_type": "TYPE_A"}),
            content_type="application/json",
        )
        self.assertEqual(api_f.status_code, 200)
        self.assertIn("predicted_orders", api_f.json())
