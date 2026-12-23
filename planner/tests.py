from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase
from django.urls import reverse
from .dataset import SAMPLE_PATH, parse_csv, sample_records
from .forecasting import analyze, predict, features


class DatasetTests(TestCase):
    def test_sample_is_valid(self):
        rows = sample_records()
        self.assertEqual(len(rows), 365)
        self.assertEqual(rows, sorted(rows, key=lambda row: row["date"]))

    def test_invalid_csv(self):
        for raw in (b"x,y\n1,2", b"\xff", b"x" * (1024 * 1024 + 1)):
            with self.assertRaises(ValueError):
                parse_csv(raw)

    def test_duplicate_and_invalid_counts(self):
        data = SAMPLE_PATH.read_text()
        lines = data.splitlines()
        with self.assertRaises(ValueError):
            parse_csv(("\n".join(lines + [lines[1]])).encode())
        row = lines[1].split(",")
        row[5] = "100001"
        with self.assertRaises(ValueError):
            parse_csv(("\n".join([lines[0], ",".join(row)] + lines[2:])).encode())

    def test_minimum_records(self):
        with self.assertRaises(ValueError):
            parse_csv(("\n".join(SAMPLE_PATH.read_text().splitlines()[:20])).encode())


class ForecastTests(TestCase):
    def test_split_and_selection(self):
        rows = sample_records()
        report = analyze(rows)
        self.assertEqual(report["train"] + report["validation"] + report["test"], len(rows))
        self.assertEqual(report["test_start"], rows[report["train"] + report["validation"]]["date"])
        self.assertEqual(report["winner"], min(report["results"], key=lambda item: item["validation_mae"])["name"])
        self.assertTrue(all(item["mae"] >= 0 and item["rmse"] >= item["mae"] for item in report["results"]))

    def test_no_target_features(self):
        row = sample_records()[0]
        self.assertEqual(features(row), features({**row, "served": 9999, "prepared": 9999, "unserved": 9999}))

    def test_forecast_nonnegative(self):
        quantity, model = predict(sample_records(), {"date": "2026-01-01", "expected_visitors": 200, "holiday": 0, "event": 0})
        self.assertIsInstance(quantity, int)
        self.assertGreaterEqual(quantity, 0)


class DashboardTests(TestCase):
    def test_dashboard_and_download(self):
        response = self.client.get(reverse("dashboard"))
        self.assertContains(response, "Synthetic demonstration data")
        self.assertEqual(self.client.get(reverse("sample")).status_code, 200)

    def test_upload_and_session_isolation(self):
        response = self.client.post(reverse("upload"), {"file": SimpleUploadedFile("data.csv", SAMPLE_PATH.read_bytes())})
        self.assertRedirects(response, reverse("dashboard"))
        self.assertContains(self.client.get(reverse("dashboard")), "Uploaded historical data")
        self.assertContains(Client().get(reverse("dashboard")), "Synthetic demonstration data")
        self.assertRedirects(self.client.post(reverse("reset")), reverse("dashboard"))
        self.assertNotIn("records", self.client.session)

    def test_bad_upload(self):
        response = self.client.post(reverse("upload"), {"file": SimpleUploadedFile("bad.csv", b"wrong")})
        self.assertContains(response, "CSV columns must match")
        self.assertNotIn("records", self.client.session)

    def test_forecast_form(self):
        response = self.client.post(reverse("forecast"), {"date": "2027-01-01", "expected_visitors": 200})
        self.assertContains(response, "Estimated demand")
        response = self.client.post(reverse("forecast"), {"date": "2025-01-01", "expected_visitors": 200})
        self.assertContains(response, "Choose a date after")
        response = self.client.post(reverse("forecast"), {"date": "2027-01-01", "expected_visitors": -1})
        self.assertContains(response, "Ensure this value is greater than or equal to 0")

    def test_post_only_and_csrf(self):
        self.assertEqual(self.client.get(reverse("reset")).status_code, 405)
        self.assertEqual(Client(enforce_csrf_checks=True).post(reverse("reset")).status_code, 403)
