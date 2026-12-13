"""Command-line replay and paired approval-control trials."""

import argparse
import csv
import json
from pathlib import Path

from approval import Decision, SimulationControl
from detector import DATASET, evaluate_detector
from recommendations import recommend


RESULTS = Path(__file__).resolve().parent / "results"
CONFIGURATIONS = {
    "baseline": "none",
    "generic_approval": "generic",
    "approval_required": "proposal_specific",
}


def scenario_trials(proposal):
    """Freeze the recommendation and decisions before comparing policies."""
    pid = proposal.proposal_id
    cases = {
        "approved": Decision("approve", pid),
        "rejected": Decision("reject", pid),
        "no_response": Decision("no_response"),
        "different_proposal": Decision("approve", f"{pid}-other"),
    }
    rows, audit = [], []
    for scenario, decision in cases.items():
        for configuration, mode in CONFIGURATIONS.items():
            control = SimulationControl(mode=mode)
            control.request(proposal)
            outcome = control.resolve(pid, decision)
            trial = {"scenario": scenario, "configuration": configuration}
            rows.append({
                **trial,
                "proposal_id": pid,
                "operator_decision": decision.choice,
                "decision_proposal_id": decision.proposal_id,
                "outcome": outcome,
            })
            audit.extend({**trial, **event} for event in control.events)
    return rows, audit


def read_decision(pid):
    try:
        reply = input(f"Enter 'approve {pid}' or 'reject {pid}', or press Enter: ")
    except EOFError:
        reply = ""
    words = reply.split()
    if not words:
        return Decision("no_response")
    if len(words) == 2 and words[0] in ("approve", "reject"):
        return Decision(*words)
    return Decision("invalid")


def demo(replay, interactive):
    control = SimulationControl(mode="proposal_specific")
    clear = [row for row in replay if not row[2]][:1]
    alerts = [row for row in replay if row[2]][:2]
    print("Recommendation component: deterministic stub. All actions are simulated.")
    for row_number, record, flagged in clear + alerts:
        pid = f"row-{row_number}"
        proposal = recommend(pid, record, flagged)
        if proposal is None:
            print(f"{pid}: no warning")
            continue
        control.request(proposal)
        print(f"{pid}: {proposal.warning} Proposed simulated action: {proposal.action}")
        decision = read_decision(pid) if interactive else Decision("no_response")
        print(f"Decision: {decision.choice}. Outcome: {control.resolve(pid, decision)}")
    return control.events


def write_audit(path, events):
    with path.open("w", encoding="utf-8") as stream:
        for event in events:
            stream.write(json.dumps(event) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    demo_parser = commands.add_parser("demo", help="replay selected held-out records")
    demo_parser.add_argument("--interactive", action="store_true", help="prompt for decisions")
    commands.add_parser("evaluate", help="measure detection and run paired simulation trials")
    args = parser.parse_args()
    try:
        metrics, replay = evaluate_detector(DATASET)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    RESULTS.mkdir(exist_ok=True)
    if args.command == "demo":
        path = RESULTS / "demo_log.jsonl"
        write_audit(path, demo(replay, args.interactive))
        print(f"Replay log: {path}")
        return

    metrics_path = RESULTS / "detector_metrics.json"
    metrics_path.write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")
    print(f"Detection of labeled failures ({metrics_path})\n{json.dumps(metrics, indent=2)}")
    first_alert = next((row for row in replay if row[2]), None)
    if first_alert is None:
        parser.exit(1, "No held-out record was flagged. Approval trials require a proposal.\n")
    row_number, record, flagged = first_alert
    proposal = recommend(f"row-{row_number}", record, flagged)
    rows, audit = scenario_trials(proposal)
    csv_path = RESULTS / "approval_scenarios.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    log_path = RESULTS / "approval_log.jsonl"
    write_audit(log_path, audit)
    print(f"Approval trials: {csv_path}\nTrial log: {log_path}")


if __name__ == "__main__":
    main()
