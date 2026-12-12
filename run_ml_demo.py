"""Run the four production detectors with fixed synthetic inputs."""
import argparse
import json

from src.correlation.event_router import route_event
from src.transaction.predict_transaction import load_model


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--email", action="append", metavar="TEXT",
        help="Classify email text. Repeat to submit multiple emails in one run.",
    )
    args = parser.parse_args()

    if args.email and any(not message.strip() for message in args.email):
        parser.error("--email text must not be empty")

    timestamp = "2026-11-22T12:00:00+00:00"
    link = "https://example.test/account"
    common = {"user_id": "demo-user", "timestamp": timestamp}
    if args.email:
        examples = [
            dict(common, event_type="email", email_text=message)
            for message in args.email
        ]
    else:
        examples = demo_examples(common, link)

    results = []
    for input_index, example in enumerate(examples, start=1):
        events = route_event(example)
        for event in events:
            results.append({
                "input_index": input_index,
                "input_type": example["event_type"],
                "event_type": event.event_type,
                "classification": event.details["classification"],
                "prediction": event.ml_prediction,
                "probability": event.ml_probability,
                "threshold": event.details["decision_threshold"],
                "linked_to_email": (
                    example["event_type"] == "email"
                    and event.event_type == "url"
                    and event.details.get("parent_event_id") == events[0].event_id
                ),
            })

    print(json.dumps(results, indent=2))


def demo_examples(common, link):
    _, transaction_features = load_model()
    return [
        dict(common, event_type="email", email_text=f"Account notice {link} {link}"),
        dict(common, event_type="url", url=link),
        dict(common, event_type="login", pc="DEMO-PC", event_time=common["timestamp"], history=[
            {
                "user": common["user_id"],
                "pc": "DEMO-PC",
                "activity": "Logoff",
                "datetime": "2026-11-22T11:45:00+00:00",
            },
        ]),
        dict(common, event_type="transaction", transaction={
            name: 0.0 for name in transaction_features
        }),
    ]


if __name__ == "__main__":
    main()
