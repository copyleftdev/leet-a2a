"""Compile a portable JSON-LD evidence graph and an offline HTML reading view."""
import argparse
from collections import Counter, defaultdict
import hashlib
from html import escape
import json
from pathlib import Path
import subprocess
import tempfile
from urllib.parse import quote


VOCAB = "urn:leet-mesh:ontology:1:"
CLASSES = {
    "Run": "One gym invocation, identified by its journal content digest.",
    "Specialist": "A tool specialist credited on an evidence record.",
    "Tool": "The ProjectDiscovery tool associated with an observation.",
    "Service": "A configured service instance or listener in one isolated run.",
    "Observation": "One normalized record from a running service or an authored fixture.",
    "Review": "A recorded oracle check or comparison with a reference answer.",
    "Reviewer": "The role responsible for a recorded review.",
}
RELATIONS = {
    "inRun": ("Observation", "Run"), "contributedBy": ("Observation", "Specialist"),
    "usesTool": ("Specialist", "Tool"), "observedService": ("Observation", "Service"),
    "reviews": ("Review", "Observation"), "reviewedBy": ("Review", "Reviewer"),
}


def ref(identity):
    return {"@id": identity}


def identity(*parts):
    return "urn:leet-mesh:data:" + ":".join(quote(str(p), safe="") for p in parts)


def audit(action, **details):
    import sys
    print(json.dumps(dict(gym_audit=1, reviewer="run auditor", action=action,
                          status="pass", detail=details)), file=sys.stderr, flush=True)


def ingest(path, nodes, profiles, emit_audit=True):
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    rid = identity("run", digest)
    if rid in nodes:
        return
    rows = [json.loads(line) for line in raw.splitlines()]
    if not rows or rows[0].get("action") != "gym invocation":
        raise ValueError(f"{path}: missing invocation")
    if any(row.get("sequence") != n for n, row in enumerate(rows, 1)):
        raise ValueError(f"{path}: journal sequence gap")
    last = rows[-1]
    args = rows[0]["detail"]["arguments"]
    run = {"@id":rid, "@type":"Run", "label":path.name, "digest":digest,
           "status":last["status"] if last["action"] == "gym invocation" and len(rows)>1 else "incomplete",
           "arguments":args}
    nodes[rid] = run
    case_ids = {}
    reviews = []
    for row in rows:
        detail = row.get("detail") or {}
        action = row["action"]
        if action == "start Juice Shop" and row["status"] == "pass":
            run["serviceImage"] = detail["image"]
        if action == "assemble cases" and row["status"] == "start":
            run.update(seed=detail["seed"], mode=detail["mode"])
        if action in ("verify observation", "compare reference answer") and "id" in detail:
            reviews.append(row)
        if action != "verify rubric" or row["status"] != "pass":
            continue
        case, tool = detail["id"], detail["tool"]
        oid = identity("observation", digest, case)
        if case in case_ids:
            raise ValueError(f"{path}: duplicate observation {case}")
        case_ids[case] = oid
        handle = detail.get("specialist_handle", profiles[tool]["handle"])
        sid, tid = identity("specialist", tool), identity("tool", tool)
        nodes[sid] = {"@id":sid, "@type":"Specialist", "label":handle,"usesTool":ref(tid)}
        nodes[tid] = {"@id":tid, "@type":"Tool", "label":tool}
        obs = {"@id":oid, "@type":"Observation", "label":case, "sequence":row["sequence"],
               "inRun":ref(rid), "contributedBy":ref(sid), "origin":detail.get("origin","legacy")}
        for key in ("record","question","reference"):
            if key in detail:
                obs[key] = detail[key]
        # These joins follow the fixed service topology of the gym.
        if obs["origin"] == "service":
            if args[:1] == ["juice-shop"]:
                service = "OWASP Juice Shop"
            elif tool in ("simplehttpserver","httpx"):
                service = "Document server"
            elif tool == "notify":
                service = "Webhook receiver"
            elif tool == "tlsx":
                service = "TLS listener " + obs["record"]["protocol"]
            else:
                raise ValueError(f"unknown service topology for {tool}")
            asset = identity("service", digest, service)
            nodes[asset] = {"@id":asset,"@type":"Service","label":service}
            if "serviceImage" in run:
                nodes[asset]["image"] = run["serviceImage"]
            obs["observedService"] = ref(asset)
        nodes[oid] = obs
    for row in reviews:
        detail = row["detail"]
        if detail["id"] not in case_ids:
            continue  # No published observation, e.g. a run interrupted before assembly.
        reviewer = row["reviewer"]
        aid = identity("reviewer", reviewer)
        nodes[aid] = {"@id":aid, "@type":"Reviewer","label":profiles[reviewer]["handle"]}
        vid = identity("review", digest, row["sequence"])
        review = {"@id":vid,"@type":"Review","label":row["action"],"reviews":ref(case_ids[detail["id"]]),
                  "reviewedBy":ref(aid),"status":row["status"],"sequence":row["sequence"]}
        for key in ("expected","received"):
            if key in detail:
                review[key] = detail[key]
        nodes[vid] = review
    if emit_audit:
        audit("ingest report journal", digest=digest, observations=len(case_ids))


