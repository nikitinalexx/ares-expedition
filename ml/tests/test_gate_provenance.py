"""The gate's provenance chain (review 31): a brick is evidence of the games it INHERITS, and a port is judged, not believed.

Measured facts these tests protect:
- the served `value_1` is a 2 000-game fine-tune of a 39 999-game brick; a gate that reads only `games` calls it a 2 000-game
  member and refuses the served player's own trio (L697);
- `remap_model` dropped `train_metrics.json`, so a 1282 port had no corpus at all - the same refusal, one layer deeper;
- a "port" must be earned by bytes: a declared hash and a zero-padded prefix, never a claim.
"""
import json
import os
import struct
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import comparable  # noqa: E402


def write_model(directory, weights, sha=None):
    os.makedirs(directory, exist_ok=True)
    raw = struct.pack("<%df" % len(weights), *weights)
    import hashlib
    meta = {"kind": "value_mlp", "obsSize": len(weights), "hidden": [2, 2],
            "weightsCount": len(weights), "weightsSha256": sha or hashlib.sha256(raw).hexdigest()}
    with open(os.path.join(directory, "model.json"), "w", encoding="utf-8") as handle:
        json.dump(meta, handle)
    with open(os.path.join(directory, "weights.bin"), "wb") as handle:
        handle.write(raw)
    return meta


def write_metrics(directory, **fields):
    blob = {"data": "C:/ares/pack/x", "games": 2000, "val_r2": 0.6, "dropped_columns": 268, "target": "margin"}
    blob.update(fields)
    with open(os.path.join(directory, "train_metrics.json"), "w", encoding="utf-8") as handle:
        json.dump(blob, handle)


class EffectiveVolumeTest(unittest.TestCase):
    def test_a_minimal_fine_tune_inherits_its_parent(self):
        with tempfile.TemporaryDirectory() as tmp:
            parent = os.path.join(tmp, "parent")
            write_model(parent, [0.1, 0.2])
            write_metrics(parent, games=39999)
            child = os.path.join(tmp, "child")
            write_model(child, [0.1, 0.3])
            write_metrics(child, games=2000, init_from={"path": parent, "weights_sha256": "x"},
                          train_columns="milestone_*", frozen_delta_max=0.0)
            self.assertEqual(39999 + 2000, comparable.effective_volume(child))

    def test_a_full_warm_start_does_not(self):
        with tempfile.TemporaryDirectory() as tmp:
            parent = os.path.join(tmp, "parent")
            write_model(parent, [0.1, 0.2])
            write_metrics(parent, games=20000)
            child = os.path.join(tmp, "child")
            write_model(child, [0.1, 0.3])
            write_metrics(child, games=8000, init_from={"path": parent, "weights_sha256": "x"})
            self.assertEqual(8000, comparable.effective_volume(child))

    def test_a_drifted_fine_tune_does_not(self):
        with tempfile.TemporaryDirectory() as tmp:
            parent = os.path.join(tmp, "parent")
            write_model(parent, [0.1, 0.2])
            write_metrics(parent, games=20000)
            child = os.path.join(tmp, "child")
            write_model(child, [0.1, 0.9])
            write_metrics(child, games=2000, init_from={"path": parent}, train_columns="c", frozen_delta_max=0.004)
            self.assertEqual(2000, comparable.effective_volume(child))


class PortMemberTest(unittest.TestCase):
    def test_identical_bytes_are_the_port(self):
        with tempfile.TemporaryDirectory() as tmp:
            port = os.path.join(tmp, "port")
            copy = os.path.join(tmp, "copy")
            meta = write_model(port, [0.5, 0.25])
            os.makedirs(copy)
            write_model(copy, [0.5, 0.25], sha=meta["weightsSha256"])
            self.assertTrue(comparable.is_port_member(copy, port))

    def test_a_declared_zero_padded_remap_is_the_port(self):
        with tempfile.TemporaryDirectory() as tmp:
            port = os.path.join(tmp, "port")
            meta = write_model(port, [0.5, 0.25])
            remap = os.path.join(tmp, "remap")
            write_model(remap, [0.5, 0.25, 0.0, 0.0])
            write_metrics(remap, ported_from={"member": port, "source_weights_sha256": meta["weightsSha256"]})
            self.assertTrue(comparable.is_port_member(remap, port))

    def test_a_remap_with_a_non_zero_appended_column_is_not(self):
        with tempfile.TemporaryDirectory() as tmp:
            port = os.path.join(tmp, "port")
            meta = write_model(port, [0.5, 0.25])
            remap = os.path.join(tmp, "remap")
            write_model(remap, [0.5, 0.25, 0.01, 0.0])
            write_metrics(remap, ported_from={"source_weights_sha256": meta["weightsSha256"]})
            self.assertFalse(comparable.is_port_member(remap, port))

    def test_a_claim_with_the_wrong_source_hash_is_not(self):
        with tempfile.TemporaryDirectory() as tmp:
            port = os.path.join(tmp, "port")
            write_model(port, [0.5, 0.25])
            remap = os.path.join(tmp, "remap")
            # different bytes, so the claim is the only thing that could make it the port - and the hash is wrong
            write_model(remap, [0.5, 0.25, 0.0])
            write_metrics(remap, ported_from={"source_weights_sha256": "0" * 64})
            self.assertFalse(comparable.is_port_member(remap, port))


class FrozenDeltaTest(unittest.TestCase):
    """`train_value` writes a MEASURED `frozen_delta_max` - and the code that writes it must exist.

    Why (13/12): the block that writes the three provenance fields referenced `init_from`, `train_columns`, `frozen` and
    `model`, none of which exist in `main` - every training run since commit 66937197 died there, after the export and
    before `train_metrics.json`, and the zero lineage's first trio was the run that found it. The number itself is what
    tells a minimal fine-tune (0.0, volume inherited) from a drifted one.
    """

    def params(self, w1=None):
        import numpy as np
        return {"mean": np.zeros(3), "std": np.ones(3),
                "w1": np.array([[1.0, 2.0, 3.0], [4.0, 5.0, 6.0]]) if w1 is None else np.array(w1),
                "b1": np.array([0.5, -0.5]), "w2": np.array([[1.0, 2.0]]), "b2": np.array([0.25]),
                "w3": np.array([1.0]), "b3": np.array([0.0])}

    def test_identical_parameters_read_exactly_zero(self):
        import train_value
        source = self.params()
        self.assertEqual(train_value.frozen_delta_max(source, self.params(), [0]), 0.0)

    def test_a_moved_untouched_column_is_positive(self):
        import numpy as np
        import train_value
        trained = self.params()
        trained["w1"] = trained["w1"].copy()
        trained["w1"][:, 2] += 1e-3          # column 2 is NOT in the declared set
        self.assertGreater(train_value.frozen_delta_max(trained, self.params(), [0]), 0.0)

    def test_a_moved_declared_column_is_not_a_drift(self):
        import train_value
        trained = self.params()
        trained["w1"] = trained["w1"].copy()
        trained["w1"][:, 0] += 1.0           # column 0 IS declared
        self.assertEqual(train_value.frozen_delta_max(trained, self.params(), [0]), 0.0)

    def test_second_layer_movement_is_a_drift(self):
        import numpy as np
        import train_value
        trained = self.params()
        trained["w2"] = trained["w2"] + np.float32(1e-4)
        self.assertGreater(train_value.frozen_delta_max(trained, self.params(), [0]), 0.0)


if __name__ == "__main__":
    unittest.main()
