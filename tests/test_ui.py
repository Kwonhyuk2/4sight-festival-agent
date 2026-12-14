import unittest
from pathlib import Path


class UserInterfaceStructureTest(unittest.TestCase):
    def test_conversation_orchestrator_precedes_agent_results(self):
        root = Path(__file__).resolve().parents[1]
        html = (root / "web" / "index.html").read_text(encoding="utf-8")

        self.assertIn('id="orchestrator-first"', html)
        self.assertIn('id="agent-results"', html)
        self.assertLess(html.index('id="orchestrator-first"'), html.index('id="agent-results"'))


if __name__ == "__main__":
    unittest.main()
