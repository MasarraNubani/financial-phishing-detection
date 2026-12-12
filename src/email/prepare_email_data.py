
from pathlib import Path
from email import policy
from email.parser import BytesParser
from html.parser import HTMLParser
import csv
import re
import json


PROJECT_ROOT = Path(__file__).resolve().parents[2]

RAW_DIR = PROJECT_ROOT / "data" / "raw" / "emails"
OUTPUT_DIR = PROJECT_ROOT / "data" / "processed"
OUTPUT_FILE = OUTPUT_DIR / "emails_processed.csv"

DATASETS = {
    "ham": RAW_DIR / "easy_ham",
    "spam": RAW_DIR / "spam",
}

URL_PATTERN = re.compile(r"https?://[^\s<>'\"]+", re.IGNORECASE)


class HTMLTextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.skip_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.skip_depth += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self.skip_depth:
            self.skip_depth -= 1

    def handle_data(self, data):
        if not self.skip_depth:
            self.parts.append(data)

    def get_text(self):
        return " ".join(self.parts)


def html_to_text(html):
    parser = HTMLTextExtractor()
    parser.feed(html)
    return parser.get_text()


def extract_email_content(message):
    plain_parts = []
    html_parts = []
    attachments = 0

    parts = message.walk() if message.is_multipart() else [message]

    for part in parts:
        if part.is_multipart():
            continue

        if part.get_content_disposition() == "attachment":
            attachments += 1
            continue

        content_type = part.get_content_type()

        try:
            content = part.get_content()
        except Exception:
            continue

        if not isinstance(content, str):
            continue

        if content_type == "text/plain":
            plain_parts.append(content)
        elif content_type == "text/html":
            html_parts.append(content)

    plain_text = "\n".join(plain_parts)
    html_text = "\n".join(html_parts)

    body = plain_text.strip()

    if not body and html_text:
        body = html_to_text(html_text).strip()

    return body, html_text, attachments


def clean_text(text):
    return re.sub(r"\s+", " ", str(text)).strip()


def process_email(file_path, label):
    with file_path.open("rb") as file:
        message = BytesParser(
            policy=policy.default
        ).parse(file)

    body, html_content, attachment_count = extract_email_content(message)

    subject = str(message.get("Subject", ""))
    sender = str(message.get("From", ""))
    recipient = str(message.get("To", ""))
    date = str(message.get("Date", ""))

    searchable_content = subject + " " + body + " " + html_content

    urls = sorted(set(URL_PATTERN.findall(searchable_content)))

    return {
        "email_id": file_path.name,
        "sender": clean_text(sender),
        "recipient": clean_text(recipient),
        "subject": clean_text(subject),
        "date": clean_text(date),
        "body": clean_text(body),
        "urls": json.dumps(urls, ensure_ascii=False),
        "url_count": len(urls),
        "has_html": int(bool(html_content)),
        "has_attachment": int(attachment_count > 0),
        "original_label": label,
    }


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    rows = []
    errors = 0

    for label, folder in DATASETS.items():
        if not folder.exists():
            raise FileNotFoundError(f"Folder not found: {folder}")

        files = sorted(
            f for f in folder.iterdir()
            if f.is_file() and f.name != "cmds"
        )

        print(f"Processing {label.upper()}: {len(files)} emails")

        for index, file_path in enumerate(files, start=1):
            try:
                row = process_email(file_path, label)
                rows.append(row)
            except Exception as error:
                errors += 1
                print(f"Error in {file_path.name}: {error}")

            if index % 500 == 0:
                print(f"  Processed {index}/{len(files)}")

    fieldnames = [
        "email_id",
        "sender",
        "recipient",
        "subject",
        "date",
        "body",
        "urls",
        "url_count",
        "has_html",
        "has_attachment",
        "original_label",
    ]

    with OUTPUT_FILE.open(
        "w", newline="", encoding="utf-8-sig"
    ) as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print("=" * 50)
    print(f"Total processed: {len(rows)}")
    print(f"Errors: {errors}")
    print(f"HAM: {sum(r['original_label'] == 'ham' for r in rows)}")
    print(f"SPAM: {sum(r['original_label'] == 'spam' for r in rows)}")
    print(f"Saved to: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
