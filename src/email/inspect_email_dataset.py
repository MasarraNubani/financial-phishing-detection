from pathlib import Path
from email import policy
from email.parser import BytesParser


BASE_DIR = Path("data/raw/emails")

DATASETS = {
    "ham": BASE_DIR / "easy_ham",
    "spam": BASE_DIR / "spam",
}


def extract_body(message):
    """Extract plain-text content from an email message."""
    body_parts = []

    if message.is_multipart():
        for part in message.walk():
            content_type = part.get_content_type()

            if content_type == "text/plain":
                try:
                    body_parts.append(part.get_content())
                except Exception:
                    pass
    else:
        try:
            body_parts.append(message.get_content())
        except Exception:
            pass

    return "\n".join(body_parts)


def inspect_dataset():
    total_messages = 0

    for label, folder in DATASETS.items():

        files = [
            file
            for file in folder.iterdir()
            if file.is_file() and file.name != "cmds"
        ]

        with_subject = 0
        with_sender = 0
        html_messages = 0
        multipart_messages = 0
        empty_body = 0
        parsing_errors = 0

        for file in files:
            try:
                with file.open("rb") as f:
                    message = BytesParser(
                        policy=policy.default
                    ).parse(f)

                if message.get("Subject"):
                    with_subject += 1

                if message.get("From"):
                    with_sender += 1

                if message.is_multipart():
                    multipart_messages += 1

                has_html = False

                if message.is_multipart():
                    for part in message.walk():
                        if part.get_content_type() == "text/html":
                            has_html = True
                            break
                else:
                    if message.get_content_type() == "text/html":
                        has_html = True

                if has_html:
                    html_messages += 1

                body = extract_body(message)

                if not body.strip():
                    empty_body += 1

            except Exception:
                parsing_errors += 1

        total_messages += len(files)

        print("=" * 50)
        print(f"Dataset: {label.upper()}")
        print(f"Messages: {len(files)}")
        print(f"With Subject: {with_subject}")
        print(f"With Sender: {with_sender}")
        print(f"HTML Messages: {html_messages}")
        print(f"Multipart Messages: {multipart_messages}")
        print(f"Empty Plain-Text Body: {empty_body}")
        print(f"Parsing Errors: {parsing_errors}")

    print("=" * 50)
    print(f"Total Messages: {total_messages}")


if __name__ == "__main__":
    inspect_dataset()