
import json
import urllib.request
import urllib.error
from pathlib import Path

MODEL = "qwen3:1.7b"
OLLAMA_URL = "http://127.0.0.1:11434/api/generate"

INPUT_PATH = Path(
    "data/unified/correlated_incidents_v5_test.json"
)

OUTPUT_PATH = Path(
    "data/unified/qwen_incident_analysis_test.json"
)


def prepare_incident(incident):
    return {
        "event_count": incident["event_count"],
        "duration_minutes": incident["duration_minutes"],
        "event_types": incident["event_types"],
        "correlation_pattern": incident["attack_pattern"],
        "correlation_level": incident["correlation_level"],
        "average_ml_probability": incident["average_ml_probability"],
        "max_ml_probability": incident["max_ml_probability"],
        "events": [
            {
                "event_type": event["event_type"],
                "timestamp": event["timestamp"],
                "ml_probability": event["ml_probability"],
                "severity": event["severity"]
            }
            for event in incident["events"]
        ]
    }


def analyze_incident(incident):
    safe_data = prepare_incident(incident)

    prompt = (
        "You are a cybersecurity incident analysis assistant. "
        "Analyze the following correlated financial phishing "
        "security signals. These are test signals and may include "
        "synthetic events or rule-derived labels. "
        "Do not claim that an attack, account takeover, or fraud "
        "has been confirmed. "
        "Treat model probabilities as classifier scores, not "
        "proof of compromise. "
        "The correlation pattern is a heuristic, not ground truth. "
        "Do not invent evidence. "
        "Return a JSON object containing exactly these fields: "
        "summary, suspected_attack_pattern, supporting_evidence, "
        "uncertainties, recommended_actions. "
        "Use arrays of strings for supporting_evidence, "
        "uncertainties, and recommended_actions. "
        "Write in clear English.\n\n"
        "INCIDENT DATA:\n"
        + json.dumps(safe_data, ensure_ascii=False)
    )

    payload = {
        "model": MODEL,
        "prompt": prompt,
        "stream": False,
        "format": "json",
        "options": {
            "temperature": 0
        }
    }

    request = urllib.request.Request(
        OLLAMA_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    with urllib.request.urlopen(
        request, timeout=180
    ) as response:
        result = json.load(response)

    analysis = json.loads(result["response"])

    required = {
        "summary",
        "suspected_attack_pattern",
        "supporting_evidence",
        "uncertainties",
        "recommended_actions"
    }

    if not isinstance(analysis, dict) or not required.issubset(analysis):
        raise ValueError("Qwen returned an incomplete analysis")

    return analysis


def main():
    incidents = json.loads(
        INPUT_PATH.read_text(encoding="utf-8")
    )

    results = []

    for incident in incidents:
        print("Analyzing incident:", incident["incident_id"])

        analysis = analyze_incident(incident)

        results.append({
            "incident_id": incident["incident_id"],
            "model": MODEL,
            "analysis": analysis
        })

        print("SUMMARY:", analysis["summary"])

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(
        json.dumps(results, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )

    print("ANALYZED INCIDENTS:", len(results))
    print("OUTPUT:", OUTPUT_PATH)
    print("SUCCESS: Qwen incident analysis completed.")


if __name__ == "__main__":
    main()
