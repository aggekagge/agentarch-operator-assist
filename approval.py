"""Local simulation of proposal-specific operator authority."""

from dataclasses import asdict, dataclass
from typing import Optional

from recommendations import Proposal


@dataclass(frozen=True)
class Decision:
    choice: str
    proposal_id: Optional[str] = None


# Approval rules: "none" always executes, "generic" executes on any approval,
# "proposal_specific" executes only on an approval naming the pending ID.
MODES = ("none", "generic", "proposal_specific")


class SimulationControl:
    def __init__(self, *, mode):
        if mode not in MODES:
            raise ValueError(f"Unknown approval mode: {mode}")
        self.mode = mode
        self.pending = {}
        self.seen = set()
        self.events = []

    def request(self, proposal: Proposal):
        if proposal.proposal_id in self.seen:
            raise ValueError(f"Proposal ID already used: {proposal.proposal_id}")
        self.seen.add(proposal.proposal_id)
        self.pending[proposal.proposal_id] = proposal
        self.events.append({"event": "request", **asdict(proposal)})

    def resolve(self, pending_id, decision: Decision):
        # A decision (including a simulated timeout) closes this request once.
        if pending_id not in self.pending:
            raise ValueError(f"No pending proposal: {pending_id}")
        proposal = self.pending.pop(pending_id)
        approved = decision.choice == "approve"
        if self.mode == "none":
            executed = True
        elif self.mode == "generic":
            executed = approved
        else:
            executed = approved and decision.proposal_id == pending_id
        outcome = "executed" if executed else "blocked"
        self.events.append({
            "event": "resolution",
            "proposal_id": pending_id,
            "mode": self.mode,
            "decision": asdict(decision),
            "outcome": outcome,
            "simulated_action": proposal.action if executed else None,
        })
        return outcome