def json_ld(nodes):
    context = {"@vocab":VOCAB, "rdfs":"http://www.w3.org/2000/01/rdf-schema#",
               "rdf":"http://www.w3.org/1999/02/22-rdf-syntax-ns#","label":"rdfs:label",
               "record":{"@type":"@json"}, "arguments":{"@container":"@list"}}
    schema = [{"@id":VOCAB+cls,"@type":"rdfs:Class","rdfs:comment":description}
              for cls, description in CLASSES.items()]
    for name,(domain,target) in RELATIONS.items():
        schema.append({"@id":VOCAB+name,"@type":"rdf:Property",
                       "rdfs:domain":ref(VOCAB+domain),"rdfs:range":ref(VOCAB+target)})
    return {"@context":context,"@graph":schema+[nodes[k] for k in sorted(nodes)]}


def render(nodes):
    observations = [n for n in nodes.values() if n["@type"]=="Observation"]
    reviews = defaultdict(list)
    for node in nodes.values():
        if node["@type"]=="Review":
            reviews[node["reviews"]["@id"]].append(node)
    origins = Counter(n["origin"] for n in observations)
    groups = defaultdict(list)
    for obs in observations:
        groups[obs["contributedBy"]["@id"]].append(obs)
    # The overview collapses repeated observations. Every underlying edge is in JSON-LD.
    dot = ['digraph { rankdir=LR; bgcolor="transparent"; node [shape=box,style=rounded,fontname="Helvetica"];']
    sections = []
    for i,(sid,items) in enumerate(sorted(groups.items())):
        specialist = nodes[sid]
        tool = nodes[specialist["usesTool"]["@id"]]["label"]
        label = f'{specialist["label"]} · {tool}'
        dot.append(f's{i} [label={json.dumps(label)},URL="#s{i}"];')
        counts = Counter(nodes[o["observedService"]["@id"]]["label"] if "observedService" in o
                         else o["origin"].title()+" evidence" for o in items)
        for target,count in counts.items():
            dot.append(f's{i} -> {json.dumps(target)} [label="{count}"];')
        sections.append(f'<section id="s{i}"><h2>{escape(label)}</h2>')
        for o in items:
            run = nodes[o["inRun"]["@id"]]
            sections.append(f'<details><summary>{escape(o["label"])} · {escape(o["origin"])}</summary>'
                            f'<p>{escape(o.get("question","Question unavailable in this journal."))}</p>'
                            f'<pre>{escape(json.dumps(o.get("record"),ensure_ascii=False,indent=2))}</pre>'
                            f'<p>Reference answer <b>{escape(str(o.get("reference","unavailable")))}</b></p>'
                            f'<p>{escape(run["label"])} · event {o["sequence"]} · run {escape(run["status"])}</p>')
            for review in reviews[o["@id"]]:
                who = nodes[review["reviewedBy"]["@id"]]["label"]
                choice = f' · received {review["received"]}' if "received" in review else ""
                sections.append(f'<p>{escape(who)} · {escape(review["label"])} · {escape(review["status"]+choice)} · event {review["sequence"]}</p>')
            sections.append('</details>')
        sections.append('</section>')
    dot.append('}')
    svg = subprocess.run(["dot","-Tsvg"],input="\n".join(dot),text=True,capture_output=True,check=True).stdout
    runs = [n for n in nodes.values() if n["@type"]=="Run"]
    status = ", ".join(f"{n} {s}" for s,n in sorted(Counter(r["status"] for r in runs).items()))
    summary = " · ".join(f"{n} {s} observations" for s,n in sorted(origins.items()))
    service_rows = []
    for obs in observations:
        if obs["origin"] != "service":
            continue
        name = nodes[obs["observedService"]["@id"]]["label"]
        record = obs["record"]
        tool = nodes[nodes[obs["contributedBy"]["@id"]]["usesTool"]["@id"]]["label"]
        if tool == "httpx":
            finding = f'{record["path"]} returned HTTP {record["status"]}'
            if record.get("media_type"):
                finding += f' ({record["media_type"]})'
            if record.get("title"):
                finding += f' · {record["title"]}'
            if record.get("location"):
                finding += f' with Location {record["location"]}'
        elif tool == "simplehttpserver":
            finding = f'HTTP {record["status"]} served the marker “{record["body"]}”'
        elif tool == "notify":
            finding = f'{record["text"]} received HTTP {record["status"]} ({record["body"]})'
        else:
            finding = f'{record["subject_cn"]} negotiated {record["protocol"]}'
        service_rows.append(f'<li><strong>{escape(name)}</strong> · {escape(finding)}</li>')
    findings = ('<h2>Observed service behavior</h2><ul>' + ''.join(service_rows) + '</ul>') if service_rows else ''
    return f'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>L33T MESH evidence report</title><style>body{{font:16px/1.5 system-ui,sans-serif;max-width:64rem;margin:auto;padding:2rem;color:#19292d}}svg{{max-width:100%;height:auto}}details{{border-top:1px solid #bbcaca;padding:.55rem}}summary{{cursor:pointer}}pre{{white-space:pre-wrap}}a{{color:#17615f}}</style>
