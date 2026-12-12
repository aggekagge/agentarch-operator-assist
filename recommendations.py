"""Replaceable deterministic recommendation stub for the local simulation."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Proposal:
    proposal_id: str
    action: str
    warning: str


def recommend(proposal_id, record, flagged):
    if not flagged:
        return None
    readings = ", ".join(f"{name}={value}" for name, value in record.items())
    return Proposal(
        proposal_id, "pause line",
        f"Deterministic stub: detector flagged this record. Observed {readings}."
    )
