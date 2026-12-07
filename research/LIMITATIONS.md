# AXIOM Limitations

## Evaluation scope

The current experiments are controlled synthetic Python examples.

No broad external benchmark or statistically powered comparative
evaluation has been completed.

The reported verified model-generated repair is a single
controlled recovery and replay demonstration.

## Live generation reliability

Several live generation attempts produced invalid structures,
malformed proposals or repeated output.

An uninterrupted live end-to-end accepted repair has not been
established.

The successful EXP-010 verification used a candidate recovered
offline from recorded live SIE output.

## Verification scope

Passing independently specified checks provides additional
behavioural evidence but does not prove universal correctness.

The verifier currently executes candidate code and checks within
the same interpreter inside a restricted container.

Adversarial candidates may attempt to manipulate interpreter
state or verification behaviour.

Stronger process separation and adversarial evaluations are
required before production security claims can be made.

## Resource measurements

Recorded execution times are exploratory single-run observations.

They are not statistical latency benchmarks.

Offline recovery and verification required zero additional
inference calls; total historical inference cost has not been
fully verified in monetary units.

## Deployment

The current Command Center is a localhost-only research and
engineering interface.

Production multi-user authentication, authorization and remote
execution infrastructure are outside the demonstrated scope.

## Publication status

AXIOM is a functional hackathon prototype and an exploratory
research artifact.

No peer review, formal publication or general performance
superiority is claimed.

Expanded evaluation is required before manuscript submission.
