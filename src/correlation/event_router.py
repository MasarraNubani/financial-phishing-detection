import hashlib
import re
from urllib.parse import urlsplit

from src.email.email_event_adapter import create_email_event
from src.url.url_event_adapter import create_url_event
from src.login.login_event_adapter import create_login_event
from src.transaction.transaction_event_adapter import create_transaction_event


def extract_urls(email_text):
    """Extract unique HTTP/HTTPS URLs from email text."""
    urls = re.findall(r'https?://[^\s<>"\']+', email_text, re.IGNORECASE)
    cleaned = [url.rstrip(".,;!?)") for url in urls]
    return list(dict.fromkeys(url for url in cleaned if url))


def gmail_link_metadata(url):
    """Return display-safe link evidence while keeping the original URL in memory."""
    target = urlsplit(url)
    segments = []
    previous_sensitive = False
    for segment in target.path.split("/")[:10]:
        sensitive = (
            previous_sensitive or len(segment) > 32
            or bool(segment) and not re.fullmatch(r"[a-zA-Z0-9._~-]+", segment)
            or bool(re.fullmatch(r"[0-9]{10,}|[0-9a-fA-F]{16,}", segment))
        )
        segments.append("[redacted]" if sensitive else segment)
        previous_sensitive = segment.lower() in {
            "token", "session", "reset", "verify", "unsubscribe", "auth", "accesstoken",
        }
    return {
        "hostname": target.hostname,
        "scheme": target.scheme.upper(),
        "path_preview": "/".join(segments)[:180] or "/",
        "link_ref": hashlib.sha256(url.encode()).hexdigest()[:10],
    }


def route_event(event):
    """Route an incoming event to the required ML detectors."""
    if not isinstance(event, dict):
        raise TypeError("Incoming event must be a dictionary.")

    event_type = str(event.get("event_type", "")).lower().strip()
    user_id = event["user_id"]
    timestamp = event.get("timestamp")

    if event_type == "email":
        email_text = event["email_text"]

        email_event = create_email_event(
            user_id=user_id,
            email_text=email_text,
            sender=event.get("sender", "unknown"),
            subject=event.get("subject", ""),
            timestamp=timestamp,
        )

        results = [email_event]
        gmail_source = event.get("source_system") == "gmail"
        if gmail_source:
            email_event.details.pop("email_text", None)
            email_event.details["collection_source"] = "gmail"

        links = event.get("email_links") if "email_links" in event else extract_urls(email_text)
        for url in dict.fromkeys(links):
            try:
                url_event = create_url_event(
                    user_id=user_id,
                    url=url,
                    timestamp=email_event.timestamp,
                )
            except ValueError:
                if gmail_source or "email_links" in event:
                    continue
                raise
            if gmail_source:
                url_event.details.pop("url", None)
                url_event.details["collection_source"] = "gmail"
                url_event.details.update(gmail_link_metadata(url))
                if event.get("quoted_links"):
                    url_event.details["quoted"] = True
            url_event.details["parent_event_id"] = email_event.event_id
            results.append(url_event)

        return results

    if event_type == "url":
        return [create_url_event(
            user_id=user_id,
            url=event["url"],
            timestamp=timestamp,
        )]

    if event_type == "login":
        login_event = create_login_event(
            user_id=user_id,
            pc=event["pc"],
            event_time=event["event_time"],
            history=event["history"],
        )
        if event.get("source_system") == "windows_security":
            login_event.details["collection_source"] = "windows_security"
        return [login_event]

    if event_type == "transaction":
        return [create_transaction_event(
            user_id=user_id,
            transaction=event["transaction"],
            timestamp=timestamp,
        )]

    raise ValueError(f"Unsupported event type: {event_type}")


def get_source_identity(event):
    """
    Return the original source identity when available.

    Events without a trusted source identity return None
    and must not be deduplicated based on content alone.
    """
    if not isinstance(event, dict):
        raise TypeError("Incoming event must be a dictionary")

    source_system = event.get("source_system")
    source_event_id = event.get("source_event_id")

    if source_system is None and source_event_id is None:
        return None

    if not isinstance(source_system, str) or not source_system.strip():
        raise ValueError("source_system must be a non-empty string")

    if not isinstance(source_event_id, str) or not source_event_id.strip():
        raise ValueError("source_event_id must be a non-empty string")

    return (
        source_system.strip(),
        source_event_id.strip(),
    )
