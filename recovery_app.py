"""Private local UI and automatic checks. Provider keys stay in the process."""

import argparse
import datetime as dt
import hashlib
import json
import os
import secrets
import sys
import tempfile
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import controller
import evidence
from recovery import tagged
from recovery import UTC, Hold, audit, check_plans, connect, discover, require


def store(path, value):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False) as out:
        json.dump(value, out)
    os.replace(out.name, path)


class Controller:
    def __init__(self, source, folder):
        self.source = source
        self.folder = folder
        self.path = folder / "plans.json"
        self.lock = threading.Lock()
        self.plans = json.loads(self.path.read_text()) if self.path.exists() else []
        self.report = None
        self.last = 0

    def scan(self, plans):
        now = dt.datetime.now(UTC)
        if plans == "tagged":
            plans = tagged(now, *self.source)
        result = audit(plans, now, *self.source)
        controller.costs(result, plans, now, self.source[1])
        path = os.environ.get("VYLDOR_EVIDENCE_DB")
        if path:
            try:
                result["evidence"] = evidence.read(path, result["period"])
            except (OSError, evidence.sqlite3.Error):
                result["evidence"] = {"vendor": None, "comparisons": None}
        result["alerts"] = len(controller.flags(result))
        result["checked"] = dt.datetime.now(UTC).isoformat(timespec="seconds")
        store(self.folder / "latest.json", result)
        self.last = time.monotonic()
        if (
            not self.report
            or self.report.get("error")
            or controller.flags(result) != controller.flags(self.report)
            or self.report.get("period") != result["period"]
            or self.report.get("evidence") != result.get("evidence")
        ):
            print(
                f"Vyldor | {result['period']} | {result['alerts']} accounts need attention | USD {result['review_cents'] / 100:.2f} to review",
                flush=True,
                file=sys.stderr,
            )
        self.report = result
        return result

    def action(self, request):
        with self.lock:
            op = request["op"]
            if op == "tagged":
                require(
                    not self.plans or self.plans == "tagged",
                    "Existing manual account mappings must remain separate",
                )
                result = self.scan("tagged")
                store(self.path, "tagged")
                self.plans = "tagged"
                return result
            if op == "setup":
                require(
                    self.plans != "tagged",
                    "Using Stripe invoice metadata. Remove local plans.json to reset.",
                )
                return dict(
                    discover(dt.datetime.now(UTC), *self.source), plans=self.plans
                )
            if op == "status":
                return dict(
                    configured=bool(self.plans),
                    tagged=self.plans == "tagged",
                    report=self.report,
                )
            if op == "save":
                plans = request["plans"]
                check_plans(plans)
                store(self.path, plans)
                self.plans = plans
                self.report = None
            require(op in ("save", "scan") and self.plans, "Connect a customer first")
            return self.scan(self.plans)

    def poll(self):
        while True:
            time.sleep(60)
            with self.lock:
                if self.plans and (
                    not self.last or time.monotonic() - self.last >= 21600
                ):
                    try:
                        self.scan(self.plans)
                    except Exception:
                        self.report = {
                            "error": "Scheduled check unavailable. Retry or check the connection."
                        }
                        self.last = time.monotonic() - 20700


def serve(ctrl):
    token = secrets.token_urlsafe(32)
    page = Path(__file__).with_name("recovery.html").read_bytes()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def respond(self, body, mime="application/json"):
            self.send_response(200)
            self.send_header("Content-Type", mime + "; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
            )
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path != "/" or self.headers.get("Host") != host:
                return self.send_error(404)
            self.respond(page, "text/html")

        def do_POST(self):
            if (
                self.path != "/check"
                or self.headers.get("Host") != host
                or self.headers.get("Origin") != "http://" + host
                or not secrets.compare_digest(
                    self.headers.get("Authorization", "").encode(), token.encode()
                )
            ):
                return self.send_error(403)
            try:
                n = int(self.headers["Content-Length"])
                require(0 < n <= 200000)
                answer = ctrl.action(json.loads(self.rfile.read(n)))
            except Hold as err:
                answer = {"error": str(err)}
            except Exception:
                answer = {
                    "error": "Check unavailable. Check your provider access and data."
                }
            self.respond(json.dumps(answer).encode())

    server = HTTPServer(("127.0.0.1", 0), Handler)
    host = "127.0.0.1:" + str(server.server_port)
    threading.Thread(target=ctrl.poll, daemon=True).start()
    url = "http://" + host + "/#" + token
    if not webbrowser.open(url):
        print("Open privately on this computer:", url, flush=True)
    server.serve_forever()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    if not args.once and sys.stdin.isatty():
        import getpass

        for key, label in (
            ("STRIPE_RESTRICTED_KEY", "Stripe restricted key (invoices read only)"),
            ("VAPI_PRIVATE_KEY", "Vapi private key"),
        ):
            if not os.getenv(key):
                os.environ[key] = getpass.getpass(
                    label + " (hidden, this session only): "
                )
    source = connect()
    scope = hashlib.sha256(
        (os.environ["STRIPE_RESTRICTED_KEY"] + "|" + source[1]).encode()
    ).hexdigest()[:24]
    ctrl = Controller(source, Path.home() / ".config" / "vyldor" / "recovery" / scope)
    if args.once:
        result = ctrl.action({"op": "scan"})
        print(json.dumps(result))
        return 2 if any(r["state"] == "hold" for r in result["accounts"]) else 0
    serve(ctrl)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        pass
    except Hold as exc:
        sys.exit(str(exc))
    except Exception:
        sys.exit("Check unavailable. Verify local configuration and provider access.")
