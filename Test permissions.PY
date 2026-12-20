"""unittest wrapper: every validation case is one sub-test. Run: python -m unittest -v"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from validation_cases import CASES, make_env  # noqa: E402


class PermissionAndFailureTests(unittest.TestCase):
    def test_all_cases(self):
        for c in CASES:
            with self.subTest(case=c.id, scenario=c.title):
                env = make_env(c.faults)
                r = c.run(env)
                self.assertTrue(r[0], f"{c.id} failed: {r[1]}")

    def test_case_count_and_categories(self):
        cats = {c.category for c in CASES}
        self.assertEqual(cats, {"Unauthorized action", "Invalid input", "Failed tool"})
        self.assertGreaterEqual(len(CASES), 3)


if __name__ == "__main__":
    unittest.main()
