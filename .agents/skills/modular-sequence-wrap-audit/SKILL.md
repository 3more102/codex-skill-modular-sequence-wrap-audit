---
name: modular-sequence-wrap-audit
description: Audit a finite integer counter trace for wrap-safe consecutive steps, gaps, repeated values, backward steps, and ambiguous leaps under a declared step bound. Use for explicitly captured sequence traces, not packet-loss measurement or event-pairing.
---

# Modular sequence wrap audit

Use the bundled `scripts/audit.py` on an explicitly admitted local JSON trace. Confirm the trace order, modulus, step bound, and completeness claim with the task context; never infer the bound from the very trace under review.

1. Prepare the documented input with integer counters and explicit nulls for unknown samples. Preserve order. Do not sort, drop duplicates, or invent missing observations.
2. Run `python3 <skill-directory>/scripts/audit.py <trace.json>`. Exit 0 is PASS; 1 is FAIL or REVIEW (read JSON); 2 is invalid input and has no report.
3. Cite zero-based indices and signed modular steps from the deterministic output. Distinguish observed repetitions, bounded backward candidates, and forward jumps over unobserved values. Ambiguity or partial coverage requires review, not guessed continuity.
4. State the assumption: for adjacent known samples, the chosen signed movement is unique only within the explicitly declared symmetric magnitude bound, strictly less than half the modulus. Unknown samples break adjacency. A PASS is not proof of loss-free transmission, actual event ordering, or capture completeness.

The checker assumes an expected forward increment of one. Unobserved sequence values are not counts of lost messages or transactions. Do not use this skill to match requests/responses, decode bit endianness, or repair input. Read [references/contract.md](references/contract.md) for the exact input and status contract.
