#!/usr/bin/env python3
"""Inspect a declared, finite modular sequence trace without inferring loss."""
import argparse
import json
import os
import stat
import sys
from collections import Counter

MAX_BYTES = 8 * 1024 * 1024
MAX_OBSERVATIONS = 10_000
MAX_MODULUS = 1 << 32


class InvalidInput(ValueError):
    """The supplied input is not an admitted trace."""


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise InvalidInput("duplicate JSON object key")
        result[key] = value
    return result


def reject_number(_):
    raise InvalidInput("only finite JSON integers are accepted")


def read_json(path):
    # Reject non-regular final paths before open, and reopen nonblocking to
    # avoid hanging if a regular file is replaced by a FIFO between checks.
    before = os.lstat(path)
    if not stat.S_ISREG(before.st_mode):
        raise InvalidInput("input must be a regular file, not a symlink")
    if not hasattr(os, "O_NOFOLLOW") or not hasattr(os, "O_NONBLOCK"):
        raise InvalidInput("platform lacks required file admission flags")
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | os.O_NOFOLLOW | os.O_NONBLOCK
    fd = os.open(path, flags)
    with os.fdopen(fd, "rb") as stream:
        after = os.fstat(stream.fileno())
        if (not stat.S_ISREG(after.st_mode)
                or (before.st_dev, before.st_ino) != (after.st_dev, after.st_ino)):
            raise InvalidInput("input changed or is not a regular file")
        if after.st_size > MAX_BYTES:
            raise InvalidInput("input exceeds size limit")
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise InvalidInput("input exceeds size limit")
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=unique_pairs,
                          parse_float=reject_number, parse_constant=reject_number)
    except (ValueError, RecursionError) as exc:
        raise InvalidInput("invalid UTF-8 or JSON trace") from exc


def integer(value, minimum, maximum, field):
    if type(value) is not int or not minimum <= value <= maximum:
        raise InvalidInput(f"{field} must be an integer in [{minimum}, {maximum}]")
    return value


def validate(doc):
    required = {"schema_version", "modulus", "max_step", "coverage", "observations"}
    if not isinstance(doc, dict) or set(doc) != required:
        raise InvalidInput("trace object must contain exactly the documented fields")
    integer(doc["schema_version"], 1, 1, "schema_version")
    modulus = integer(doc["modulus"], 3, MAX_MODULUS, "modulus")
    bound = integer(doc["max_step"], 1, (modulus - 1) // 2, "max_step")
    if doc["coverage"] not in ("complete", "partial"):
        raise InvalidInput("coverage must be complete or partial")
    observations = doc["observations"]
    if not isinstance(observations, list) or len(observations) > MAX_OBSERVATIONS:
        raise InvalidInput("observations must be an array of at most 10000 entries")
    for index, value in enumerate(observations):
        if value is not None:
            integer(value, 0, modulus - 1, f"observations[{index}]")
    return modulus, bound, observations


def audit(doc):
    modulus, bound, observations = validate(doc)
    transitions = []
    counts = Counter()
    for index, (first, second) in enumerate(zip(observations, observations[1:])):
        row = {"from_index": index, "to_index": index + 1,
               "from_value": first, "to_value": second}
        if first is None or second is None:
            row.update(kind="unknown", signed_step=None, unobserved_values=None)
        else:
            forward = (second - first) % modulus
            if forward == 0:
                row.update(kind="duplicate", signed_step=0, unobserved_values=0)
            elif forward <= bound:
                row.update(kind="consecutive" if forward == 1 else "gap",
                           signed_step=forward, unobserved_values=forward - 1,
                           wraps=second < first)
            elif modulus - forward <= bound:
                row.update(kind="backward", signed_step=forward - modulus,
                           unobserved_values=None, wraps=second > first)
            else:
                row.update(kind="ambiguous", signed_step=None,
                           unobserved_values=None)
        transitions.append(row)
        counts[row["kind"]] += 1

    reasons = []
    if doc["coverage"] == "partial":
        reasons.append("partial_coverage")
    if len(observations) < 2:
        reasons.append("insufficient_observations")
    if any(v is None for v in observations):
        reasons.append("unknown_observation")
    if counts["ambiguous"]:
        reasons.append("outside_declared_step_bound")
    if any(counts[k] for k in ("duplicate", "gap", "backward")):
        status = "FAIL"
    elif reasons:
        status = "REVIEW"
    else:
        status = "PASS"
    return {
        "schema_version": 1,
        "status": status,
        "modulus": modulus,
        "max_step": bound,
        "coverage": doc["coverage"],
        "observation_count": len(observations),
        "counts": {k: counts[k] for k in (
            "consecutive", "gap", "duplicate", "backward", "ambiguous", "unknown")},
        "unobserved_values_in_forward_gaps": sum(
            row["unobserved_values"] for row in transitions if row["kind"] == "gap"),
        "review_reasons": reasons,
        "transitions": transitions,
        "interpretation": "Bounded modular differences only; not proof of packet loss, "
                          "capture completeness, or unique physical event ordering.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", help="explicitly admitted local UTF-8 JSON file")
    args = parser.parse_args()
    try:
        report = audit(read_json(args.trace))
    except (InvalidInput, OSError, UnicodeError, RecursionError):
        print("INVALID: input does not satisfy the documented trace contract", file=sys.stderr)
        return 2
    print(json.dumps(report, sort_keys=True, ensure_ascii=True, indent=2))
    return {"PASS": 0, "FAIL": 1, "REVIEW": 1}[report["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
