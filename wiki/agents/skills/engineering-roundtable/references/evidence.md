# Evidence and counterexamples

- Separate user direction and accepted project contracts from observations, inferences, proposals and open questions. Follow the project's source and licensing boundaries.
- When inspecting a reference implementation, record the revision, file, symbol or lines, relevant configuration and whether evidence came from inspection, a test, an isolated reproduction or measurement. Deep dives are navigation aids. If the source is unavailable, cite the secondary account and qualify the conclusion.
- Distinguish a possible failure inferred from code from a reproduced defect. A small independent model demonstrates the example under its assumptions. Its counts do not measure the reference system's failure rate.
- For each consequential disagreement, construct the smallest case in which the alternatives differ. Give initial state and units, ordered inputs, the information available at each decision, expected outputs and final state. Include an invariant that would catch a wrong result. For performance claims give the workload, environment, metric and verification status.
- Check a proposed fix against the original failure and an ordinary successful case. Recalculate quantities and balances independently where material. List untested assumptions without inflating them into automatic blockers.
- Keep the simpler solution when both satisfy the same acceptance criteria. Record what finding would justify the more complex option.
