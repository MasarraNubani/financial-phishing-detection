"""Feed an explicitly linked Gmail and Windows account into local event storage."""

import argparse
import hashlib
import json
import os
from pathlib import Path
from subprocess import SubprocessError
import time

import requests

from scan_gmail import authorize, gmail_get, read_message
from src.correlation.event_pipeline import process_events_persistent
from src.correlation.unified_event_store import get_source_event_status
from src.data_sources.gmail_token_store import read_token, save_token, token_path
from src.data_sources.windows_ingestion import run_windows_ingestion
from src.data_sources.windows_checkpoint import get_checkpoint, save_checkpoint
from src.data_sources.windows_login_collector import windows_login_target


def synchronize_gmail(session, account, user_id, cursor, initial_limit):
    if cursor is None:
        profile = gmail_get(session, "profile")
        if profile["emailAddress"].casefold() != account:
            raise ValueError("The authorized Gmail account does not match the configured account.")
        new_cursor = profile["historyId"]
        page = gmail_get(session, "messages", labelIds="INBOX", maxResults=initial_limit)
        message_ids = [message["id"] for message in page.get("messages", [])]
    else:
        page_token = None
        message_ids = []
        while True:
            parameters = {"startHistoryId": cursor, "labelId": "INBOX", "historyTypes": "messageAdded"}
            if page_token:
                parameters["pageToken"] = page_token
            page = gmail_get(session, "history", **parameters)
            for change in page.get("history", []):
                message_ids.extend(item["message"]["id"] for item in change.get("messagesAdded", []))
            page_token = page.get("nextPageToken")
            if not page_token:
                new_cursor = page["historyId"]
                break

    count = 0
    for message_id in dict.fromkeys(message_ids):
        source_id = hashlib.sha256(f"{account}:{message_id}".encode()).hexdigest()
        if get_source_event_status("gmail", source_id) == "COMPLETED":
            continue
        try:
            body, timestamp, subject, sender, links, quoted = read_message(session, message_id)
        except requests.HTTPError as error:
            if error.response is not None and error.response.status_code == 404:
                continue
            raise
        except (ValueError, KeyError, TypeError, LookupError):
            print("Skipped a Gmail message with unreadable content.", flush=True)
            continue
        if not body:
            continue
        result = process_events_persistent([{
            "event_type": "email", "user_id": user_id, "email_text": body,
            "subject": subject, "sender": sender,
            "email_links": links,
            "quoted_links": quoted,
            "timestamp": timestamp, "source_system": "gmail", "source_event_id": source_id,
        }])
        if get_source_event_status("gmail", source_id) != "COMPLETED":
            raise RuntimeError("A Gmail message is still pending. The monitor will retry.")
        count += len(result["unified_events"])
    return new_cursor, count


def refresh_access(client, refresh_token):
    response = requests.post("https://oauth2.googleapis.com/token", data={
        "client_id": client["client_id"], "client_secret": client["client_secret"],
        "refresh_token": refresh_token, "grant_type": "refresh_token",
    }, timeout=20)
    response.raise_for_status()
    return response.json()


def start_gmail_session(client, session, account, path, *, reauthorize=False):
    cached = None if reauthorize else read_token(path)
    tokens = None
    if cached:
        try:
            tokens = refresh_access(client, cached)
        except requests.HTTPError as error:
            response = error.response
            if response is None or response.status_code != 400 or response.json().get("error") != "invalid_grant":
                raise
            print("Saved Gmail authorization expired or was revoked. Google consent is needed.", flush=True)
            cached = None
    if tokens is None:
        tokens = authorize(client, offline=True)
    session.headers["Authorization"] = f"Bearer {tokens['access_token']}"
    profile = gmail_get(session, "profile")
    if profile["emailAddress"].casefold() != account:
        raise ValueError("The authorized Gmail account does not match the configured account.")
    refresh_token = tokens.get("refresh_token") or cached
    if not refresh_token:
        raise ValueError("Google did not return a refresh token. Run with --reauthorize and grant consent.")
    if refresh_token != cached:
        save_token(path, refresh_token)
        print("Gmail authorization saved securely for this Windows user.", flush=True)
    else:
        print("Gmail authorization restored for this Windows user.", flush=True)
    return refresh_token, time.monotonic() + int(tokens["expires_in"])


