"""Real subprocess tests with independent bounded-candidate enumeration."""
import json
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / ".agents/skills/modular-sequence-wrap-audit/scripts/audit.py"


def trace(values=(), modulus=16, bound=5, coverage="complete"):
    return {"schema_version": 1, "modulus": modulus, "max_step": bound,
            "coverage": coverage, "observations": list(values)}


class TestCLI(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "input.json"

    def invoke(self, path):
        return subprocess.run([sys.executable, str(CLI), str(path)],
                              capture_output=True, text=True, timeout=8)

    def raw(self, data):
        self.path.write_bytes(data)
        return self.invoke(self.path)

    def inspect(self, doc, status):
        result = self.raw(json.dumps(doc).encode())
        self.assertEqual(result.stderr, "")
        self.assertEqual(result.returncode, 0 if status == "PASS" else 1)
        report = json.loads(result.stdout)
        self.assertEqual(report["status"], status)
        return report

    def invalid(self, data):
        result = self.raw(data)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertTrue(result.stderr.startswith("INVALID:"))

    def test_example_files(self):
        for name, status in (("pass", "PASS"), ("fail", "FAIL"), ("review", "REVIEW")):
            result = self.invoke(ROOT / f"examples/{name}.json")
            self.assertEqual(json.loads(result.stdout)["status"], status)
            self.assertEqual(result.returncode, int(status != "PASS"))
            self.assertEqual(result.stdout, (ROOT / f"examples/{name}.expected.json").read_text())

    def test_forward_and_backward_wrap(self):
        report = self.inspect(trace([14, 15, 0, 1, 15]), "FAIL")
        rows = report["transitions"]
        self.assertEqual([x["signed_step"] for x in rows], [1, 1, 1, -2])
        self.assertEqual([x["wraps"] for x in rows], [False, True, False, True])
        self.assertEqual(report["counts"]["backward"], 1)

    def test_forward_gap_no_loss_claim(self):
        report = self.inspect(trace([14, 2]), "FAIL")
        self.assertEqual(report["transitions"][0]["signed_step"], 4)
        self.assertEqual(report["transitions"][0]["unobserved_values"], 3)
        self.assertEqual(report["unobserved_values_in_forward_gaps"], 3)
        self.assertIn("not proof of packet loss", report["interpretation"])

    def test_duplicate(self):
        row = self.inspect(trace([5, 5]), "FAIL")["transitions"][0]
        self.assertEqual((row["kind"], row["signed_step"]), ("duplicate", 0))

    def test_ambiguous_half_turn_and_outside_bound(self):
        for values in ([0, 8], [0, 6], [0, 10]):
            row = self.inspect(trace(values), "REVIEW")["transitions"][0]
            self.assertEqual(row["kind"], "ambiguous")
            self.assertIsNone(row["signed_step"])
            self.assertIsNone(row["unobserved_values"])

    def test_unknown_never_bridges(self):
        report = self.inspect(trace([1, None, 3]), "REVIEW")
        self.assertEqual([r["kind"] for r in report["transitions"]], ["unknown", "unknown"])
        self.assertEqual(report["unobserved_values_in_forward_gaps"], 0)
        self.assertIn("unknown_observation", report["review_reasons"])

    def test_partial_and_empty_and_single(self):
        for doc, reason in (
            (trace([1, 2], coverage="partial"), "partial_coverage"),
            (trace(), "insufficient_observations"),
            (trace([0]), "insufficient_observations"),
        ):
            self.assertIn(reason, self.inspect(doc, "REVIEW")["review_reasons"])

    def test_fail_preserves_review_reasons(self):
        report = self.inspect(trace([1, 1, None, 3], coverage="partial"), "FAIL")
        self.assertEqual(report["review_reasons"], ["partial_coverage", "unknown_observation"])

    def test_odd_modulus_and_maximum_bound(self):
        self.assertEqual(self.inspect(trace([8, 0, 1], 9, 4), "PASS")["counts"]["consecutive"], 2)
        self.assertEqual(self.inspect(trace([0, 4], 9, 4), "FAIL")["transitions"][0]["signed_step"], 4)
        self.assertEqual(self.inspect(trace([0, 5], 9, 4), "FAIL")["transitions"][0]["signed_step"], -4)

    def test_large_modulus_exact(self):
        modulus = 1 << 32
        report = self.inspect(trace([modulus - 2, modulus - 1, 0, 1], modulus,
                                    (modulus-1)//2), "PASS")
        self.assertEqual(report["counts"]["consecutive"], 3)

    def test_wrong_types_and_ranges(self):
        variants = ({"schema_version": True}, {"modulus": 2}, {"modulus": 1 << 33},
                    {"max_step": 8}, {"max_step": 0}, {"max_step": False},
                    {"coverage": []}, {"coverage": "unknown"}, {"observations": [True]},
                    {"observations": [-1]}, {"observations": [16]}, {"observations": "0"},
                    {"observations": [0] * 10_001}, {"extra": "field"})
        for variant in variants:
            with self.subTest(variant=next(iter(variant))):
                self.invalid(json.dumps(trace([1, 2]) | variant).encode())
        doc = trace([1, 2])
        del doc["coverage"]
        self.invalid(json.dumps(doc).encode())

    def test_duplicate_json_keys_and_nonfinite(self):
        self.invalid(b'{"schema_version":1,"schema_version":1,"modulus":16,"max_step":5,"coverage":"complete","observations":[1,2]}')
        for value in (b"NaN", b"Infinity", b"-Infinity", b"1e999", b"1.0"):
            self.invalid(b'{"schema_version":1,"modulus":16,"max_step":5,"coverage":"complete","observations":[' + value + b']}')

    def test_bad_utf8_json_and_oversize(self):
        for data in (b"\xff", b"{bad", b"[]", b"[" * 2000 + b"]" * 2000,
                     b" " * (8*1024*1024 + 1)):
            self.invalid(data)

    def test_directory_missing_symlink_fifo(self):
        self.path.write_text(json.dumps(trace([1, 2])))
        for path in (self.path.parent, self.path.parent / "missing"):
            self.assertEqual(self.invoke(path).returncode, 2)
        if hasattr(os, "symlink"):
            link = self.path.parent / "link"
            try:
                link.symlink_to(self.path)
            except OSError:
                pass  # platform-specific access restriction
            else:
                self.assertEqual(self.invoke(link).returncode, 2)
        if hasattr(os, "mkfifo"):
            fifo = self.path.parent / "fifo"
            os.mkfifo(fifo)
            self.assertEqual(self.invoke(fifo).returncode, 2)

    def test_seeded_independent_signed_candidate_oracle(self):
        rng = random.Random(974)
        checked = 0
        for _ in range(48):
            m = rng.randint(3, 43)
            b = rng.randint(1, (m-1)//2)
            values = [rng.randrange(m) if rng.random() > 0.15 else None
                      for _ in range(rng.randint(2, 34))]
            expected = []
            for a, z in zip(values, values[1:]):
                if a is None or z is None:
                    expected.append(("unknown", None, None))
                    continue
                # Enumerate all signed steps rather than using modular difference.
                possibilities = [s for s in range(-b, b+1) if (a+s) % m == z]
                self.assertLessEqual(len(possibilities), 1)
                if not possibilities:
                    expected.append(("ambiguous", None, None))
                else:
                    step = possibilities[0]
                    kind = "backward" if step < 0 else "duplicate" if step == 0 else "consecutive" if step == 1 else "gap"
                    expected.append((kind, step, step-1 if step > 0 else 0 if step == 0 else None))
            kinds = [x[0] for x in expected]
            status = "FAIL" if any(k in kinds for k in ("gap", "backward", "duplicate")) else (
                "REVIEW" if any(k in kinds for k in ("unknown", "ambiguous")) else "PASS")
            result = self.inspect(trace(values, m, b), status)
            actual = [(row["kind"], row["signed_step"], row["unobserved_values"]) for row in result["transitions"]]
            self.assertEqual(actual, expected)
            self.assertEqual(result["counts"], {k: kinds.count(k) for k in result["counts"]})
            self.assertEqual(result["unobserved_values_in_forward_gaps"], sum(x[2] for x in expected if x[0] == "gap"))
            checked += len(expected)
        self.assertGreater(checked, 600)

    def test_deterministic_read_only_cli(self):
        self.path.write_text(json.dumps(trace([14, 1, 1, None, 7])))
        old = self.path.read_bytes()
        first, second = self.invoke(self.path), self.invoke(self.path)
        self.assertEqual(first.stdout, second.stdout)
        self.assertEqual(first.stderr, second.stderr)
        self.assertEqual(old, self.path.read_bytes())


if __name__ == "__main__":
    unittest.main()
