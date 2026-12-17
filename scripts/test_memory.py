import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import memory


class MemoryTest(unittest.TestCase):
    def test_snapshot_and_idempotent_import(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, GYM_MEMORY_DB=tmp+"/memory.db"):
            journal = Path(tmp)/"run.jsonl"
            rows = [
                ("gym invocation","start",{"arguments":["services","9"]}),
                ("assemble cases","start",{"mode":"check","seed":9}),
                ("verify observation","pass",{"id":"test-case"}),
                ("verify rubric","pass",{"id":"test-case","tool":"httpx","origin":"service",
                                         "record":{"status":301,"location":"/docs/"}, "reference":"private-label"}),
                ("gym invocation","pass",{"exit_code":0}),
            ]
            def write():
                journal.write_text("".join(json.dumps(dict(action=a,status=s,detail=d,sequence=i,
                    reviewer="service oracle" if a=="verify observation" else "run auditor"))+"\n"
                    for i,(a,s,d) in enumerate(rows,1)))
            with memory.connect() as db:
                old = memory.freeze(db,"httpx","1")
                # A fixture grade cannot promote a lesson.
                rows[3][2]["origin"] = "fixture"
                write()
                memory.ingest(db,journal)
                self.assertEqual(db.execute("SELECT count(*) FROM lessons").fetchone()[0],0)
                rows[3][2]["origin"] = "service"
                write()
                memory.ingest(db,journal)
                memory.ingest(db,journal)
                self.assertEqual(db.execute("SELECT count(*) FROM runs").fetchone()[0],2)
                self.assertEqual(old,memory.freeze(db,"httpx","1"))
                current = memory.freeze(db,"proxify","2")
                self.assertEqual(current["by_tool"]["proxify"],current["by_tool"]["httpx"])
                self.assertNotIn("dnsx",current["by_tool"])
                self.assertNotIn("private-label",json.dumps(current))
                self.assertEqual(old,memory.freeze(db,"httpx","3",old["id"]))
                with self.assertRaises(ValueError):
                    memory.freeze(db,"httpx","1",current["id"])

    def test_recon_pass_is_not_an_evaluation(self):
        self.assertIsNone(memory.evaluation(["recon", "scope.json"]))
        self.assertEqual(memory.evaluation(["services", "9"]), ("services", "9"))


if __name__ == "__main__":
    unittest.main()
