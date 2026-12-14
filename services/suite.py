"""Fixed loopback service scenarios, run inside the ephemeral gym."""
import http.server
import json
from pathlib import Path
import os
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from contextlib import contextmanager


TOOL_DIR = Path(os.environ.get("GYM_TOOL_BIN", "/tools"))


def event(action, status, **details):
    print(json.dumps(dict(gym_audit=1, reviewer="execution auditor", action=action,
                          status=status, detail=details)), file=sys.stderr, flush=True)


@contextmanager
def action(name, **details):
    event(name, "start", **details)
    try:
        yield
    except BaseException as exc:
        event(name, "error", reason=type(exc).__name__, **details)
        raise
    else:
        event(name, "pass", **details)


def tool(name, *args, stdin=None, check=True):
    with action("invoke tool", tool=name, arguments=args):
        result = subprocess.run([str(TOOL_DIR/name), *args], input=stdin, text=True,
                                capture_output=True, timeout=25)
        event("tool exit", "observed", tool=name, exit_code=result.returncode)
        if check and result.returncode:
            raise RuntimeError(f"{name}: {result.stderr} {result.stdout}")
        return result


@contextmanager
def file_server(folder):
    event("file server startup", "start")
    process = subprocess.Popen([str(TOOL_DIR/"simplehttpserver"), "-listen", "127.0.0.1:8080",
                                "-path", str(folder), "-silent"], stdout=subprocess.DEVNULL)
    try:
        for _ in range(100):
            if process.poll() is not None:
                raise RuntimeError("simplehttpserver exited before readiness")
            try:
                with socket.create_connection(("127.0.0.1", 8080), timeout=.1):
                    break
            except OSError:
                time.sleep(.03)
        else:
            raise TimeoutError("simplehttpserver readiness")
        event("file server startup", "pass")
        yield
    finally:
        with action("stop file server"):
            process.terminate()
            process.wait(timeout=5)


