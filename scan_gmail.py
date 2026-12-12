"""Scan recent Inbox messages with the project's email and URL detectors."""

import argparse
import base64
from datetime import datetime, timezone
from email import policy
from email.parser import BytesParser
import hashlib
from html.parser import HTMLParser
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import re
import secrets
import time
from urllib.parse import parse_qs, quote, urlencode, urlsplit
import webbrowser

import requests


SCOPE = "https://www.googleapis.com/auth/gmail.readonly"
API = "https://gmail.googleapis.com/gmail/v1/users/me"


def authorize(client, *, offline=False):
    state = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(
        hashlib.sha256(verifier.encode("ascii")).digest()
    ).decode("ascii").rstrip("=")
    callback = {}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def setup(self):
            self.request.settimeout(3)
            super().setup()

        def do_GET(self):
            target = urlsplit(self.path)
            parameters = parse_qs(target.query)
            received_state = parameters.get("state", [""])[0]
            if target.path != "/" or received_state != state:
                self.send_error(400, "Invalid authorization response")
                return
            callback.update(parameters)
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(b"Return to the Gmail scanner terminal to see the result.")

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        server.timeout = 1
        redirect = f"http://127.0.0.1:{server.server_port}/"
        query = urlencode({
            "client_id": client["client_id"],
            "redirect_uri": redirect,
            "response_type": "code",
            "scope": SCOPE,
            "state": state,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
            "prompt": "consent select_account" if offline else "select_account",
            "access_type": "offline" if offline else "online",
        })
        url = f"https://accounts.google.com/o/oauth2/v2/auth?{query}"
        if not webbrowser.open(url):
            raise ValueError("Could not open the browser for Google consent.")
        deadline = time.monotonic() + 180
        while not callback and time.monotonic() < deadline:
            server.handle_request()

    if "code" not in callback:
        raise ValueError("Google consent was declined or timed out.")

    response = requests.post("https://oauth2.googleapis.com/token", data={
        "client_id": client["client_id"],
        "client_secret": client["client_secret"],
        "code": callback["code"][0],
        "code_verifier": verifier,
        "grant_type": "authorization_code",
        "redirect_uri": redirect,
    }, timeout=20)
    response.raise_for_status()
    tokens = response.json()
    return tokens if offline else tokens["access_token"]


class EmailHTML(HTMLParser):
    VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input",
                 "link", "meta", "param", "source", "track", "wbr"}

    def __init__(self, *, include_quotes=False):
        super().__init__()
        self.include_quotes = include_quotes
        self.text = []
        self.links = []
        self.hidden = []

    def handle_starttag(self, tag, attrs):
        if self.hidden:
            if tag not in self.VOID_TAGS:
                self.hidden.append(tag)
            return
        attributes = dict(attrs)
        style = re.sub(r"\s+", "", (attributes.get("style") or "").lower())
        classes = (attributes.get("class") or "").lower().split()
        quoted = tag == "blockquote" or bool({"gmail_quote", "gmail_quote_container"}.intersection(classes))
        if (tag in {"head", "script", "style", "template"}
                or (quoted and not self.include_quotes)
                or "hidden" in attributes or "display:none" in style
                or "visibility:hidden" in style):
            if tag not in self.VOID_TAGS:
                self.hidden.append(tag)
            return
        if tag == "a":
            for name, value in attrs:
                if name == "href" and value and value.lower().startswith(("https://", "http://")):
                    self.links.append(value)

    def handle_endtag(self, tag):
        if tag in self.hidden:
            index = len(self.hidden) - 1 - self.hidden[::-1].index(tag)
            del self.hidden[index:]

    def handle_data(self, data):
        if not self.hidden:
            self.text.append(data)


def message_content(message):
    from src.correlation.event_router import extract_urls

    body = message.get_body(preferencelist=("plain", "html"))
    if body is None:
        return "", [], False
    plain = body.get_content().strip() if body.get_content_subtype() == "plain" else ""
    html_body = message.get_body(preferencelist=("html",))
    if html_body is None:
        lines = []
        for line in plain.splitlines():
            if re.match(r"^(On .+ wrote:|-{2,}\s*(Original Message|Forwarded message)\s*-{2,})$", line.strip(), re.I):
                break
            if not line.lstrip().startswith(">"):
                lines.append(line)
        links = extract_urls("\n".join(lines))
        if links:
            return plain, links, False
        quoted_links = extract_urls(plain)
        return plain, quoted_links, bool(quoted_links)
    parser = EmailHTML()
    parser.feed(html_body.get_content())
    visible = " ".join(parser.text).strip()
    links = list(dict.fromkeys([*parser.links, *extract_urls(visible)]))
    if links:
        return plain or visible or " ".join(links), links, False
    quoted = EmailHTML(include_quotes=True)
    quoted.feed(html_body.get_content())
    quoted_links = list(dict.fromkeys([*quoted.links, *extract_urls(" ".join(quoted.text))]))
    return plain or visible or " ".join(quoted_links), quoted_links, bool(quoted_links)


