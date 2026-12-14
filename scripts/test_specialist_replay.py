"""Exercise every pinned specialist through the public fixture CLI."""
import json
from pathlib import Path
import subprocess
import unittest


class SpecialistReplayTest(unittest.TestCase):
    def test_catalog_replays(self):
        root = Path(__file__).resolve().parents[1]
        catalog = json.loads((root / "provisioning/tools.lock.json").read_text())
        for tool in catalog:
            with self.subTest(tool=tool):
                result = subprocess.run(
                    ["cargo", "run", "--quiet", "--locked", "--", "specialist", tool, "replay", "42"],
                    cwd=root, capture_output=True, text=True, timeout=180,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                score = json.loads(result.stdout)
                self.assertEqual(score["specialist"], tool)
                self.assertEqual(score["seed"], 42)
                self.assertEqual(score["total"], 2)
                self.assertEqual(score["correct"], score["total"])
                events = [json.loads(line) for line in result.stderr.splitlines()]
                graded = [e for e in events if e.get("action") == "compare reference answer"]
                self.assertEqual(len(graded), score["total"])
                self.assertTrue(all(e["status"] == "pass" for e in graded))