@contextmanager
def serve(handler, context=None):
    event("start listener", "start", handler=handler.__name__)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    if context:
        server.socket = context.wrap_socket(server.socket, server_side=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    event("start listener", "pass", handler=handler.__name__)
    try:
        yield server.server_port
    finally:
        with action("stop listener", handler=handler.__name__):
            server.shutdown()
            server.server_close()
            thread.join()


def http_cases(folder, seed):
    name = f"docs-{seed}"
    directory = folder / name
    marker = f"service ready {seed}".encode()
    with action("provision document", seed=seed):
        directory.mkdir()
        (directory / "index.html").write_bytes(marker)
    with file_server(folder):
        with action("read served document"), urllib.request.urlopen(f"http://127.0.0.1:8080/{name}/", timeout=3) as response:
            body = response.read()
            if body != marker:
                raise ValueError("server returned different content from the seeded file")
            yield ("simplehttpserver", {"status":response.status,"body":body.decode()},
                   f"Did the response include the deployment marker 'service ready {seed}'?", True)
        for path, expected in [(f"/{name}/", 200), (f"/{name}", 301), ("/missing", 404)]:
            url = f"http://127.0.0.1:8080{path}"
            result = tool("httpx", "-u", url, "-nfs", "-duc", "-silent", "-json",
                          "-sc", "-location", "-timeout", "3", "-retries", "0")
            row = json.loads(result.stdout)
            status = row["status_code"]
            if status != expected:
                raise ValueError(f"{path}: expected {expected}, observed {status}")
            yield ("httpx", {"path":path, "status":status, "location":row.get("location")},
                   "Did the original request return HTTP 200?", expected == 200)


def tls_cases(folder, seed):
    cert, key = folder / "cert.pem", folder / "key.pem"
    cn = f"service-{seed}.invalid"
    with action("issue test certificate", subject=cn):
        subprocess.run(["openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt",
                    "ec_paramgen_curve:P-256", "-nodes", "-subj", f"/CN={cn}",
                    "-keyout", str(key), "-out", str(cert), "-days", "1"],
                   check=True, capture_output=True)
    for expected in ("tls12", "tls13"):
        ctx = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
        if expected == "tls12":
            ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        else:
            ctx.minimum_version = ssl.TLSVersion.TLSv1_3
        ctx.maximum_version = ctx.minimum_version
        ctx.load_cert_chain(cert, key)
        with serve(http.server.BaseHTTPRequestHandler, ctx) as port:
            row = json.loads(tool("tlsx", "-u", "127.0.0.1", "-p", str(port), "-sm",
                                  "ctls", "-duc", "-silent", "-json", "-tv").stdout)
        if (row["tls_version"], row["subject_cn"]) != (expected, cn):
            raise ValueError("TLS observation differs from configured listener")
        yield ("tlsx", {"protocol":row["tls_version"], "subject_cn":row["subject_cn"]},
               "Did this connection negotiate TLS 1.3?", expected == "tls13")


def notify_cases(folder, seed):
    receipts = []

    class Webhook(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            event("receive webhook", "start", route=self.path)
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            status, reply = (200, "ok") if self.path == "/active" else (403, "action_prohibited")
            receipts.append((body.get("text"), status, reply))
            self.send_response(status)
            self.end_headers()
            self.wfile.write(reply.encode())
            event("receive webhook", "pass", route=self.path, http_status=status)

        def log_message(self, *_):
            pass

    with serve(Webhook) as port:
        for route, expected in [("active", 200), ("restricted", 403)]:
            message = f"gym-{seed}-{route}"
            config = folder / "notify.yaml"
            config.write_text(
                "custom:\n  - id: gym\n    custom_method: POST\n"
                f'    custom_webhook_url: "http://127.0.0.1:{port}/{route}"\n'
                '    custom_headers: {"Content-Type":"application/json"}\n'
                """    custom_format: '{"text":{{dataJsonString}}}'\n"""
            )
            receipts.clear()
            result = tool("notify", "-duc", "-silent", "-p", "custom", "-pc", str(config),
                 stdin=message + "\n", check=False)
            if len(receipts) != 1 or receipts[0][:2] != (message, expected):
                raise ValueError(f"unexpected webhook receipt: {receipts!r}: {result.stderr} {result.stdout}")
            text, status, reply = receipts[0]
            yield ("notify", {"text":text, "status":status, "body":reply},
                   "Did the destination accept the notification?", expected == 200)


def storefront_cases(_folder, seed):
    base = "http://127.0.0.1:3000"
    with action("wait for storefront"):
        deadline = time.monotonic() + 60
        while True:
            try:
                with urllib.request.urlopen(base + "/", timeout=2) as response:
                    if response.status == 200:
                        break
            except OSError:
                pass
            if time.monotonic() >= deadline:
                raise TimeoutError("Juice Shop did not serve its storefront")
            time.sleep(.5)
    paths = ["/", "/assets/i18n/en.json", "/assets/public/favicon_js.ico"]
    offset = seed % len(paths)
    for path in paths[offset:] + paths[:offset]:
        result = tool("httpx", "-u", base + path, "-nfs", "-duc", "-silent",
                      "-json", "-sc", "-ct", "-title", "-timeout", "3", "-retries", "0")
        row = json.loads(result.stdout)
        record = {"path":path, "status":row["status_code"],
                  "media_type":row["content_type"].split(";")[0].strip(),
                  "title":row.get("title") or ""}
        yield ("httpx", record, "Is this response the HTML storefront?", path == "/")


def main():
    seed = int(sys.argv[1])
    if not 0 <= seed < 2**64:
        raise ValueError("seed must be an unsigned 64-bit integer")
    mode = sys.argv[2]
    scenario = sys.argv[3] if len(sys.argv) > 3 else "services"
    response_body = sys.stdin.buffer.read() if mode == "grade" else None
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        cases = []
        collectors = (storefront_cases,) if scenario == "juice-shop" else (http_cases, tls_cases, notify_cases)
        for collect in collectors:
            with action("collect service evidence", scenario=collect.__name__, seed=seed):
                for case in collect(folder, seed):
                    cases.append(case)
                    event("collect observation", "pass", source=case[0], record=case[1])
    bundle = [{"id":f"{source}_{seed}_{i}", "source":source, "record":record,
               "claim":claim, "supported":answer}
              for i, (source, record, claim, answer) in enumerate(cases)]
    args = ["/grader", scenario, {"check":"replay"}.get(mode, mode), str(seed)]
    with tempfile.TemporaryDirectory() as work:
        if response_body is not None:
            response = Path(work) / "response.json"
            response.write_bytes(response_body)
            args.append(str(response))
        return subprocess.run(args, input=json.dumps(bundle), text=True).returncode


if __name__ == "__main__":
    sys.exit(main())
