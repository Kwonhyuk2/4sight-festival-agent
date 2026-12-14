import unittest
from pathlib import Path


class PackagingPortabilityTest(unittest.TestCase):
    def test_launchagent_template_contains_no_user_specific_home(self):
        root = Path(__file__).resolve().parents[1]
        template = (root / "ops" / "com.foursight.morning.plist").read_text(encoding="utf-8")
        self.assertNotIn("/Users/", template)
        self.assertIn("__RUNTIME__", template)
        self.assertIn("__PYTHON__", template)


if __name__ == "__main__":
    unittest.main()
