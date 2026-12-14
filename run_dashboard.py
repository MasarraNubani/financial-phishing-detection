"""Serve the project dashboard and read-only local data on Windows."""

import argparse
from contextlib import closing
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sqlite3
from urllib.parse import urlsplit


ROOT = Path(__file__).resolve().parent
RUNTIME = ROOT / "data/runtime"
REPORTS = ROOT / "reports/model_evaluation"
REPORT = ROOT / "docs/ML_DATASETS_METHODOLOGY_REPORT.md.pdf"


def read_json(path, default):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.is_file() else default


def read_rows(filename, query):
    path = RUNTIME / filename
    if not path.is_file():
        return []
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as connection:
        connection.row_factory = sqlite3.Row
        return [dict(row) for row in connection.execute(query)]


def dashboard_data():
    return {
        "evaluation": read_json(REPORTS / "evaluation_results.json", {}),
        "comparison": read_json(REPORTS / "classifier_comparison.json", []),
        "deployed_metrics": read_json(REPORTS / "deployed_balanced_metrics.json", {}),
        "gmail": read_json(RUNTIME / "gmail_dashboard.json", None),
        "report": REPORT.is_file(),
        "events": read_rows("unified_events.db", """
            WITH events AS (
                SELECT event_id, event_type, timestamp_utc,
                       user_id AS linked_identity,
                       json_extract(event_data, '$.details.collection_source') AS collection_source,
                       json_extract(event_data, '$.details.parent_event_id') AS parent_event_id,
                       CASE WHEN event_type = 'url' AND
                           json_extract(event_data, '$.details.collection_source') = 'gmail'
                           THEN json_extract(event_data, '$.details.hostname') END AS link_hostname,
                       CASE WHEN event_type = 'url' AND
                           json_extract(event_data, '$.details.collection_source') = 'gmail'
                           THEN json_extract(event_data, '$.details.scheme') END AS link_scheme,
                       json_extract(event_data, '$.details.quoted') AS quoted,
                       CASE WHEN event_type = 'url' AND
                           json_extract(event_data, '$.details.collection_source') = 'gmail'
                           THEN json_extract(event_data, '$.details.path_preview') END AS path_preview,
                       CASE WHEN event_type = 'url' AND
                           json_extract(event_data, '$.details.collection_source') = 'gmail'
                           THEN json_extract(event_data, '$.details.link_ref') END AS link_ref,
                       CASE WHEN event_type = 'email' AND
                           json_extract(event_data, '$.details.collection_source') = 'gmail'
                           THEN json_extract(event_data, '$.details.subject') END AS email_subject,
                       CASE WHEN event_type = 'email' AND
                           json_extract(event_data, '$.details.collection_source') = 'gmail'
                           THEN json_extract(event_data, '$.details.sender') END AS email_sender,
                       json_extract(event_data, '$.ml_probability') AS score,
                       json_extract(event_data, '$.severity') AS severity,
                       json_extract(event_data, '$.ml_prediction') AS prediction,
                       CASE WHEN event_type IN ('email', 'url')
                            THEN json_extract(event_data, '$.details.model') END AS model_version
                FROM security_events
            ), children AS (
                SELECT child.*
                FROM events child JOIN events parent
                    ON child.parent_event_id = parent.event_id
                WHERE child.event_type = 'url' AND child.collection_source = 'gmail'
                    AND parent.event_type = 'email' AND parent.collection_source = 'gmail'
            ), recent AS (
                SELECT * FROM events WHERE event_id NOT IN (SELECT event_id FROM children)
                ORDER BY timestamp_utc DESC, event_id LIMIT 500
            )
            SELECT * FROM recent
            UNION ALL
            SELECT children.* FROM children JOIN recent
                ON children.parent_event_id = recent.event_id
            ORDER BY timestamp_utc DESC, event_id
        """),
        "cases": read_rows("incident_lifecycle.db", """
            SELECT case_id, current_pattern, current_level, updated_at, event_ids
            FROM incident_cases ORDER BY updated_at DESC LIMIT 100
        """),
        "alerts": read_rows("case_alerts.db", """
            SELECT case_id, alert_type, correlation_level, created_at
            FROM case_alert_history ORDER BY id DESC LIMIT 100
        """),
        "history": read_rows("incident_lifecycle.db", """
            SELECT case_id, attack_pattern, correlation_level, event_count, recorded_at
            FROM incident_history
            WHERE case_id IN (SELECT case_id FROM incident_cases ORDER BY updated_at DESC LIMIT 100)
            ORDER BY recorded_at, id
        """),
    }


class DashboardHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args):
        super().__init__(*args, directory=str(ROOT / "dashboard"))

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/api/dashboard":
            try:
                body = json.dumps(dashboard_data()).encode("utf-8")
            except (OSError, ValueError, sqlite3.Error):
                self.send_error(500, "Could not read dashboard data")
                return
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
        elif path == "/methodology.pdf" and REPORT.is_file():
            body = REPORT.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "application/pdf")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif path in {"/", "/index.html", "/dashboard.css", "/dashboard.js"}:
            super().do_GET()
        else:
            self.send_error(404)

    def do_HEAD(self):
        path = urlsplit(self.path).path
        if path in {"/", "/index.html", "/dashboard.css", "/dashboard.js"}:
            super().do_HEAD()
        else:
            self.send_error(404)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", args.port), DashboardHandler) as server:
        print(f"Dashboard at http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