def monitor(client, args, user_id):
    path = token_path(client["client_id"], args.gmail_account)
    with requests.Session() as session:
        refresh_token, expires_at = start_gmail_session(
            client, session, args.gmail_account, path, reauthorize=args.reauthorize,
        )
        checkpoint_key = "gmail:" + hashlib.sha256(f"{args.gmail_account}:{user_id}".encode()).hexdigest()
        saved = get_checkpoint(checkpoint_key)
        cursor = str(saved) if saved is not None else None
        while True:
            try:
                if time.monotonic() >= expires_at - 60:
                    tokens = refresh_access(client, refresh_token)
                    rotated = tokens.get("refresh_token")
                    if rotated and rotated != refresh_token:
                        save_token(path, rotated)
                        refresh_token = rotated
                    session.headers["Authorization"] = f"Bearer {tokens['access_token']}"
                    expires_at = time.monotonic() + int(tokens["expires_in"])
                next_cursor, count = synchronize_gmail(session, args.gmail_account, user_id, cursor, args.initial_limit)
                save_checkpoint(checkpoint_key, int(next_cursor))
                cursor = next_cursor
                print(f"Gmail: {count} new stored detections.", flush=True)
            except requests.HTTPError as error:
                if cursor and error.response is not None and error.response.status_code == 404:
                    cursor = None
                    print("Gmail history expired. The next cycle will recheck recent Inbox messages.", flush=True)
                else:
                    print("Gmail request failed. Check Google consent and API access.", flush=True)
            except (requests.RequestException, ValueError, RuntimeError, KeyError) as error:
                print(f"Gmail synchronization could not complete ({type(error).__name__}).", flush=True)

            try:
                result = run_windows_ingestion(
                    batch_size=args.windows_batch, dry_run=False, linked_user_id=user_id,
                )
                print(f"Windows: {result['login_events']} login records processed, "
                      f"{result['history_only_events']} history records.", flush=True)
            except (OSError, RuntimeError, ValueError, SubprocessError) as error:
                print(f"Windows ingestion could not complete ({type(error).__name__}).", flush=True)
            if args.once:
                return
            time.sleep(args.interval)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--credentials", type=Path, required=True)
    parser.add_argument("--gmail-account", type=lambda value: value.strip().casefold(), required=True)
    parser.add_argument("--windows-user", default=os.environ.get("USERNAME"))
    parser.add_argument("--windows-domain", default=os.environ.get("USERDOMAIN"))
    parser.add_argument("--initial-limit", type=int, default=10, choices=range(1, 101), metavar="1-100")
    parser.add_argument("--windows-batch", type=int, default=20)
    parser.add_argument("--interval", type=int, default=60)
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--reauthorize", action="store_true", help="Request Gmail consent again")
    args = parser.parse_args()
    if not args.windows_user or not args.windows_domain or not args.gmail_account:
        parser.error("Provide the authorized Gmail address and Windows account details.")
    if args.interval < 15 or args.windows_batch < 1:
        parser.error("--interval must be at least 15 and --windows-batch must be positive.")
    os.environ["FPD_WINDOWS_USERNAME"] = args.windows_user
    os.environ["FPD_WINDOWS_DOMAIN"] = args.windows_domain
    username, domain = windows_login_target()
    try:
        client = json.loads(args.credentials.read_text(encoding="utf-8-sig"))["installed"]
        monitor(client, args, f"{domain}\\{username}")
    except KeyboardInterrupt:
        print("Monitor stopped.")
    except (OSError, ValueError, KeyError, SubprocessError, requests.RequestException) as error:
        parser.exit(1, f"Monitor setup failed ({type(error).__name__}). Check the OAuth client and consent.\n")


if __name__ == "__main__":
    main()
