import unittest

from foursight.forecast import DemandForecaster


class DemandForecastTest(unittest.TestCase):
    def setUp(self):
        self.forecaster = DemandForecaster()
        self.event = {
            "target_audience": "가족",
            "capacity_per_session": 20,
            "sessions": 4,
            "budget": 5_000_000,
        }

    def test_program_attendance_produces_capacity_capped_range(self):
        analogs = [
            {"program_attendance": 55, "target_audience": "가족", "source": "운영대장 A"},
            {"program_attendance": 72, "target_audience": "가족", "source": "운영대장 B"},
            {"program_attendance": 90, "target_audience": "청년", "source": "운영대장 C"},
        ]

        result = self.forecaster.predict(self.event, analogs)

        self.assertEqual(result["status"], "estimated")
        self.assertLessEqual(result["range"][1], 80)
        self.assertEqual(result["capacity"], 80)
        self.assertEqual(len(result["sources"]), 3)

    def test_estimated_range_uses_documented_fifteen_percent_band(self):
        event = dict(self.event, capacity_per_session=100, sessions=2)
        result = self.forecaster.predict(
            event,
            [{"program_attendance": 100, "target_audience": "가족", "source": "운영대장"}],
        )

        self.assertEqual(result["range"], [85, 115])

    def test_total_festival_visitors_alone_never_become_program_demand(self):
        analogs = [
            {"festival_visitors": 12000, "source": "축제 결과보고서"},
        ]

        result = self.forecaster.predict(self.event, analogs)

        self.assertEqual(result["status"], "insufficient_data")
        self.assertIsNone(result["range"])
        self.assertIn("프로그램별", result["reason"])


if __name__ == "__main__":
    unittest.main()
