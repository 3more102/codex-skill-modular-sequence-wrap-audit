# Trace contract

## Input contract

Exactly five JSON fields, UTF-8, at most 8 MiB:

- `schema_version`: integer 1.
- `modulus`: integer 3 through 2^32 inclusive.
- `max_step`: integer 1 through floor((modulus−1)/2). This is a user-declared symmetric bound on the magnitude of an adjacent signed movement, not an estimate. It excludes the exact half-turn tie and assumes no hidden full revolutions.
- `coverage`: `"complete"` if the supplied capture is declared complete for the intended interval, else `"partial"`. This is an assertion by the source, not independently verified.
- `observations`: ordered array (at most 10,000 values), each an integer from 0 through modulus−1 or null for an explicitly unknown sample. No timestamps, sorting, merging or inferred boundaries.

Example `{"schema_version":1,"modulus":16,"max_step":5,"coverage":"complete","observations":[14,15,0,1]}`.

For known adjacent values a,b, let d=(b−a) mod modulus. The checker classifies d=0 as duplicate, 0<d<=max_step as a unique positive signed candidate (consecutive if 1, otherwise gap), 0<modulus−d<=max_step as a unique negative candidate (backward), and all others as ambiguous. "Wraps" records numeric boundary crossing for bounded signed candidates. Unknown samples break adjacency; no bridging over null. The signed step is conditional on the declared bound; repeated values cannot exclude full revolutions outside that assumption.

## Output and statuses

- PASS (exit 0): complete declared coverage, at least two samples, every adjacent step consecutive, no unknowns.
- FAIL (exit 1): duplicate, gap, or backward candidate; review reasons remain visible if uncertainty also exists.
- REVIEW (exit 1): no bounded discontinuity but incomplete coverage, insufficient observations, explicit unknown or ambiguous leap.
- Invalid contract (exit 2): error on stderr, no JSON report. Reject duplicates in JSON objects, non-integer numbers, non-finite numbers, wrong fields/types/ranges, nonregular final paths and oversized inputs.

Indices are zero-based. Each forward gap contains the number of unobserved sequence values implied by that bounded difference, not messages lost. Ambiguous or unknown steps do **not** contribute to that sum. This is not packet loss measurement, event-pairing, a CDC or hardware proof, bit-vector endianness checker, or verification of the asserted capture completeness. Read-only local input; final symlinks and nonregular files are refused. Requires POSIX file admission flags `O_NOFOLLOW` and `O_NONBLOCK`; fails closed on platforms lacking either. Intermediate path components may resolve through symlinks; this is not a hardened file-access sandbox or a guarantee against mutation of an already opened file.

The bundled cases are synthetic. Native CLI unit tests validate the helper, not live Codex runtime.
