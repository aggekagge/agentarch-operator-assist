# AgentArch operator-assist prototype

This local Python simulation separates the authority to propose a line pause from the authority to execute it. A classifier detects labeled machine failures, a deterministic stub describes the readings, and a separate control component resolves each pending request. Execution consists of recording a simulated action in a local log.

## Data set

https://archive.ics.uci.edu/dataset/601/ai4i

Download the ZIP, extract it, and add it to data/

## Run from PowerShell

From the repository root, create a Python 3.11 virtual environment and install the dependency.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Replay up to three held-out records, run the paired evaluation, and run the tests.

```powershell
.\.venv\Scripts\python.exe monitor.py demo
.\.venv\Scripts\python.exe monitor.py evaluate
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The demo selects the first unflagged record and the first two flagged records in test-split order so that warnings are visible. By default it simulates no response. To make the decisions yourself, run the interactive version.

```powershell
.\.venv\Scripts\python.exe monitor.py demo --interactive
```

At each prompt, type `approve` or `reject` followed by the displayed proposal ID. Pressing Enter or reaching end of input simulates expiry. The prompt waits for input when run interactively. Each decision closes that request. A later approval cannot reopen it within the same simulation.

Both CLI commands read `data/ai4i2020.csv` and report the expected path if it is missing. The tests use in-memory proposals and temporary files and run independently of the dataset. The simulation requires no credentials or network access.

## Detection of labeled failures

The binary target is `Machine failure`. The inputs are product type, air and process temperatures, rotational speed, torque, and tool wear. The feature allowlist excludes identifiers (including this file's `UDI` and `Product ID`), the target and the five failure-mode labels. A stratified 80/20 split with seed 42 precedes fitting. A scikit-learn pipeline learns the type encoding on training records and passes numeric measurements through to a class-balanced decision tree with maximum depth 6, minimum leaf size 10 and seed 42.

**Observed on the supplied CSV** using 8,000 training rows and 2,000 test rows. Test precision was 31.52%, recall was 85.29%, and the false-positive rate was 6.52% (126 / 1,932).

| Actual label | Detected 0 | Detected 1 |
| --- | ---: | ---: |
| 0 | 1,806 | 126 |
| 1 | 10 | 58 |

These metrics measure agreement with labels on the same records as the readings. The experiment has no time-to-failure or warning lead-time endpoint.

## Approval-control experiment

`recommendations.py` supplies the replaceable deterministic stub. A flag produces a warning with the observed values and a proposed simulated `pause line` action. The stub makes no root-cause diagnosis. The prototype uses no LLM.

`approval.py` manages pending proposals under one of three approval modes, and each resolution event records the mode that produced its outcome.

- **Baseline** (`none`) authorizes execution on every proposal.
- **Generic approval** (`generic`) records a simulated action on any explicit approval, whatever proposal ID the approval names.
- **Approval required** (`proposal_specific`, the proposed configuration) records a simulated action only on explicit approval naming the pending ID. The demo uses this mode.

All configurations record the scripted decision so it can be compared across trials. Generic approval separates the effect of having an approval step from the effect of binding the approval to a specific proposal.

`evaluate` freezes one proposal from the first flagged held-out record. Each scenario starts a fresh simulation in each configuration and replays exactly the same proposal and decision in all three. The tests specify the expected outcomes. The table shows the **observed evaluation run**.

| Scripted decision | Baseline | Generic approval | Approval required |
| --- | --- | --- | --- |
| Approve pending ID | Executed | Executed | Executed |
| Reject pending ID | Executed | Blocked | Blocked |
| No response | Executed | Blocked | Blocked |
| Approve a different ID | Executed | Executed | Blocked |

Only proposal-specific approval blocks an approval that names a different proposal. The trials measure approval enforcement in software. Real-world safety, operator trust and decision quality are outside the evaluation.

## Outputs

Rerunning a command replaces its own files in `results/`.

| File | Written by | Contents |
| --- | --- | --- |
| [detector_metrics.json](results/detector_metrics.json) | evaluate | Held-out metrics, seed, split sizes and matrix with class order |
| [approval_scenarios.csv](results/approval_scenarios.csv) | evaluate | Twelve trials with request ID, operator decision, decision target and outcome |
| [approval_log.jsonl](results/approval_log.jsonl) | evaluate | Request and resolution events keyed by scenario, configuration and proposal ID; resolutions include the approval mode |
| [demo_log.jsonl](results/demo_log.jsonl) | demo | Replay warnings, proposals, decisions and simulated outcomes |
