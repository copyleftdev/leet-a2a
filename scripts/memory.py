"""Durable gym evidence and immutable, reviewed lesson snapshots."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sqlite3

import report

ROOT = Path(__file__).resolve().parents[1]
PROFILES = json.loads((ROOT / "mesh.json").read_text())
# Only these general rules can enter prompts. Evidence and answer keys stay on the host.
RULES = {
    "http-hop": ("httpx", "http-response", "Attribute a response status to the request hop that produced it."),
    "tls-session": ("tlsx", "tls-session", "Distinguish the negotiated session protocol from certificate identity and validity."),
    "delivery": ("notify", "webhook-receipt", "Evaluate delivery from the destination acknowledgement."),
    "served-content": ("simplehttpserver", "served-content", "Check returned content against the deployment marker when assessing service identity."),
}
TYPES = {"httpx":"http-response", "proxify":"http-response", "tlsx":"tls-session",
         "notify":"webhook-receipt", "simplehttpserver":"served-content"}


def connect():
    path = Path(os.environ.get("GYM_MEMORY_DB", ROOT / ".gym-memory" / "memory.sqlite3"))
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=30)
    db.execute("PRAGMA foreign_keys=ON")
    db.executescript("""
        CREATE TABLE IF NOT EXISTS runs(digest TEXT PRIMARY KEY, seed TEXT, status TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS run_seed ON runs(seed);
        CREATE TABLE IF NOT EXISTS nodes(id TEXT PRIMARY KEY, body TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS membership(run TEXT REFERENCES runs, node TEXT REFERENCES nodes,
                                              PRIMARY KEY(run,node));
        CREATE TABLE IF NOT EXISTS observations(run TEXT REFERENCES runs, case_id TEXT, tool TEXT,
            evidence_type TEXT, node TEXT REFERENCES nodes, PRIMARY KEY(run,case_id));
        CREATE INDEX IF NOT EXISTS observation_tool ON observations(tool,evidence_type);
        CREATE TABLE IF NOT EXISTS lessons(rule TEXT PRIMARY KEY, text TEXT NOT NULL, evidence_type TEXT,
            source_run TEXT, source_case TEXT, reviewer TEXT NOT NULL,
            FOREIGN KEY(source_run,source_case) REFERENCES observations(run,case_id));
        CREATE TABLE IF NOT EXISTS snapshots(id TEXT PRIMARY KEY, body TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS pins(scope TEXT, seed TEXT, snapshot TEXT REFERENCES snapshots,
            PRIMARY KEY(scope,seed));
    """)
    return db


def supports(rule, record):
    if rule == "http-hop":
        return record.get("status") == 301 and bool(record.get("location"))
    if rule == "tls-session":
        return bool(record.get("subject_cn")) and record.get("protocol") in ("tls12","tls13")
    if rule == "delivery":
        return record.get("status") == 403 and record.get("body") == "action_prohibited"
    return record.get("status") == 200 and bool(record.get("body"))


def ingest(db, path):
    nodes = {}
    report.ingest(path, nodes, PROFILES, emit_audit=False)
    run = next(n for n in nodes.values() if n["@type"] == "Run")
    digest = run["digest"]
    if run["status"] == "incomplete" or "seed" not in run:
        return
    with db:
        if not db.execute("INSERT OR IGNORE INTO runs VALUES(?,?,?)",
                          (digest,str(run["seed"]),run["status"])).rowcount:
            return
        for nid,n in nodes.items():
            db.execute("INSERT OR IGNORE INTO nodes VALUES(?,?)",(nid,json.dumps(n)))
            db.execute("INSERT INTO membership VALUES(?,?)",(digest,nid))
        verified = {n["reviews"]["@id"] for n in nodes.values() if n["@type"] == "Review"
                    and n["label"] == "verify observation" and n["status"] == "pass"
                    and n["reviewedBy"]["@id"] == report.identity("reviewer","service oracle")}
        for n in nodes.values():
            if n["@type"] != "Observation":
                continue
            specialist = nodes[n["contributedBy"]["@id"]]
            tool = nodes[specialist["usesTool"]["@id"]]["label"]
            kind = TYPES.get(tool,tool)
            db.execute("INSERT INTO observations VALUES(?,?,?,?,?)",
                       (digest,n["label"],tool,kind,n["@id"]))
            if n["@id"] not in verified or n["origin"] != "service" or run["status"] != "pass":
                continue
            for rule,(source,evidence_type,text) in RULES.items():
                if source == tool and supports(rule,n["record"]):
                    db.execute("INSERT OR IGNORE INTO lessons VALUES(?,?,?,?,?,?)",
                               (rule,text,evidence_type,digest,n["label"],"PLUMB0B"))


def freeze(db, scope, seed, requested=None):
    with db:
        db.execute("BEGIN IMMEDIATE")
        pin = db.execute("SELECT snapshot FROM pins WHERE scope=? AND seed=?",(scope,seed)).fetchone()
        if requested and pin and requested != pin[0]:
            raise ValueError("this evaluation is already pinned to a different snapshot")
        if requested or pin:
            sid = requested or pin[0]
            row = db.execute("SELECT body FROM snapshots WHERE id=?",(sid,)).fetchone()
            if row is None:
                raise ValueError("unknown memory snapshot")
            db.execute("INSERT OR IGNORE INTO pins VALUES(?,?,?)",(scope,seed,sid))
            return {"id":sid,"by_tool":json.loads(row[0])}
        by_tool = {}
        for rule,text,kind,source,case,reviewer in db.execute("SELECT * FROM lessons ORDER BY rule"):
            for tool,eligible in TYPES.items():
                if kind == eligible:
                    by_tool.setdefault(tool,[]).append(dict(id=rule,text=text,source_run=source,
                                                           source_case=case,reviewer=reviewer))
        body = json.dumps(by_tool,sort_keys=True,separators=(",",":"))
        sid = hashlib.sha256(body.encode()).hexdigest()
        db.execute("INSERT OR IGNORE INTO snapshots VALUES(?,?)",(sid,body))
        db.execute("INSERT INTO pins VALUES(?,?,?)",(scope,seed,sid))
        return {"id":sid,"by_tool":by_tool}


def evaluation(args):
    if args and args[0] in ("report","memory","team","tools","recon"):
        return None
    if args[:1] in (["services"], ["juice-shop"]):
        return args[0], args[1] if len(args)>1 else "42"
    if args[:1] == ["specialist"]:
        if len(args)<2:
            return None
        tool = next((k for k,v in PROFILES.items() if v["handle"].lower()==args[1].lower()),args[1])
        return tool, args[3] if len(args)>3 else "42"
    if args[:1] in (["request"], ["grade"], ["replay"]):
        return "baseline", args[1] if len(args)>1 else "42"
    return "baseline", args[0] if args else "42"


def graph(db, seed):
    rows = db.execute("""SELECT DISTINCT n.id,n.body FROM nodes n JOIN membership m ON n.id=m.node
                         JOIN runs r ON r.digest=m.run WHERE r.seed=? ORDER BY n.id""",(str(seed),))
    return {nid:json.loads(body) for nid,body in rows}


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command",required=True)
    sub.add_parser("lessons")
    hist = sub.add_parser("history")
    hist.add_argument("--tool")
    hist.add_argument("--seed",type=int)
    imp = sub.add_parser("import")
    imp.add_argument("journals",nargs="+",type=Path)
    args = parser.parse_args()
    with connect() as db:
        if args.command == "import":
            for path in args.journals:
                ingest(db,path)
        elif args.command == "lessons":
            db.row_factory = sqlite3.Row
            print(json.dumps([dict(row) for row in db.execute("SELECT * FROM lessons ORDER BY rule")],indent=2))
        else:
            rows = db.execute("""SELECT n.body FROM observations o JOIN nodes n ON n.id=o.node
                JOIN runs r ON r.digest=o.run WHERE (? IS NULL OR tool=?) AND (? IS NULL OR seed=?)
                ORDER BY o.run,o.case_id""",(args.tool,args.tool,None if args.seed is None else str(args.seed),None if args.seed is None else str(args.seed)))
            for row in rows:
                print(row[0])


if __name__ == "__main__":
    main()
