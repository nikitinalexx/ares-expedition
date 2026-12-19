"""A `--prev` that warm-starts nothing must fail, not train from scratch with the parent's name in the metrics.

Why: the critic of 01/12 (docs/archive/CRITIC_3011.md, section 5 item 1) found that `train_policy_ce.py` - the trainer that
made the champion and every policy cell of the day - returns False from `warm_start` in silence while `metrics["prev"]`
still records the parent. That is L410's defect in the trainer the day's results came from, unguarded until now.

The fixture is synthetic and built here: an earlier version depended on a local pack under C:/ares, and the pack was
deleted by a disk cleanup, so the test failed on a machine-local file - the rot this suite exists to prevent.
"""
import json
import os
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ML = HERE.parent
sys.path.insert(0, str(ML))
sys.path.insert(0, str(HERE))

import ares_data  # noqa: E402
import pack_dataset  # noqa: E402
from gate_fixture import write_gate  # noqa: E402

OBS = 64
FEATURES = 3


def write_chunk(path, decision, ids_by_row, chosen_by_row):
    schema = {"type": decision, "obsSize": OBS, "maxCandidates": max(len(row) for row in ids_by_row),
              "candidateFeatures": FEATURES, "obsDtype": "f2", "candDtype": "f2", "hash": "synthetic",
              "observationLayout": "synthetic"}
    dtype = ares_data.record_dtype(schema, 4)
    rows = __import__("numpy").zeros(len(ids_by_row), dtype=dtype)
    for i, (ids, chosen) in enumerate(zip(ids_by_row, chosen_by_row)):
        rows["obs"][i, :] = 0.1 * (i + 1)
        rows["count"][i] = len(ids)
        rows["ids"][i, :len(ids)] = ids
        rows["chosen"][i] = chosen
        rows["game"][i] = i // 4
        rows["outcome"][i] = 1.0 if i % 2 else 0.0
        rows["margin"][i] = 4.0
        if "round" in rows.dtype.names:
            rows["round"][i] = 2
        if "keep" in rows.dtype.names:
            rows["keep"][i] = 1
    header = json.dumps(schema).encode()
    with open(path, "wb") as handle:
        handle.write(b"ARES" + struct.pack("<HI", 4, len(header)) + header + rows.tobytes())


class WarmStartGuardTest(unittest.TestCase):

    def test_an_unreadable_parent_exits_instead_of_training_from_scratch(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp) / "raw"
            raw.mkdir()
            rows = [[1, 2, 3], [2, 3, 4], [5, 6, 7]]
            chosen = [0, 1, 2]
            # >= 100 rows: the trainer skips a type with fewer (a real corpus has thousands, but the guard must be
            # reachable in a fixture that costs a second)
            write_chunk(raw / "BUILD_CARD.000001.ares", "BUILD_CARD", rows * 40, chosen * 40)
            pack = Path(tmp) / "pack"
            pack_dataset.pack(str(raw), str(pack), candidates=True, verbose=False)
            gate = write_gate(tmp, "train_policy_ce.py")
            result = subprocess.run([sys.executable, str(ML / "train_policy_ce.py"), "--packed", str(pack),
                                     "--out", str(Path(tmp) / "out"), "--prev", "C:/no-such-bundle", "--epochs", "1"],
                                    capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1800,
                                    env=dict(os.environ, ARES_PLAN_GATE=gate))
        combined = (result.stdout or "") + (result.stderr or "")
        self.assertNotEqual(0, result.returncode, "a silent from-scratch run is the defect")
        self.assertIn("warm-started NOTHING", combined)
        self.assertIn("--prev", combined, "the message must name the flag the user has to fix")


if __name__ == "__main__":
    unittest.main()