def gmail_get(session, path, **params):
    response = session.get(f"{API}/{path}", params=params, timeout=20)
    response.raise_for_status()
    return response.json()


def read_message(session, message_id):
    message = gmail_get(session, "messages/" + quote(message_id, safe=""), format="raw")
    raw = message["raw"]
    decoded = base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4))
    parsed = BytesParser(policy=policy.default).parsebytes(decoded)
    timestamp = datetime.fromtimestamp(int(message["internalDate"]) / 1000, timezone.utc)
    subject = str(parsed.get("Subject", "")).strip()[:250]
    sender = str(parsed.get("From", "")).strip()[:250]
    body, links, quoted = message_content(parsed)
    return body, timestamp.isoformat(), subject, sender, links, quoted


def scan_inbox(session, limit):
    from src.correlation.event_router import route_event

    messages = gmail_get(session, "messages", labelIds="INBOX", maxResults=limit).get("messages", [])
    results = []
    for index, entry in enumerate(messages, 1):
        try:
            body, timestamp, subject, sender, links, quoted = read_message(session, entry["id"])
            if not body:
                results.append({"message": index, "status": "no_text"})
                continue
            events = route_event({
                "event_type": "email",
                "user_id": "gmail-scan",
                "timestamp": timestamp,
                "email_text": body,
                "subject": subject,
                "sender": sender,
                "email_links": links,
                "quoted_links": quoted,
                "source_system": "gmail",
            })
        except requests.HTTPError as error:
            if error.response is None or error.response.status_code != 404:
                raise
            results.append({"message": index, "status": "message_unavailable"})
            continue
        except (ValueError, KeyError, TypeError, LookupError):
            results.append({"message": index, "status": "unreadable_message"})
            continue

        results.append({
            "message": index,
            "subject": subject,
            "sender": sender,
            "received_at": timestamp,
            "detections": [
                {"type": event.event_type, "prediction": event.ml_prediction,
                 "score": event.ml_probability, "severity": event.severity,
                 "hostname": event.details.get("hostname"), "scheme": event.details.get("scheme"),
                 "path_preview": event.details.get("path_preview"), "link_ref": event.details.get("link_ref"),
                 "model_version": event.details.get("model"),
                 "quoted": event.details.get("quoted")}
                for event in events
            ],
        })
    return results


def save_dashboard_scan(results):
    from tempfile import NamedTemporaryFile

    destination = Path(__file__).resolve().parent / "data/runtime/gmail_dashboard.json"
    destination.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=destination.parent, delete=False,
    ) as temporary:
        json.dump({
            "scanned_at": datetime.now(timezone.utc).isoformat(),
            "messages": results,
        }, temporary)
    temporary_path = Path(temporary.name)
    try:
        temporary_path.replace(destination)
    finally:
        temporary_path.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--credentials", required=True, type=Path, help="Google Desktop OAuth client JSON")
    parser.add_argument("--limit", type=int, default=10, help="Maximum Inbox messages (1-100)")
    parser.add_argument("--dashboard", action="store_true", help="Save a summary for the local dashboard")
    args = parser.parse_args()
    if not 1 <= args.limit <= 100:
        parser.error("--limit must be between 1 and 100")

    try:
        client = json.loads(args.credentials.read_text(encoding="utf-8-sig"))["installed"]
        with requests.Session() as session:
            session.headers["Authorization"] = f"Bearer {authorize(client)}"
            results = scan_inbox(session, args.limit)
            if args.dashboard:
                save_dashboard_scan(results)
            print(json.dumps(results, indent=2))
    except requests.HTTPError as error:
        status = error.response.status_code if error.response is not None else "unknown"
        parser.exit(1, f"Google returned HTTP {status}. Check Gmail API access and OAuth configuration.\n")
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, f"Gmail scan stopped ({type(error).__name__}). Check the Desktop OAuth JSON and browser consent.\n")
    except requests.RequestException:
        parser.exit(1, "Could not reach Google. Check your internet connection.\n")


if __name__ == "__main__":
    main()
