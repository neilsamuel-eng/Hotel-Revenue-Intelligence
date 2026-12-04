"""Verify distinct Vertex-driven advisor routes on an explicitly approved HTTPS deployment."""

import argparse
import json
import os
from time import perf_counter
from urllib.parse import urlsplit

import requests

CASES = (
    ("What is the cancellation deadline?", "search_policies", "Policy: "),
    (
        "Which distribution channels had bookings on the previous day?",
        "channel_metrics",
        "",
    ),
    (
        "Recommend a nightly rate and booking limit for the conference weekend.",
        "optimize_strategy",
        "",
    ),
)


def response(
    session: requests.Session, url: str, question: str, csrf: str
) -> tuple[str, dict]:
    request = session.post(
        url + "/api/investigations",
        headers={"X-CSRF-Token": csrf},
        json={"question": question, "stay": "2017-09-01"},
        timeout=15,
    )
    request.raise_for_status()
    investigation = request.json()["investigation_id"]
    with session.get(
        url + f"/api/investigations/{investigation}/events",
        stream=True,
        timeout=(5, 100),
    ) as stream:
        stream.raise_for_status()
        event = ""
        for line in stream.iter_lines(decode_unicode=True):
            if line.startswith("event: "):
                event = line[7:]
            if event == "result" and line.startswith("data: "):
                return investigation, json.loads(line[6:])
    raise RuntimeError("Managed investigation returned no result")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument(
        "--confirm-approved-managed-validation", required=True, action="store_true"
    )
    parser.add_argument("--approve-simulated-mutation", action="store_true")
    args = parser.parse_args()
    url = args.url.rstrip("/")
    endpoint = urlsplit(url)
    if (
        endpoint.scheme != "https"
        or not endpoint.hostname
        or endpoint.username
        or endpoint.query
        or endpoint.path
    ):
        raise ValueError("Use the explicitly approved HTTPS workbench origin")
    report = []
    paths = set()
    with requests.Session() as session:
        invite = session.post(
            url + "/api/sessions",
            json={"token": os.environ["HOTEL_VALIDATION_INVITE"]},
            timeout=10,
        )
        invite.raise_for_status()
        csrf = invite.json()["csrf_token"]
        for question, expected, prefix in CASES:
            start = perf_counter()
            investigation, result = response(session, url, prefix + question, csrf)
            if result.get("planning") != "vertex" or expected not in result.get(
                "tools_used", []
            ):
                raise ValueError(
                    f"Did not observe a genuine Vertex route executing {expected}"
                )
            if not result.get("summary") or not result.get("summary_sources"):
                raise ValueError(
                    "A live response is missing a verified grounded summary"
                )
            paths.add(tuple(sorted(result["selected_tools"])))
            entry = {
                "question": question,
                "model_selected_tools": result["selected_tools"],
                "executed_tools": result["tools_used"],
                "citations": result["summary_sources"],
                "status": result["status"],
                "seconds": round(perf_counter() - start, 3),
            }
            if expected == "optimize_strategy" and args.approve_simulated_mutation:
                for action, expected_status in (
                    ("approval", "applied"),
                    ("rollback", "rolled_back"),
                ):
                    mutation = session.post(
                        url + f"/api/investigations/{investigation}/{action}",
                        headers={"X-CSRF-Token": csrf},
                        json={
                            "strategy_hash": result["strategy_hash"],
                            "approved": True,
                        },
                        timeout=30,
                    )
                    mutation.raise_for_status()
                    if mutation.json()["status"] != expected_status:
                        raise ValueError("Unexpected managed simulated mutation result")
                    entry[action] = expected_status
            report.append(entry)
    if len(paths) != len(CASES):
        raise ValueError("The real model did not produce distinct routes")
    print(json.dumps({"live_vertex": True, "cases": report}, indent=2))


if __name__ == "__main__":
    main()
