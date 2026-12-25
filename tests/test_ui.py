import unittest
from pathlib import Path


class UserInterfaceStructureTest(unittest.TestCase):
    def test_conversation_orchestrator_precedes_agent_results(self):
        root = Path(__file__).resolve().parents[1]
        html = (root / "web" / "index.html").read_text(encoding="utf-8")

        self.assertIn('id="orchestrator-first"', html)
        self.assertIn('id="agent-results"', html)
        self.assertLess(html.index('id="orchestrator-first"'), html.index('id="agent-results"'))

    def test_mobile_ui_has_bottom_navigation_calendar_and_single_clay_accent(self):
        root = Path(__file__).resolve().parents[1]
        html = (root / "web" / "index.html").read_text(encoding="utf-8")

        self.assertIn('@media(max-width:760px)', html)
        self.assertIn('class="mobile-nav"', html)
        self.assertIn('data-view="calendar"', html)
        self.assertIn('id="calendar-view"', html)
        self.assertIn('id="festival-list"', html)
        self.assertIn('--accent:#b44932', html.lower())
        self.assertNotIn('--green:', html.lower())
        self.assertIn("$('#approve').disabled=true;$('#create-plan').disabled=true", html)
        self.assertIn("if(r.action==='plan_created')view('plan')", html)
        self.assertIn("function resetCalendar()", html)

    def test_mobile_launcher_requires_a_strong_token_and_lan_bind(self):
        root = Path(__file__).resolve().parents[1]
        launcher = (root / "scripts" / "start_mobile.py").read_text(encoding="utf-8")

        self.assertIn('secrets.token_urlsafe(32)', launcher)
        self.assertIn('"--host", "0.0.0.0"', launcher)
        self.assertIn('FOURSIGHT_ACCESS_TOKEN', launcher)
        self.assertIn('FOURSIGHT_ALLOWED_HOSTS', launcher)


if __name__ == "__main__":
    unittest.main()
