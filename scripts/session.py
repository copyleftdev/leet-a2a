"""Coordinate memory and auditing outside the isolated evaluation worker."""
import json
import os
from pathlib import Path
import sys
import time

import memory


def main():
    phase, path, *args = sys.argv[1:]
    status = 2
    sequence = 0
    with Path(path).open("a", buffering=1) as journal:
        def record(action, status, **detail):
            event(dict(reviewer="run auditor", action=action, status=status, detail=detail))

        def event(row):
            nonlocal sequence
            sequence += 1
            row.update(handle=memory.PROFILES[row["reviewer"]]["handle"],
                       sequence=sequence, time_ns=time.time_ns())
            journal.write(json.dumps(row) + "\n")

        if phase == "start":
            record("gym invocation", "start", arguments=args)
            try:
                target = memory.evaluation(args)
                if target:
                    scope, seed = target
                    with memory.connect() as db:
                        snapshot = memory.freeze(db,scope,str(int(seed)),os.environ.get("GYM_SNAPSHOT") or None)
                    record("freeze memory snapshot","pass",snapshot=snapshot["id"],scope=scope,seed=seed)
                    by_tool = {tool:[{"id":row["id"],"text":row["text"]} for row in lessons]
                               for tool,lessons in snapshot["by_tool"].items()}
                    print(json.dumps({"id":snapshot["id"],"by_tool":by_tool}))
            except Exception as exc:
                record("gym invocation","failed",reason=str(exc),exit_code=2)
                raise
            return 0

        sequence = sum(1 for _ in Path(path).read_text().splitlines())
        for line in sys.stdin:
            try:
                row = json.loads(line)
            except ValueError:
                row = None
            if isinstance(row,dict) and row.get("gym_audit") == 1:
                event(row)
            elif isinstance(row,dict) and "gym_worker_exit" in row:
                status = int(row["gym_worker_exit"])
            else:
                sys.stderr.write(line)
        record("gym invocation", "pass" if status == 0 else "failed",exit_code=status)
    if memory.evaluation(args):
        with memory.connect() as db:
            memory.ingest(db,Path(path))
    return status


if __name__ == "__main__":
    sys.exit(main())
