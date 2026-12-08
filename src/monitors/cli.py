"""CLI: `python -m monitors --db <file> --once [--fail-on-breach]` or `--serve PORT` for /metrics.

Exit codes for --once: 0 ok (or breach without --fail-on-breach), 1 breach with --fail-on-breach,
2 evaluation error (the database could not be opened or queried). Bad thresholds exit 2 via argparse.
"""
from __future__ import annotations

import argparse
import json
import sys
import traceback
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, HTTPServer

from prometheus_client.exposition import CONTENT_TYPE_LATEST

from monitors.checks import Thresholds
from monitors.metrics import EvaluationError, run_evaluation, scrape


def report(db_path: str, thresholds: Thresholds, now=None) -> dict:
    try:
        results = run_evaluation(db_path, thresholds, now)
    except EvaluationError as exc:
        return {"status": "error", "error": {"kind": exc.kind, "message": exc.message},
                "breaches": [], "results": []}
    breaches = [r.name for r in results if r.status == "breach"]
    return {
        "status": "breach" if breaches else "ok",
        "breaches": breaches,
        "results": [asdict(r) for r in results],
    }


def make_server(db_path: str, host: str, port: int, thresholds: Thresholds) -> HTTPServer:
    class MetricsHandler(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802 (http.server naming)
            if self.path.split("?", 1)[0] != "/metrics":
                self.send_error(404, "Not found")
                return
            try:
                body = scrape(db_path, thresholds)  # re-evaluated on every scrape
            except Exception as exc:  # unexpected: fixed reason phrase, details in explain and stderr only
                traceback.print_exc(file=sys.stderr)
                first_line = str(exc).splitlines()[0] if str(exc).strip() else type(exc).__name__
                self.send_error(500, "Monitor failed", explain=first_line)
                return
            self.send_response(200)
            self.send_header("Content-Type", CONTENT_TYPE_LATEST)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format, *args):  # keep stdout clean
            return

    return HTTPServer((host, port), MetricsHandler)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="monitors", description="Data-quality monitors as metrics (#24).")
    parser.add_argument("--db", required=True, help="DuckDB file, opened read-only")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--once", action="store_true", help="print a JSON report and exit")
    mode.add_argument("--serve", type=int, metavar="PORT", help="serve /metrics on PORT")
    parser.add_argument("--host", default="127.0.0.1", help="bind address for --serve (default 127.0.0.1)")
    parser.add_argument("--fail-on-breach", action="store_true",
                        help="with --once, exit 1 when any monitor is in breach")
    args = parser.parse_args(argv)

    try:  # parsed once, before anything is served or evaluated
        thresholds = Thresholds.from_env()
    except ValueError as exc:
        parser.error(str(exc))

    if args.serve is not None:
        server = make_server(args.db, args.host, args.serve, thresholds)
        print(f"serving /metrics on http://{args.host}:{args.serve}/metrics", file=sys.stderr)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()
        return 0

    rep = report(args.db, thresholds)
    print(json.dumps(rep, indent=2))
    if rep["status"] == "error":
        return 2
    return 1 if args.fail_on_breach and rep["status"] == "breach" else 0
