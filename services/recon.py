"""Default recon pass: httpx and tlsx fingerprints, plus a naabu connect scan only if the scope asks.
Nothing is exploited or changed. Every probe follows a scope plan that scripts/program_scope.py approved."""
import datetime
import json
import subprocess
import sys

sys.path.insert(0, "/app/scripts")
from program_scope import ScopeError, load  # noqa: E402
from suite import TOOL_DIR, action, event  # noqa: E402

HTTPX_FIELDS = ("url", "scheme", "status_code", "title", "webserver", "content_type", "location", "tech", "failed")
TLSX_FIELDS = ("tls_version", "cipher", "subject_cn", "subject_an", "issuer_cn", "self_signed", "expired", "mismatched")


def run(name, *args):
    with action("invoke tool", tool=name, arguments=args):
        result = subprocess.run([str(TOOL_DIR / name), *args], capture_output=True, text=True, timeout=180)
        event("tool exit", "observed", tool=name, exit_code=result.returncode)
    return result


def rows(result):
    out = []
    for line in result.stdout.splitlines():
        try:
            out.append(json.loads(line))
        except ValueError:
            continue
    return out


def observe(observations, source, target, port, record):
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    observations.append({"id": f"{source}_{target}_{port}", "source": source, "target": target,
                         "port": port, "observed_at": now, "record": record})
    event("collect observation", "pass", source=source, target=target, port=port, record=record)


def main():
    try:
        with open("/scope.json") as handle:
            plan = load(json.load(handle))
    except (OSError, ValueError) as exc:  # ScopeError is a ValueError
        print(f"scope refused: {exc}", file=sys.stderr)
        return 2
    for item in plan["targets"]:
        event("scope decision", "allowed", program=plan["program"], **item)
    rate = str(plan["rate"])
    header_args = [arg for name, text in plan["headers"].items() for arg in ("-H", f"{name}: {text}")]
    observations = []
    for item in plan["targets"]:
        target = item["target"]
        with action("probe target", target=target):
            if plan["portscan"]:
                found = rows(run("naabu", "-host", target, "-p", ",".join(map(str, plan["ports"])),
                                 "-scan-type", "c", "-Pn", "-rate", rate, "-c", "5", "-retries", "1",
                                 "-duc", "-silent", "-json"))
                ports = sorted({int(r["port"]) for r in found if "port" in r})
                observe(observations, "naabu", target, 0, {"open": ports, "probed": plan["ports"]})
            else:
                ports = plan["ports"]
            for port in ports:
                web = rows(run("httpx", "-u", f"{target}:{port}", "-duc", "-silent", "-json", "-rl", rate,
                               "-t", "2", "-timeout", "5", "-title", "-server", "-td", *header_args))
                for row in web[:1]:
                    observe(observations, "httpx", target, port, {k: row[k] for k in HTTPX_FIELDS if k in row})
                if web and web[0].get("scheme") == "https" or (plan["portscan"] and not web):
                    tls = rows(run("tlsx", "-u", target, "-p", str(port), "-duc", "-silent", "-json", "-tv",
                                   "-c", "2", "-timeout", "5"))
                    for row in tls[:1]:
                        observe(observations, "tlsx", target, port, {k: row[k] for k in TLSX_FIELDS if k in row})
    json.dump({"program": plan["program"], "decisions": plan["targets"], "observations": observations},
              sys.stdout, indent=1)
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
