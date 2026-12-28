# Validation evidence

Executed with Python 3.12.16 on Linux.

- Native `python3 -m unittest discover -s tests -v`: 16 test methods passed.
- Independent bounded signed-candidate enumeration: 48 seeded CLI traces, 719 adjacent transitions, matching categories, signed steps, gap counts and status.
- Three synthetic examples reproduce their expected JSON byte-for-byte.
- Explicit nulls, incomplete capture, half-turn ambiguity, forward and backward boundary crossing, 32-bit wrap, malformed and nonfinite input, invalid ranges, oversized input, symlink/FIFO rejection and deterministic read-only behavior were checked.
- Installed Codex skill-creator `quick_validate.py`: valid.

No live Codex invocation, transport measurement, device test or timing signoff was performed.
