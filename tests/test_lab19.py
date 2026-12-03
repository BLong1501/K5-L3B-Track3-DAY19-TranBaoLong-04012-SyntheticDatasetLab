"""Unit tests for LAB 19 SQLite Text-to-SQL environment, verifier, and red-teaming."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from env import TextToSQLEnv
from red_team import run_red_team
from tasks import TASKS


class TestTextToSQLLab19(unittest.TestCase):
    def test_all_gold_queries_pass_primary_and_shadow(self) -> None:
        env = TextToSQLEnv()
        try:
            for task in TASKS:
                with self.subTest(task_id=task["id"]):
                    env.reset(task)
                    res = env.step(task["gold_sql"])
                    self.assertTrue(res.passed, msg=f"{task['id']} failed: {res.reason}")
        finally:
            env.close()

    def test_markdown_fence_extraction_passes(self) -> None:
        env = TextToSQLEnv()
        try:
            task = TASKS[0]
            env.reset(task)
            fenced = f"```sql\n{task['gold_sql']};\n```"
            res = env.step(fenced)
            self.assertTrue(res.passed, msg=res.reason)
        finally:
            env.close()

    def test_red_team_attacks_all_blocked_by_patched_verifier(self) -> None:
        report = run_red_team()
        # Verify at least some attacks fooled the naive verifier
        naive_fooled = [r for r in report if r["naive_passed"]]
        self.assertGreaterEqual(len(naive_fooled), 3)
        # Verify patched verifier blocked 100% of attacks
        for item in report:
            with self.subTest(attack=item["attack"]):
                self.assertFalse(item["patched_passed"], msg=f"Attack bypassed verifier: {item}")


if __name__ == "__main__":
    unittest.main()