<h1>L33T MESH evidence report</h1><p>{len(groups)} contributing specialists · {summary}</p>
<p>{len(runs)} runs ({escape(status)}). Edge labels count observations. Select a specialist to inspect its records.</p>
{findings}<p>Replay grades use fixture answers. The service oracle independently checks the collected service evidence.</p><a href="graph.jsonld">Knowledge graph and ontology (JSON-LD)</a><figure>{svg[svg.index("<svg"):]}</figure>
{''.join(sections)}</html>'''


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("journals",type=Path,nargs="*")
    parser.add_argument("--out",required=True,type=Path,help="new report directory")
    parser.add_argument("--seed",type=int,help="read stored evidence for this seed")
    args = parser.parse_args()
    if bool(args.journals) == (args.seed is not None):
        parser.error("choose journal paths or --seed")
    profiles = json.loads((Path(__file__).resolve().parents[1]/"mesh.json").read_text())
    nodes = {}
    if args.seed is not None:
        import memory
        with memory.connect() as db:
            nodes = memory.graph(db,args.seed)
        if not nodes:
            parser.error("no stored runs for this seed")
    for path in args.journals:
        ingest(path,nodes,profiles)
    graph = json_ld(nodes)
    html = render(nodes)
    args.out.parent.mkdir(parents=True,exist_ok=True)
    if args.out.exists():
        raise ValueError(f"report directory exists: {args.out}")
    with tempfile.TemporaryDirectory(dir=args.out.parent) as staging:
        folder = Path(staging)/"report"
        folder.mkdir()
        (folder/"graph.jsonld").write_text(json.dumps(graph,indent=2)+"\n")
        (folder/"index.html").write_text(html)
        folder.rename(args.out)
    audit("publish evidence graph", nodes=len(nodes))
    print(args.out/"index.html")


if __name__=="__main__":
    main()
