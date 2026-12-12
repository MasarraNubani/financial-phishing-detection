from src.data_sources.windows_login_collector import collect_windows_login_events

checkpoint = 0
seen_ids = set()

print("=== WINDOWS BATCH COLLECTION TEST ===")

for batch_number in range(1, 4):
    events = collect_windows_login_events(
        max_events=5,
        after_record_id=checkpoint,
        oldest_first=True,
    )

    print(f"\nBatch {batch_number}: {len(events)} events")

    if not events:
        break

    ids = [int(event["record_id"]) for event in events]

    for event in events:
        print(event["record_id"], event["event_id"], event["timestamp"])

    assert ids == sorted(ids), "Events are not ordered by RecordId"
    assert all(record_id > checkpoint for record_id in ids), "Checkpoint filter failed"
    assert not seen_ids.intersection(ids), "Duplicate events detected"

    seen_ids.update(ids)
    checkpoint = max(ids)

print("\nTotal unique events:", len(seen_ids))
print("Final checkpoint:", checkpoint)
print("PASS: Batch collection without duplicates")
