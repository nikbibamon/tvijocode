"""Offline tests for the OC-FAST ADR-187 router (no network, no inference)."""
import subprocess
import sys
from pathlib import Path
import unittest

ROUTER = Path(__file__).with_name("pick_model.py")
ALLOWED = {
    "deepinfra-glm53f/glm53f",
    "deepinfra-ds41f/ds41f",
    "deepseek-official/ds41f-official",
    "openrouter/ds41f-or",
    "openrouter/ds41f-or-floor",
}


def run(arg):
    return subprocess.run(
        [sys.executable, str(ROUTER), arg],
        check=True, capture_output=True, text=True, timeout=10,
    ).stdout.strip()


class RouterTests(unittest.TestCase):
    def test_aliases_map_to_known_selectors(self):
        cases = {
            "glm53f": "deepinfra-glm53f/glm53f",
            "ds41f": "deepinfra-ds41f/ds41f",
            "official": "deepseek-official/ds41f-official",
            "or": "openrouter/ds41f-or",
            "orf": "openrouter/ds41f-or-floor",
        }
        for alias, selector in cases.items():
            self.assertEqual(run(alias), selector)

    def test_auto_is_one_of_the_approved_selectors(self):
        self.assertIn(run("auto"), ALLOWED)


if __name__ == "__main__":
    unittest.main()
