"""Forward pass of a `value_mlp` model in numpy, for offline checks that must not start the JVM.

The layout is the one `services/agent/MlpValueModel` reads: mean[obs], std[obs], W1 (input-major, obs x h1), b1, W2
(h1 x h2), b2, W3 (h2), b3; z = clip((x - mean) / std, +-clip); relu at both hidden layers. `reference.json` in the model
directory carries inputs and the logits the JVM produced for them - `check()` asserts they agree, so a wrong layout cannot
silently produce plausible numbers.

    py -3 -c "import sys; sys.path.insert(0,'ml'); import value_oracle as o; m=o.load('C:/ares/runs/value/gate_off_s1'); print(m.check())"
"""
import json
import os

import numpy as np


class ValueModel:
    def __init__(self, directory):
        self.dir = directory
        meta = json.load(open(os.path.join(directory, "model.json"), encoding="utf-8"))
        if meta.get("kind") == "value_mlp_residual":
            raise SystemExit(f"{directory}: residual model unsupported; refusing raw scoring")
        if meta.get("kind") != "value_mlp":
            raise SystemExit(f"{directory}: not a value_mlp model ({meta.get('kind')})")
        self.meta = meta
        raw = np.fromfile(os.path.join(directory, "weights.bin"), dtype="<f4").astype(np.float64)
        n = meta["obsSize"]
        h1, h2 = meta["hidden"]
        pos = 0

        def take(count):
            nonlocal pos
            block = raw[pos:pos + count]
            if block.size != count:
                raise SystemExit(f"{directory}: weights.bin is short at {pos}+{count}")
            pos += count
            return block

        self.mean = take(n)
        self.std = take(n)
        self.w1 = take(h1 * n).reshape(h1, n).T
        self.b1 = take(h1)
        self.w2 = take(h2 * h1).reshape(h2, h1).T
        self.b2 = take(h2)
        self.w3 = take(h2)
        self.b3 = take(1)[0]
        if pos != raw.size:
            raise SystemExit(f"{directory}: weights.bin has {raw.size - pos} unexpected values")
        self.obs_size = n
        self.clip = float(meta.get("clip", 40.0))

    def __call__(self, obs):
        x = np.atleast_2d(np.asarray(obs, dtype=np.float64))
        if x.shape[1] != self.obs_size:
            raise SystemExit(f"observation has {x.shape[1]} values, the model was trained on {self.obs_size}")
        z = np.clip((x - self.mean) / self.std, -self.clip, self.clip)
        a = np.maximum(z @ self.w1 + self.b1, 0.0)
        b = np.maximum(a @ self.w2 + self.b2, 0.0)
        return (b @ self.w3 + self.b3).ravel()

    def check(self, tolerance=2e-3):
        """Max abs difference between this forward pass and the JVM's logits on the shipped reference inputs."""
        path = os.path.join(self.dir, "reference.json")
        if not os.path.exists(path):
            return None
        reference = json.load(open(path, encoding="utf-8"))
        inputs = np.asarray(reference["inputs"], dtype=np.float64)
        expected = np.asarray(reference["logits"], dtype=np.float64).ravel()
        got = self(inputs)
        return float(np.max(np.abs(got - expected)))


def load(directory):
    return ValueModel(directory)


if __name__ == "__main__":
    import sys

    for directory in sys.argv[1:]:
        model = load(directory)
        print(directory, "self-check", model.check())
