# Modular Sequence Wrap Audit — Codex skill

Counter traces can appear to move backward when the hardware counter wraps, or appear continuous when the recording omits entire cycles. This original, offline skill checks a **declared bounded modular trace**, not transport reliability.

## Install and run

Clone this repository, or copy the `.agents/skills/modular-sequence-wrap-audit` folder under `.agents/skills/` in a target Codex workspace. Restart Codex if discovery does not refresh; invoke `$modular-sequence-wrap-audit`. See [official skill documentation](https://learn.chatgpt.com/docs/build-skills). No network, package installation, or live agent runtime is needed for the checker.

From the cloned repository, using Python 3.10+ on a POSIX platform supporting `O_NOFOLLOW` and `O_NONBLOCK`:

```sh
python3 .agents/skills/modular-sequence-wrap-audit/scripts/audit.py examples/pass.json
python3 .agents/skills/modular-sequence-wrap-audit/scripts/audit.py examples/fail.json
python3 .agents/skills/modular-sequence-wrap-audit/scripts/audit.py examples/review.json
python3 -m unittest discover -s tests -v
```

## Contract

See the self-contained [trace contract](.agents/skills/modular-sequence-wrap-audit/references/contract.md) for the strict input schema, classification, output semantics and limitations.

The example files exercise the complete consecutive trace (PASS), bounded gaps/repetitions/backward movements (FAIL), and unknowns/partial coverage/ambiguity (REVIEW). Exit codes: 0 pass, 1 fail/review, 2 invalid input. These are synthetic examples and a native helper, not a live agent runtime test.
