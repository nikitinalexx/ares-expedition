"""The brick gate must actually stop a cell (METHOD 4: a lesson that is not an executable check will be repeated).

On 02/12 the `it1` league cell was launched without calling `ml/comparable.py` - the gate existed, the DESIGN said every
cell must pass it, and nothing executed it. These tests pin the refusal, so "we gated it" cannot be prose again.
"""
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import brick_gate  # noqa: E402
import league_run  # noqa: E402


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)


def bundle(root, policy, phase="/p/phase", mulligan="/p/mulligan"):
    write(os.path.join(root, "RUN.json"), json.dumps({"built_from": {
        "policy": policy, "value": ["/v/a", "/v/b", "/v/c"], "phase": phase, "mulligan": mulligan}}))
    os.makedirs(os.path.join(root, "models"), exist_ok=True)
    return os.path.join(root, "models")


class BrickGateTest(unittest.TestCase):
    def test_parts_reads_the_bundle_recipe(self):
        root = tempfile.mkdtemp()
        models = bundle(root, "/p/policy")
        found = brick_gate.parts(models)
        self.assertEqual(found["value"], "/v/a,/v/b,/v/c")
        self.assertEqual(found["phase"], "/p/phase")

    def test_a_bundle_without_built_from_is_read_from_its_directories(self):
        # The 27/11 champion predates `make_bundle`'s built_from block; the gate must read the bricks it will LOAD
        # (value_1..3 on disk), not fall back to value_1 and then complain about the member count.
        root = tempfile.mkdtemp()
        models = os.path.join(root, "models")
        for name in ("value_1", "value_2", "value_3", "phase", "mulligan", "policy"):
            os.makedirs(os.path.join(models, name), exist_ok=True)
        write(os.path.join(root, "RUN.json"), json.dumps({"commit": "x"}))
        found = brick_gate.parts(models)
        self.assertEqual(len(found["value"].split(",")), 3)

    def test_a_bundle_without_a_recipe_is_refused(self):
        root = tempfile.mkdtemp()
        with self.assertRaises(SystemExit):
            brick_gate.parts(os.path.join(root, "models"))

    def test_a_gate_without_a_common_pack_is_refused(self):
        # The recipe now requires members from different corpora, so the own-rows fallback in comparable.py would
        # reject good candidates; the gate must refuse rather than measure the wrong thing.
        rows, failures, depth = brick_gate.gate_pieces("/p/policy", "/v/a,/v/b,/v/c", "", "", common_pack="")
        self.assertEqual(rows, [])
        self.assertTrue(any("common-pack" in item for item in failures))

    def test_a_missing_pack_is_refused(self):
        rows, failures, depth = brick_gate.gate_pieces("/p/policy", "/v/a,/v/b,/v/c", "", "",
                                                       common_pack="C:/ares/pack/does_not_exist")
        self.assertTrue(any("does not exist" in item for item in failures))

    def test_laps_counts_the_chain(self):
        root = tempfile.mkdtemp()
        first = os.path.join(root, "one")
        second = os.path.join(root, "two")
        write(os.path.join(first, "MODEL_INFO.json"), json.dumps({"prev": second}))
        write(os.path.join(second, "MODEL_INFO.json"), json.dumps({"prev": ""}))
        self.assertEqual(brick_gate.laps(first), 2)
        self.assertEqual(brick_gate.laps(os.path.join(root, "missing")), 1)

    def test_a_cycle_does_not_hang(self):
        root = tempfile.mkdtemp()
        write(os.path.join(root, "MODEL_INFO.json"), json.dumps({"prev": root}))
        self.assertLess(brick_gate.laps(root), brick_gate.MAX_PREV_HOPS)

    def test_fingerprint_matches_same_weights_by_different_paths(self):
        one, two = tempfile.mkdtemp(), tempfile.mkdtemp()
        for root in (one, two):
            write(os.path.join(root, "model.json"), "{}")
            with open(os.path.join(root, "weights.bin"), "wb") as handle:
                handle.write(b"weights")
        self.assertEqual(brick_gate.fingerprint(one), brick_gate.fingerprint(two))
        with open(os.path.join(two, "weights.bin"), "wb") as handle:
            handle.write(b"other")
        self.assertNotEqual(brick_gate.fingerprint(one), brick_gate.fingerprint(two))

    def test_a_failing_brick_refuses_the_cell(self):
        original = brick_gate.gate_pieces
        brick_gate.gate_pieces = lambda *a, **k: ([], ["value[2]: mask"], 5)
        try:
            with self.assertRaises(SystemExit) as caught:
                league_run.gate_member("value", "champion")
        finally:
            brick_gate.gate_pieces = original
        self.assertIn("NOT comparable", str(caught.exception))

    def test_one_corpus_is_accepted_only_when_the_nets_differ(self):
        """B1 (Review 33, finding 7): a new lineage's cycle 1 has ONE corpus. The exemption accepts it ONLY with three
        different export hashes - three seeds, not one net copied three times."""
        import comparable
        root = tempfile.mkdtemp()
        values = []
        for index, weights in ((1, "hash_a"), (2, "hash_b"), (3, "hash_c")):
            directory = os.path.join(root, f"value_{index}")
            os.makedirs(directory, exist_ok=True)
            with open(os.path.join(directory, "train_metrics.json"), "w", encoding="utf-8") as handle:
                json.dump({"data": "C:/ares/pack/seed_zero", "weightsSha256": weights}, handle)
            values.append(directory)
        joined = ",".join(values)
        _rows, failures = comparable.check("/p/policy", joined, "", "", 1, require_distinct_corpora=True)
        self.assertTrue(any("shares its corpus" in item for item in failures),
                        "without the exemption three seeds of one pack are refused: %s" % failures)
        rows, failures = comparable.check("/p/policy", joined, "", "", 1, require_distinct_corpora=True,
                                          distinct_members_one_corpus=True)
        self.assertFalse(any("shares its corpus" in item for item in failures), failures)
        self.assertTrue(any("nets, one corpus" in str(row) for row in rows), rows)

    def test_a_passing_brick_allows_the_cell(self):
        original = brick_gate.gate_pieces
        brick_gate.gate_pieces = lambda *a, **k: ([("value[1]", "R2", "bar", True)], [], 5)
        try:
            line = league_run.gate_member("value", "champion")
        finally:
            brick_gate.gate_pieces = original
        self.assertIn("comparable", line)

    def test_two_bundles_with_different_phase_critics_get_their_own(self):
        """The engine reads `.phase2`/`.mulligan2` per seat, so a different critic is a TESTABLE pair, not a refusal.

        Before 04/12 this pair was refused ("the JVM has one phase critic"), which made the brick that later paid +3.1
        unmeasurable. The refusal that remains is for a brick we cannot fingerprint at all.
        """
        left, right = tempfile.mkdtemp(), tempfile.mkdtemp()
        for root, weights in ((left, b"a"), (right, b"b")):
            for brick in ("phase", "mulligan"):
                write(os.path.join(root, brick, "model.json"), "{}")
                with open(os.path.join(root, brick, "weights.bin"), "wb") as handle:
                    handle.write(weights)
        models_left = bundle(left, "/p/policy", phase=os.path.join(left, "phase"), mulligan=os.path.join(left, "mulligan"))
        models_right = bundle(right, "/p/policy", phase=os.path.join(right, "phase"),
                              mulligan=os.path.join(right, "mulligan"))
        league_run.BUNDLE_MEMBERS["_g_left"] = models_left
        league_run.BUNDLE_MEMBERS["_g_right"] = models_right
        try:
            phase_a, phase_b, mulligan_a, mulligan_b = league_run.shared_critics("bundle", "_g_left", "_g_right")
            self.assertIn(left.replace("\\", "/"), phase_a.replace("\\", "/"))
            self.assertIn(right.replace("\\", "/"), phase_b.replace("\\", "/"))
            self.assertNotEqual(phase_a, phase_b)
            self.assertNotEqual(mulligan_a, mulligan_b)
            # the same weights named by different paths are the SAME brick
            league_run.BUNDLE_MEMBERS["_g_copy"] = models_left
            self.assertEqual(len(league_run.shared_critics("bundle", "_g_left", "_g_copy")), 4)
        finally:
            for name in ("_g_left", "_g_right", "_g_copy"):
                league_run.BUNDLE_MEMBERS.pop(name, None)


if __name__ == "__main__":
    unittest.main()
