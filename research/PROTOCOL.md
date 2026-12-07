# AXIOM Research Protocol

## Research objective

Investigate whether evidence-constrained software repair,
specialist inference orchestration and protected behavioural
verification can improve the reliability of agentic engineering.

## Research questions

- RQ1: Can specialist semantic retrieval and reranking identify
  defect-relevant source code?
- RQ2: Can independently specified behavioural checks reject
  incorrect repairs that pass existing regression tests?
- RQ3: Can structurally recoverable model output be transformed
  into a usable candidate without additional inference?
- RQ4: Can human authorization and fingerprint-protected evidence
  support reproducible repair evaluation?

## Completed exploratory methodology

The hackathon evaluation uses controlled synthetic Python defects,
live SIE retrieval and generation, deterministic structural analysis,
human authorization and restricted Docker verification.

The evaluation compares defective implementations, human-defined
controls and a recovered model-generated repair.

## Experimental controls

- Original defective implementation.
- Narrow hardcoded repair.
- General human-defined repair.
- Recovered model-generated repair.
- Fingerprint-matched verification contracts.

## Recorded outcomes

- Retrieval ranking and similarity scores.
- Specialist reranking scores.
- Inference and verification latency.
- Regression and independent check outcomes.
- Candidate acceptance decisions.
- Source and contract integrity.
- Available inference resource measurements.

## Future confirmatory evaluation

A subsequent research study should use real software defects,
prespecified held-out cases, comparable repair agents and repeated
trials under controlled resource budgets.

Planned analyses include retrieval ablation, independent verification
ablation, recovery ablation, repair success rates, false acceptance,
statistical uncertainty and cost-effectiveness.

These are future experiments, not completed results.

## Integrity commitments

Failed experiments remain part of the research record.
Exploratory examples are not represented as held-out benchmarks.
No statistical superiority or general security guarantee is claimed.
