# AXIOM Experimental Record

## Development period

December 2026, Infer-a-Thon.

## Recorded experiments

| Experiment | Purpose | Outcome |
|---|---|---|
| EXP-002 | Live SIE retrieval | Relevant synthetic document ranked first |
| EXP-004 | Behavioural verification controls | Hardcoded repair rejected |
| EXP-005 | Early repair exploration | Original report retained |
| EXP-006 | Integrated generation and repair | Proposal failures retained |
| EXP-007 | Evidence-oriented repair | Original report retained |
| EXP-008 | Direct model generation | Repeated function output reached token limit |
| EXP-009 | Offline model output recovery | Eight structurally identical functions identified |
| EXP-010 | Approved behavioural verification | Recovered model repair passed both checks |

Other early experiments and infrastructure failures remain available
in results/raw.

## EXP-004 observations

The original defect failed both verification suites.

The hardcoded candidate passed regression testing but failed the
independent behavioural check.

The general human-defined repair passed both checks.

## EXP-010 observations

The original defective implementation failed regression and
independent checks.

The recovered model-generated repair passed both checks following
explicit human authorization.

The report recorded source evidence integrity and no additional
inference calls or inference expenditure.

## Validation

Recorded release validation on December 7, 2026 reported:

- 88 passing automated tests.
- 47 successfully compiled Python files.
- Available Docker execution infrastructure.
- Verified model-generated repair evidence.

## Scientific visualizations

Seven figures cover retrieval, reranking, inference latency,
automated tests, behavioural controls, model repair verification
and verification latency.

Each is exported as PNG, SVG and PDF.

## Interpretation

The findings demonstrate feasibility in controlled examples.

They do not establish benchmark-wide repair accuracy, statistical
superiority or production-grade adversarial security.
