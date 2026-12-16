"""Does the deployed critic USE the Austellar cue, or merely receive it?

L629 measured the commitment's payoff as +8.25 +- 14.91 on natural games; `austellar_density` shows the cue is present in
~1.8 % of pack rows. Before spending a night on a corpus, the cheap question: does V move when the cue moves? This loads the
exported model (including the mask: the hand block was zeroed at export, not merely in training) and perturbs ONLY the
milestone columns on rows that carry the token:

    no token      - the token removed (the commitment is gone)
    progress 0.8  - the cued milestone moved to 4/5 progress
    progress 0.0  - the cued milestone moved to 0/5 progress

The model's output is margin/20 (train_value `--target margin`, `--margin-scale 20`, clipped at +-3), so +3 TR of final score
is +0.15 output units. A critic that values the commitment moves by a fraction of that, scaled by the chance it is completed.

    py -3 ml/critic_probe.py --models D:/ares/bundles/2026-12-09_j117/models/phase,D:/ares/bundles/2026-12-09_j117/models/value_1 --pack C:/ares/pack/fresh20k
"""
import argparse
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from train_value import value_weight_layout  # noqa: E402

LAYOUT_ORDER = ("mean", "std", "w1", "b1", "w2", "b2", "w3", "b3")


def load_model(directory):
    import residual_common as rc
    meta = json.load(open(os.path.join(directory, "model.json"), encoding="utf-8"))
    if meta.get("kind") not in (rc.LEGACY_KIND, rc.KIND):
        raise SystemExit("%s: unsupported value model kind %r" % (directory, meta.get("kind")))
    rc.validate_residual_metadata(meta, require_kind=False)
    raw = open(os.path.join(directory, "weights.bin"), "rb").read()
    layout = value_weight_layout(meta["obsSize"], meta["hidden"])
    weights = np.frombuffer(raw, dtype="<f4")
    params, offset = {}, 0
    for name, shape in layout:
        size = int(np.prod(shape))
        params[name] = weights[offset:offset + size].reshape(shape).astype(np.float64)
        offset += size
    if offset != weights.size:
        raise SystemExit("%s: the weights file has %d floats, the layout wants %d" % (directory, weights.size, offset))
    params["kind"] = meta.get("kind")
    if meta.get("kind") == rc.KIND:
        rc.validate_residual_params(meta, params)
        params["residual"] = dict(meta["residual"])
    return meta, params


def forward(params, obs, clip, meta=None):
    residual = (meta is not None and meta.get("kind") == "value_mlp_residual") or params.get("kind") == "value_mlp_residual"
    if residual:
        if meta is None:
            raise SystemExit("residual value model requires validated metadata; refusing raw scoring")
        import residual_common as rc
        rc.validate_residual_metadata(meta, require_kind=True)
    z = np.clip((obs - params["mean"]) / params["std"], -clip, clip)
    h1 = np.maximum(z @ params["w1"].T + params["b1"], 0.0)
    h2 = np.maximum(h1 @ params["w2"].T + params["b2"], 0.0)
    raw = h2 @ params["w3"] + params["b3"][0]
    if residual:
        obs = np.asarray(obs, dtype=np.float64)
        raw = np.asarray(raw, dtype=np.float64) + (obs[..., 727] - obs[..., 728]) / 20.0
    return raw


