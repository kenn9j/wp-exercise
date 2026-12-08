"""CLI: `python -m monitors --db <file> --once [--fail-on-breach]` or `--serve PORT` for /metrics."""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, HTTPServer

import duckdb
from prometheus_client.exposition import CONTENT_TYPE_LATEST

from monitors.checks import Thresholds, evaluate
from monitors.metrics import scrape


def report(con: duckdb.DuckDBPyConnection, thresholds: Thresholds | None = None) -> dict:
    results = evaluate(con, thresholds)
    breaches = [r.name for r in results if r.status == "breach"]
    return {
        "status": "breach" if breaches else "ok",
        "breaches": breaches,
        "results": [asdict(r) for r in results],
    }


def _serve(db_path: str, host: str, port: int) -> int:
    class MetricsHandler(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802 (http.server naming)
            if self.path.split("?", 1)[0] != "/metrics":
                self.send_error(404)
                return
            try:
                body = scrape(db_path)  # re-evaluated on every scrape
            except Exception as exc:  # report the failure to the scraper instead of dropping the connection
                self.send_error(500, f"monitor evaluation failed: {exc}")
                return
            self.send_response(200)
            self.send_header("Content-Type", CONTENT_TYPE_LATEST)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format, *args):  # keep stdout clean
            return

    server = HTTPServer((host, port), MetricsHandler)
    print(f"serving /metrics on http://{host}:{port}/metrics", file=sys.stderr)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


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

    if args.serve is not None:
        return _serve(args.db, args.host, args.serve)

    con = duckdb.connect(args.db, read_only=True)
    try:
        rep = report(con)
    finally:
        con.close()
    print(json.dumps(rep, indent=2))
    return 1 if args.fail_on_breach and rep["status"] == "breach" else 0
