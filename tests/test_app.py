from datetime import datetime, timedelta
import unittest

from backend.app import create_app


class ApplicationApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = create_app().test_client()

    def test_pages_render(self):
        for path in ("/", "/dashboard", "/analytics", "/history"):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)
                self.assertIn(b"Simulated", response.data)

    def test_csv_and_model_api_routes(self):
        checks = (
            ("/api/current", ("reading", "monitoring_mode")),
            ("/api/today", ("energy_kwh", "estimated_cost")),
            ("/api/hourly", ("readings", "unit")),
            ("/api/daily", ("readings", "unit")),
            ("/api/history?limit=10", ("readings", "count")),
            ("/api/prediction/next-hour", ("predicted_power_kw", "predicted_energy_kwh")),
            ("/api/cost", ("daily_cost", "total_cost", "predicted_cost")),
            ("/api/actual-vs-predicted", ("readings", "metrics")),
            ("/api/summary", ("latest_reading", "model_metrics")),
            ("/api/health", ("status", "dataset_available")),
        )
        current_timestamp = None
        for path, required_keys in checks:
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200, response.get_data(as_text=True))
                body = response.get_json()
                self.assertIsInstance(body, dict)
                for key in required_keys:
                    self.assertIn(key, body)
                if path == "/api/current":
                    current_timestamp = datetime.fromisoformat(body["reading"]["timestamp"])
                if path == "/api/prediction/next-hour":
                    self.assertEqual(
                        datetime.fromisoformat(body["target_datetime"]),
                        current_timestamp + timedelta(hours=1),
                    )

    def test_invalid_history_limit_returns_helpful_error(self):
        response = self.client.get("/api/history?limit=0")
        self.assertEqual(response.status_code, 422)
        self.assertIn("limit", response.get_json()["error"])

    def test_unknown_route_remains_a_not_found_response(self):
        response = self.client.get("/not-a-route")
        self.assertEqual(response.status_code, 404)
        self.assertIn("error", response.get_json())


if __name__ == "__main__":
    unittest.main()
