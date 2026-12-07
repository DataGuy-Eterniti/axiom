<div align="center">

# AXIOM

### Evidence Before Trust.

**Evidence-Constrained Agentic Software Repair**

*AI writes the code. Evidence earns the trust.*

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Superlinked](https://img.shields.io/badge/Powered%20by-Superlinked%20SIE-166534)
![Tests](https://img.shields.io/badge/Recorded%20Tests-88%20Passed-15803D)
![Docker](https://img.shields.io/badge/Execution-Docker-2496ED?logo=docker&logoColor=white)
![Verification](https://img.shields.io/badge/Repair-Verified%20Replay-166534)
![Research](https://img.shields.io/badge/Research-Reproducible-475569)

**Infer-a-Thon 2026 · Track 2 — Agentic Engineering**

[Overview](#overview) ·
[Architecture](#architecture) ·
[Superlinked SIE](#superlinked-sie-integration) ·
[Installation](#installation) ·
[Results](#experimental-results) ·
[Research](#research-direction) ·
[Citation](#citation)

</div>

---

## Overview

AXIOM is an evidence-constrained agentic software engineering
system designed to investigate software defects, retrieve relevant
code evidence, propose controlled repairs and verify behavioural
correctness before accepting a candidate.

Unlike conventional coding agents that may rely exclusively on
existing regression tests, AXIOM combines specialist model
orchestration, protected verification contracts, human authorization
and isolated execution.

The central principle is that a plausible repair is not necessarily
a correct repair.

### Project at a glance

| Component | Description |
|---|---|
| Project | AXIOM |
| Domain | Agentic software engineering |
| Competition | Infer-a-Thon 2026 |
| Track | Agentic Engineering |
| Inference | Superlinked SIE |
| Verification | Resource-restricted Docker execution |
| Interface | Browser-based Command Center |
| Evaluation | Controlled, reproducible experiments |
| Status | Functional research-oriented prototype |

## Problem Statement

A software engineering agent can produce a patch that passes
existing tests while failing to preserve the intended behaviour
of the software.

For example, an agent may generate a narrowly hardcoded repair
that satisfies a known regression test without solving the
underlying defect.

AXIOM investigates whether independently specified behavioural
checks and protected verification contracts can provide stronger
evidence for accepting software repairs.

## Core Capabilities

- Structural indexing of Python source code using abstract syntax trees.
- Semantic retrieval of issue-relevant code evidence.
- Specialist reranking through Superlinked SIE.
- Model-generated repair proposals.
- Structural validation and controlled modification scope.
- SHA-256 verification contract fingerprints.
- Explicit human approval or rejection.
- Resource-restricted Docker verification.
- Regression and independent behavioural checks.
- Evidence-preserving recovery of recorded model output.
- Reproducible reports, verified patches and scientific figures.

## Architecture

```mermaid
flowchart TD
    A[Engineering issue] --> B[Structural code indexing]
    B --> C[SIE semantic retrieval]
    C --> D[SIE specialist reranking]
    D --> E[Model-generated repair proposal]
    E --> F[Contract and policy validation]
    F --> G{Human authorization}
    G -->|Rejected| H[Stop execution]
    G -->|Approved| I[Isolated Docker execution]
    I --> J[Regression verification]
    I --> K[Independent behavioural verification]
    J --> L{Verification passed?}
    K --> L
    L -->|Yes| M[Export verified repair evidence]
    L -->|No| N[Reject candidate]
```

### Design principles

1. Investigate before modifying.
2. Retrieve evidence before proposing.
3. Validate the proposal before execution.
4. Require human authorization.
5. Verify independently specified behaviour.
6. Preserve evidence and unsuccessful experiments.
7. Accept only candidates satisfying the verification contract.

## Superlinked SIE Integration

Superlinked Inference Engine is a functional component of AXIOM,
not merely an external dependency or branding integration.

AXIOM uses task-specific models for distinct engineering operations.

| Model | SIE operation | AXIOM responsibility |
|---|---|---|
| `BAAI/bge-m3` | `encode` | Semantic code retrieval |
| `Qwen/Qwen3-Reranker-0.6B` | `score` | Specialist evidence reranking |
| `Qwen/Qwen3.5-4B` | `generate` | Repair candidate generation |

The architecture separates model-dependent reasoning and retrieval
from deterministic engineering operations.

Structural analysis, integrity verification, authorization and
behavioural execution are performed programmatically.

### Implementation

- [SIE retrieval adapter](src/axiom/sie/adapter.py)
- [SIE generation adapter](src/axiom/sie/generation.py)
- [Structural indexing](src/axiom/retrieval/structural.py)
- [Hybrid retrieval](src/axiom/retrieval/hybrid.py)
- [Agent orchestration](src/axiom/agent/orchestrator.py)
- [Live inference experiment](experiments/live_sie_smoke.py)

The recorded EXP-002 experiment used SIE SDK version `0.11.6`.

## Experimental Results

### Experiment 002 — Live semantic retrieval

A controlled retrieval experiment evaluated three synthetic code
documents using real Superlinked inference.

The relevant division-by-zero example was ranked first by both
semantic retrieval and specialist reranking.

| Measurement | Recorded result |
|---|---:|
| Embedding dimension | 1024 |
| Candidate documents | 3 |
| Relevant document rank | 1 |
| Relevant document reranking score | 0.956458 |
| Semantic similarity | 0.619388 |

These results demonstrate functional SIE integration on a controlled
example rather than general retrieval accuracy.

<div align="center">

<img src="results/figures/FIG-001_semantic_retrieval.png" width="85%" alt="Recorded semantic retrieval results">

*Figure 1. Semantic retrieval scores from EXP-002.*

<img src="results/figures/FIG-002_specialist_reranking.png" width="85%" alt="Specialist reranking scores">

*Figure 2. Specialist reranking of candidate code evidence.*

</div>

[Original experimental report](results/raw/EXP-002.json)

### Experiment 004 — Behavioural verification controls

Three human-defined candidates were evaluated against the same
protected verification contract.

| Candidate | Regression | Independent behaviour | Accepted |
|---|---|---|---|
| Original defective implementation | Fail | Fail | No |
| Hardcoded repair | Pass | Fail | No |
| General repair | Pass | Pass | Yes |

The narrowly hardcoded repair successfully passed regression testing
but failed independent behavioural verification.

<div align="center">

<img src="results/figures/FIG-005_behavioural_controls.png" width="85%" alt="Behavioural verification controls">

*Figure 3. Comparison of defective, hardcoded and general repair controls.*

</div>

[Original experimental report](results/raw/EXP-004.json)

### Experiments 008–009 — Evidence-preserving generation recovery

A live Qwen3.5-4B inference request produced a repair function
repeated eight times before reaching the generation token limit.

AXIOM subsequently recovered one structurally identical function
through deterministic AST analysis.

The recovery procedure preserved:

- The original model response.
- The source report fingerprint.
- The function name and signature.
- The recovered candidate fingerprint.
- The original unsuccessful generation outcome.

No additional model inference was required for this recovery.

- [Live generation report](results/raw/EXP-008_20261206T225125923256Z.json)
- [Recovery report](results/raw/EXP-009_20261207T042852124404Z.json)
- [Recovered candidate](artifacts/EXP-009/candidate.py)

### Experiment 010 — Verified model-generated repair

The recovered model-generated candidate was subsequently evaluated
using the original fingerprint-matched verification contract after
explicit human authorization.

The original implementation incorrectly calculated an order total
by ignoring item quantities.

```diff
 def order_total(items):
     total = 0
     for price, quantity in items:
-        total += price
+        total += price * quantity
     return total
```

| Evaluation | Original implementation | Recovered model repair |
|---|---|---|
| Regression verification | Failed | Passed |
| Independent behavioural verification | Failed | Passed |
| Candidate accepted | No | Yes |

Additional recorded observations:

| Measurement | Result |
|---|---|
| Human authorization | Granted |
| Protected contract integrity | Preserved |
| Source evidence | Unchanged |
| Additional inference calls | 0 |
| Additional inference cost during replay | $0 |
| Final verification status | Verified |

<div align="center">

<img src="results/figures/FIG-006_verified_model_repair.png" width="85%" alt="Verified repair comparison">

*Figure 4. Behavioural verification before and after recovery of the model-generated repair.*

</div>

- [Verification report](results/raw/EXP-010_20261207T044823830135Z.json)
- [Verified patch](artifacts/EXP-010/verified.patch)
- [Verified implementation](artifacts/EXP-010/verified_candidate.py)

This demonstrates a verified repair recovered from recorded live
model output. It does not establish an uninterrupted successful
live end-to-end repair or a general autonomous repair success rate.

## Automated Validation

The recorded release validation on December 7, 2026 reported:

| Validation | Result |
|---|---:|
| Automated tests passed | 88 |
| Successfully compiled Python files | 47 |
| Controlled verified model repairs | 1 |
| Scientific figure sets | 7 |

<div align="center">

<img src="results/figures/FIG-004_automated_test_execution.png" width="85%" alt="Recorded automated test execution">

*Figure 5. Recorded automated validation results.*

</div>

These measurements describe the recorded development environment
and do not guarantee identical results in every installation.

[Release validation reports](results/validation/)

## Installation

### Requirements

- Python 3.12.
- Git.
- Docker with Linux-container support.
- A locally available `python:3.12-alpine` image for verification.
- Superlinked SIE credentials for authorized live inference only.

### Clone the repository

```powershell
Set-Location $HOME

git clone https://github.com/DataGuy-Eterniti/axiom.git

Set-Location "$HOME\axiom"
```

### Create the Python environment

```powershell
python -m venv .venv

.\.venv\Scripts\Activate.ps1

python -m pip install -r requirements.lock

$env:PYTHONPATH = "$PWD\src"
```

### Run automated tests

```powershell
Remove-Item Env:\AXIOM_ALLOW_LIVE_SIE -ErrorAction SilentlyContinue

python -m unittest discover -s tests -p "test_*.py" -v
```

### Prepare the execution environment

Start Docker Desktop or another compatible Docker engine.

Check whether the required image is already available:

```powershell
docker info

docker image inspect python:3.12-alpine
```

If it is unavailable, download it explicitly:

```powershell
docker pull python:3.12-alpine
```

The AXIOM sandbox does not automatically pull container images.

### Reproduce the verified repair

```powershell
$env:PYTHONPATH = "$PWD\src"

python experiments/verify_recovered_repair.py
```

Review the displayed repair and verification contract before
entering the requested approval.

The replay produces a new verification report without replacing
the original EXP-010 evidence.

### Configure live Superlinked inference

Obtain a SIE API key from Superlinked.

Set the credentials in your local environment without committing
them to Git.

```powershell
$env:SIE_GENERATION_MODEL = "Qwen/Qwen3.5-4B"
```

Live inference requires explicit authorization through the
`AXIOM_ALLOW_LIVE_SIE` environment variable.

Review available inference credits and costs before enabling
live requests.

The offline verification replay does not require new model inference.

## AXIOM Command Center

AXIOM includes a browser-based interface for examining:

- Retrieved code evidence.
- Specialist model results.
- Repair diffs.
- Verification contracts and fingerprints.
- Approval and rejection decisions.
- Regression and independent behavioural results.
- Experimental reports and scientific figures.

### Local interface

```powershell
python demo/server.py
```

Open `http://127.0.0.1:8765`.

The local Command Center supports offline replay and isolated
verification through the local AXIOM engine.

### Public web interface

[AXIOM Web](https://axiom-one-eta.vercel.app/)

The public interface is a static evidence explorer. It presents
recorded experimental evidence without exposing the local execution
engine, API credentials or remote command execution.

## Safety and Authorization

AXIOM incorporates:

- Read-only investigation before authorization.
- Controlled modification scope.
- Protected verification contract fingerprints.
- Explicit human approval.
- Network-disabled container execution.
- Read-only container root filesystem.
- Non-root container execution.
- Bounded CPU, memory and process resources.
- Execution timeouts.
- Preservation of original evidence.
- No automatic remote repository pushes.

These controls reduce selected risks but do not establish complete
adversarial sandbox security.

The current verification implementation executes candidate code
and verification checks within the same interpreter, which limits
resistance to adversarial verifier manipulation.

## Scientific Visualization

The repository retains seven figure sets generated from recorded
experimental evidence.

| Figure | Description |
|---|---|
| FIG-001 | Semantic retrieval |
| FIG-002 | Specialist reranking |
| FIG-003 | Inference latency |
| FIG-004 | Automated test execution |
| FIG-005 | Behavioural verification controls |
| FIG-006 | Verified model repair |
| FIG-007 | Verification latency |

Figures are available in PNG, SVG and PDF formats, alongside
reproducible plotting scripts and underlying numerical results.

- [Scientific figures](results/figures/)
- [Processed results](results/processed/)
- [Figure manifest](results/figures/manifest.json)
- [Plotting scripts](research/plotting/)

## Repository Structure

```text
axiom/
├── artifacts/
├── demo/
├── experiments/
├── research/
│   ├── plotting/
│   ├── DATA_PROVENANCE.md
│   ├── EXPERIMENT_LOG.md
│   ├── LIMITATIONS.md
│   └── PROTOCOL.md
├── results/
│   ├── figures/
│   ├── processed/
│   ├── raw/
│   └── validation/
├── src/
│   └── axiom/
│       ├── agent/
│       ├── contracts/
│       ├── repair/
│       ├── retrieval/
│       ├── safety/
│       ├── sie/
│       ├── tools/
│       └── verification/
├── tests/
├── web/
├── AI_USAGE.md
├── CITATION.cff
├── requirements.lock
└── README.md
```

## Research Direction

AXIOM investigates whether evidence-constrained agentic software
repair can improve the reliability and reproducibility of
model-generated engineering changes.

Potential research questions include:

1. Can independently specified behavioural verification reduce
   acceptance of narrowly hardcoded repairs?

2. Can specialist retrieval and reranking improve the quality
   of evidence supplied to software repair agents?

3. Can deterministic recovery of malformed model output preserve
   useful repair candidates without additional inference?

4. What reliability and computational-cost trade-offs arise from
   separating specialist inference from deterministic verification?

These questions remain subject to further experimental evaluation.

### Research documentation

- [Experimental protocol](research/PROTOCOL.md)
- [Dataset and evidence provenance](research/DATA_PROVENANCE.md)
- [Experiment log](research/EXPERIMENT_LOG.md)
- [Documented limitations](research/LIMITATIONS.md)
- [Raw experimental evidence](results/raw/)

## Limitations

The current implementation is a research-oriented prototype.

- Evaluation is primarily based on controlled synthetic examples.
- One recovered model-generated repair has been behaviourally verified.
- Broader evaluation on real-world repositories remains outstanding.
- No comparative repair success-rate benchmark has been established.
- Adversarial robustness has not been comprehensively evaluated.
- Live generation can produce malformed or truncated responses.
- Total monetary inference cost has not been independently verified.
- The public website does not provide unrestricted remote execution.
- No peer-reviewed publication or production security guarantee is claimed.

Unsuccessful experiments are preserved where available to support
transparent evaluation and reproducibility.

## AI Assistance and Research Integrity

AI-assisted development is documented in
[AI_USAGE.md](AI_USAGE.md).

Human contributors retain responsibility for implementation
decisions, authorization, experimental interpretation and
publication approval.

Experimental claims are limited to recorded evidence.

## Citation

Citation metadata is available through
[CITATION.cff](CITATION.cff).

AXIOM may be referenced as a software research artifact.
The repository does not currently represent a peer-reviewed
scientific publication.

## Acknowledgements

Developed for **Infer-a-Thon 2026**, organized by Geek Room
in collaboration with Superlinked.

Superlinked SIE provides the specialist inference capabilities
used in the retrieval, reranking and repair-generation workflows.

---

<div align="center">

**AXIOM**

### Evidence Before Trust.

*Investigate. Retrieve. Propose. Authorize. Verify.*

[Source Code](https://github.com/DataGuy-Eterniti/axiom) ·
[Superlinked](https://github.com/superlinked/sie)

</div>
