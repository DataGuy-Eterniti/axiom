# Data and Model Provenance

## Dataset

The completed hackathon experiments use controlled synthetic Python
source code and defect descriptions created for AXIOM development.

No external repair benchmark has been evaluated in the reported
experiments.

Human-defined control candidates in EXP-004 are distinguished from
model-generated candidates recovered in EXP-009 and verified in EXP-010.

## Models

| Model | Operation |
|---|---|
| BAAI/bge-m3 | Semantic embedding |
| Qwen/Qwen3-Reranker-0.6B | Evidence reranking |
| Qwen/Qwen3.5-4B | Repair generation |

Inference was performed through Superlinked SIE.

The SDK version recorded in EXP-002 is 0.11.6.

## Evidence chain

- EXP-002: Live semantic retrieval and specialist reranking.
- EXP-004: Human-defined behavioural verification controls.
- EXP-008: Recorded live repair generation.
- EXP-009: Offline structural recovery of model output.
- EXP-010: Approved verification of the recovered candidate.

EXP-009 preserves the source experiment fingerprint.

EXP-010 records the source evidence, recovery artifact, verification
contract fingerprint, approval identifier and candidate fingerprint.

## Artifact locations

- results/raw/
- results/processed/
- results/figures/
- results/validation/
- artifacts/

The figure manifest records source report locations and SHA-256 hashes.

Original experiment reports must not be rewritten to improve
reported outcomes.

## Licensing

Model and third-party software licenses must be reviewed before
any subsequent public research archive or manuscript dissemination.