def forward_model(meta, params, obs):
    return forward(params, obs, float(meta.get("clip", 5.0)), meta=meta)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--models", required=True, help="comma-separated model directories")
    parser.add_argument("--pack", required=True)
    parser.add_argument("--types", default="PICK_PHASE,BUILD_CARD,DRAFT_CARDS")
    parser.add_argument("--names", default="D:/ares/tmp/names_now.json")
    parser.add_argument("--rows", type=int, default=2000)
    parser.add_argument("--seed", type=int, default=1)
    args = parser.parse_args()

    names = json.load(open(args.names, encoding="utf-8"))
    token = [i for i, name in enumerate(names) if name.endswith("_isAustellarPick")]
    progress = [i for i, name in enumerate(names) if name.endswith("_myProgress")]
    round_index = names.index("extra:round/40") if "extra:round/40" in names else None
    if len(token) != len(progress):
        raise SystemExit("token and progress columns do not pair up")
    manifest = json.load(open(os.path.join(args.pack, "manifest.json"), encoding="utf-8"))

    # rows that carry the token, from the requested types only
    chosen_types = [t.strip() for t in args.types.split(",") if t.strip()]
    rows, sources = [], []
    rng = np.random.default_rng(args.seed)
    for decision_type in chosen_types:
        info = manifest["types"].get(decision_type)
        path = os.path.join(args.pack, decision_type + ".obs.f16")
        if not info or not os.path.exists(path):
            continue
        obs = np.memmap(path, dtype=np.float16, mode="r").reshape(int(info["rows"]), len(names))
        block = np.asarray(obs[:, token], dtype=np.float32)
        hits = np.flatnonzero(block.max(axis=1) > 0)
        if hits.size:
            take = hits if hits.size <= args.rows else rng.choice(hits, args.rows, replace=False)
            rows.append(np.asarray(obs[take, :], dtype=np.float32))
            sources.append((decision_type, take))
        del obs
    if not rows:
        raise SystemExit("no row in the pack carries the Austellar token")
    obs = np.concatenate(rows, axis=0)
    print("%d rows with the token (%s)" % (obs.shape[0],
          ", ".join("%s:%d" % (t, len(idx)) for t, idx in sources)))
    print("worth of +3 final points in output units: %.3f (labels are margin/20)" % (3.0 / 20.0))

    base_token = obs[:, token].copy()
    base_progress = obs[:, progress].copy()
    cued = base_token > 0
    variants = {}
    variants["no token"] = obs.copy()
    variants["no token"][:, token] = 0.0
    for label, value in (("progress 0.8", 0.8), ("progress 0.0", 0.0)):
        probe = obs.copy()
        # move only the cued milestone (the token is 1 on exactly one column in a valid row)
        probe[:, progress] = np.where(cued, value, base_progress)
        variants[label] = probe

    readings = {}
    for directory in [d.strip() for d in args.models.split(",") if d.strip()]:
        meta, params = load_model(directory)
        if meta["obsSize"] != len(names):
            raise SystemExit("%s: obsSize %d, names %d" % (directory, meta["obsSize"], len(names)))
        base = forward(params, obs, meta["clip"], meta=meta)
        print("\n%s (%s)" % (directory, meta.get("kind")))
        print("  base V on these rows: %+.4f (sd %.4f)" % (base.mean(), base.std()))
        for label in ("no token", "progress 0.8", "progress 0.0"):
            moved = forward_model(meta, params, variants[label])
            delta = moved - base
            se = delta.std(ddof=1) / np.sqrt(len(delta))
            print("  %-13s dV %+8.4f +- %.4f  (%.0f %% of +3 points)"
                  % (label, delta.mean(), 1.96 * se, 100.0 * delta.mean() / 0.15))
        if round_index is not None:
            rounds = np.clip(np.rint(obs[:, round_index] * 40.0), 0, 40)
            for band, keep in (("rounds 1-8", rounds <= 8), ("rounds 9-12", (rounds > 8) & (rounds <= 12)),
                               ("rounds 13+", rounds > 12)):
                if keep.sum() < 50:
                    continue
                moved = forward_model(meta, params, variants["no token"])
                delta = (moved - base)[keep]
                print("    %-12s no token dV %+7.4f +- %.4f  n=%d"
                      % (band, delta.mean(), 1.96 * delta.std(ddof=1) / np.sqrt(len(delta)), len(delta)))
        if np.abs(base_token.sum()) == 0:
            raise SystemExit("no token to perturb")
        readings[directory] = (base, {label: forward_model(meta, params, variants[label])
                                      for label in ("no token", "progress 0.8", "progress 0.0")})
    if len(readings) > 1:
        # The CORPORATION PICK reads the MEDIAN of the trio (`OnePlySearch.chooseCorporation` -> `logit` ->
        # `aggregate`), so the deployable statement is the median's move, not any single member's.
        medians = {label: np.median([arm[1][label] for arm in readings.values()], axis=0)
                   for label in ("no token", "progress 0.8", "progress 0.0")}
        base = np.median([arm[0] for arm in readings.values()], axis=0)
        print("\nENSEMBLE (median of %d models - what the corporation pick reads)" % len(readings))
        for label in ("no token", "progress 0.8", "progress 0.0"):
            delta = medians[label] - base
            se = delta.std(ddof=1) / np.sqrt(len(delta))
            print("  %-13s dV %+8.4f +- %.4f  (%.0f %% of +3 points)"
                  % (label, delta.mean(), 1.96 * se, 100.0 * delta.mean() / 0.15))
    print("\nreading: 'no token' is what the commitment is worth to the critic; a value near zero with a narrow interval")
    print("says the cue is present in the observation but unused, which is the training-data question, not the encoder's.")


if __name__ == "__main__":
    main()
