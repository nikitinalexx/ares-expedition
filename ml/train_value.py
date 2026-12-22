"""Value model V(s): how likely is the decision maker to win from this observation?

Why a separate model (docs/archive/SEARCH.md, docs/archive/EXPERIMENTS.md): night 8 trained the *policy* on games against SMART for
8.7 h and every one of its 62 iterations came out weaker than the parent (86.7% -> ~78% vs RANDOM, 23.8% -> ~18% vs
SMART) while the value loss kept improving. The loss is informative about the *state*, but a binary outcome applied to
the single chosen candidate of ~500 decisions per game cannot give the candidate ranking a direction -- it only blurs
an already good one.

V(s) is dense supervision instead: every recorded state gets the game's result, no candidate and no ranking involved,
so training cannot destroy a policy. It is the baseline the current training lacks (`train_all.py --adv-weight`), and
the leaf evaluation of search.

    z      = clip((obs - mean) / std, -clip, clip)
    h1     = relu(W1 z + b1)
    h2     = relu(W2 h1 + b2)
    logit  = w3 . h2 + b3                    V = sigmoid(logit)

    python ml/train_value.py --data DIR1,DIR2 --out DIR [--epochs 6] [--rows-per-game 16]

Files written: model.json / weights.bin (the contract with MlpValueModel.java), model.pt, train_metrics.json,
reference.json, history.json.
"""
import argparse
import hashlib
import json
import os
import sys
import time

import numpy as np
import torch
from torch import nn

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ares_data import PackedObs, discover_decisions, read_decisions  # noqa: E402
from rank_metrics import auc  # noqa: E402
from train_phase import CLIP, is_validation_game, list_chunks  # noqa: E402

KIND = "value_mlp"
FORMAT_VERSION = 1
BLOCK_ROWS = 200_000
LOCKED_PRESERVE_RUN_DIR = "C:/ares/runs/coplan27/v_cue_preserve"


def validate_a2_cue_specs(cues, drop_columns=None):
    """Loud startup validation of the exact 30 A2 preservation cues (ids/indices/scales/eligibility)."""
    if not isinstance(cues, (list, tuple)) or len(cues) != 30:
        raise SystemExit("cue-preserve: expected exactly 30 A2 cues")
    resources = [
        ("mc_own", 87, 393.0, 1), ("mc_op", 265, 393.0, -1),
        ("plants_own", 88, 83.0, 1), ("plants_op", 266, 83.0, -1),
        ("heat_own", 89, 200.0, 1), ("heat_op", 267, 200.0, -1),
        ("mc_income_plus_tr_own", 81, 121.0, 1), ("mc_income_plus_tr_op", 259, 121.0, -1),
    ]
    seen_ids = set()
    seen_idx = set()
    for i, (cid, idx, scale, sign) in enumerate(resources):
        c = cues[i]
        if not isinstance(c, dict) or c.get("id") != cid or int(c.get("idx", -1)) != idx \
                or abs(float(c.get("delta_obs", -1)) - 1.0 / scale) > 1e-12 \
                or int(c.get("expected_sign", 0)) != sign or c.get("eligible") is not None:
            raise SystemExit("cue-preserve: resource cue table mismatch at %d" % i)
        if cid in seen_ids or idx in seen_idx:
            raise SystemExit("cue-preserve: duplicate resource cue")
        seen_ids.add(cid)
        seen_idx.add(idx)
    for j in range(22):
        c = cues[8 + j]
        idx = 1260 + j
        sign = 1 if j % 2 == 0 else -1
        if not isinstance(c, dict) or int(c.get("idx", -1)) != idx \
                or abs(float(c.get("delta_obs", -1)) - 1.0) > 1e-12 \
                or int(c.get("expected_sign", 0)) != sign \
                or c.get("eligible") != "base_lt_0.5" \
                or not str(c.get("id", "")).startswith("milestone_"):
            raise SystemExit("cue-preserve: milestone cue table mismatch at %d" % j)
        if c["id"] in seen_ids or idx in seen_idx:
            raise SystemExit("cue-preserve: duplicate milestone cue")
        seen_ids.add(c["id"])
        seen_idx.add(idx)
    all_idx = sorted(seen_idx)
    if len(all_idx) != 30 or any(i < 0 or i >= 1282 for i in all_idx) \
            or 727 in seen_idx or 728 in seen_idx:
        raise SystemExit("cue-preserve: A2 cue indices invalid/overlap score columns")
    if drop_columns is not None:
        overlap = set(int(x) for x in drop_columns) & seen_idx
        if overlap:
            raise SystemExit("cue-preserve: dropped columns overlap A2 cues: %s" % sorted(overlap))
    return True


def preserve_timing_line(batches, active_cues_nonzero, active_cue_terms, active_cue_rows,
                          elapsed_s, peak_memory_mb):
    return ("[CUE-PRESERVE] batches=%d active_cues_nonzero=%d active_cue_terms=%d "
            "active_cue_rows=%d elapsed_s=%.3f peak_memory_mb=%.1f"
            % (int(batches), int(active_cues_nonzero), int(active_cue_terms), int(active_cue_rows),
               float(elapsed_s), float(peak_memory_mb)))


def verify_parent_copy(parent, source, source_meta, model=None, expected_clip=None):
    """Assert the frozen parent copy is bit-identical to loaded init_from source (and candidate pre-step)."""
    pairs = [
        ("w1", parent.w1.weight, source["w1"]),
        ("b1", parent.w1.bias, source["b1"]),
        ("w2", parent.w2.weight, source["w2"]),
        ("b2", parent.w2.bias, source["b2"]),
        ("w3", parent.w3.weight, np.asarray(source["w3"]).reshape(1, -1)),
        ("b3", parent.w3.bias, np.asarray(source["b3"]).reshape(1)),
        ("mean", parent.mean, source["mean"]),
        ("std", parent.std, source["std"]),
    ]
    for name, tensor, arr in pairs:
        want = np.asarray(arr, dtype=np.float32)
        got = tensor.detach().cpu().numpy().astype(np.float32)
        if got.shape != want.shape or not np.array_equal(got, want):
            diff = float(np.max(np.abs(got - want))) if got.shape == want.shape else float("inf")
            raise SystemExit("cue-preserve: frozen parent copy differs from init_from at %s (max %.9g)"
                             % (name, diff))
    clip_want = float(source_meta.get("clip", parent.clip))
    if expected_clip is not None and abs(float(expected_clip) - clip_want) > 1e-12:
        raise SystemExit("cue-preserve: parent clip differs from expected")
    if abs(float(parent.clip) - clip_want) > 1e-12:
        raise SystemExit("cue-preserve: parent copy clip mismatch")
    if model is not None:
        for name, pm, mm in (("w1", parent.w1.weight, model.w1.weight),
                             ("b1", parent.w1.bias, model.w1.bias),
                             ("w2", parent.w2.weight, model.w2.weight),
                             ("b2", parent.w2.bias, model.w2.bias),
                             ("w3", parent.w3.weight, model.w3.weight),
                             ("b3", parent.w3.bias, model.w3.bias),
                             ("mean", parent.mean, model.mean),
                             ("std", parent.std, model.std)):
            if not torch.equal(pm.detach().cpu(), mm.detach().cpu()):
                raise SystemExit("cue-preserve: parent copy differs from candidate pre-step %s" % name)
        if abs(float(parent.clip) - float(model.clip)) > 1e-12:
            raise SystemExit("cue-preserve: parent copy clip differs from candidate pre-step")
    return True

# `--types` narrows the corpus to the decision types named on the command line. A phase critic (PICK_PHASE) and a
# mulligan critic (MULLIGAN) must not be trained on the other types' rows: their targets live on a different scale
# (label mean 0.40 for the phase corpus against 0.19 for the whole game), and mixing them only adds labels the critic
# will never be asked about.
TYPES_FILTER = set()


def decisions_of(data_dirs):
    """discover_decisions, narrowed by --types (empty = every type in the corpus)."""
    found = discover_decisions(data_dirs)
    return [d for d in found if not TYPES_FILTER or d in TYPES_FILTER]

# The owner's recipe (21/11): batch at most 64, best at 1; 5 M+ states, ONE pass. It was never applied to the critics -
# they ran at 4096, i.e. 140 optimiser updates for the whole champion (14 s), which caps the model regardless of the data.
# THE DEPLOYED RECIPE (11/12, L669): the champion's value members were trained at batch 4096 with weight_decay 1e-3 for four
# epochs; the branch's members were built at batch 64 with 1e-5, and the SAME corpus then read 0.5762 against 0.6367 on a foreign
# pack. A default that is not the deployed recipe is a silent treatment of its own (METHOD 33).
DEFAULT_BATCH = 4096
# The margin target's winsorising (the clip on margin/20). 3.0 is the deployed recipe; a tighter clip trains the critic on
# the TYPICAL margin and ignores the blowouts - the end-game line measured that the tail is where a margin's signal lives
# (the win rate was null while the winsorised margin read +1.22, L723), so the value of a tighter target is an open question
# this constant makes testable (`--target-clip`).
TARGET_CLIP = 3.0


def value_weight_layout(obs_size, hidden):
    h1, h2 = hidden
    return [("mean", (obs_size,)), ("std", (obs_size,)),
            ("w1", (h1, obs_size)), ("b1", (h1,)),
            ("w2", (h2, h1)), ("b2", (h2,)),
            ("w3", (h2,)), ("b3", (1,))]


def numpy_forward(params, clip, obs):
    """Independent implementation of the forward pass: obs [obs_size] -> logit."""
    z = np.clip((obs - params["mean"]) / params["std"], -clip, clip)
    h1 = np.maximum(params["w1"] @ z + params["b1"], 0.0)
    h2 = np.maximum(params["w2"] @ h1 + params["b2"], 0.0)
    return params["w3"] @ h2 + params["b3"][0]


def mask_features(params, columns):
    """Make the exported model *provably* ignore these observation columns.

    Zeroing a column in the training data is not enough. The first-layer weights of a column that is always zero never
    receive a gradient, so they keep their random initial values - and at play time the engine feeds the real (non-zero)
    value, which then adds pure noise. Here the weights and the normalisation of those columns are zeroed, so the column
    contributes nothing whatever the engine sends; `main` then refuses to export a model that is not invariant to them.
    """
    if not columns:
        return params
    columns = np.asarray(sorted(columns), dtype=np.int64)
    masked = dict(params)
    w1 = np.array(params["w1"], dtype=np.float64)
    w1[:, columns] = 0.0
    masked["w1"] = w1.astype(params["w1"].dtype)
    mean = np.array(params["mean"], dtype=np.float64)
    mean[columns] = 0.0
    masked["mean"] = mean.astype(params["mean"].dtype)
    std = np.array(params["std"], dtype=np.float64)
    std[columns] = 1.0
    masked["std"] = std.astype(params["std"].dtype)
    return masked


def column_indices(names_path, prefixes):
    """The observation columns matching the patterns: a PREFIX, or a GLOB when it contains * (None when none were asked for).

    Why the glob (11/12): the achievement columns end with _achievedByMe/_achievedByOpponent, so a prefix cannot select
    exactly them - milestone_ would also train the 44 existing milestone columns. milestone_*_achievedBy* selects the 22.
    """
    import fnmatch
    prefixes = [part.strip() for part in str(prefixes or "").split(",") if part.strip()]
    if not prefixes:
        return None
    if not names_path:
        raise SystemExit("--train-columns needs --names: a column is named, not numbered")
    names = json.load(open(names_path, encoding="utf-8"))
    found = [index for index, name in enumerate(names)
             if any((fnmatch.fnmatchcase(name, pattern) if "*" in pattern else name.startswith(pattern))
                    for pattern in prefixes)]
    if not found:
        raise SystemExit("no observation column matches %s - the pattern is wrong" % prefixes)
    return found


def frozen_delta_max(params, source, columns):
    """The max |delta| over every tensor the declared columns did NOT touch (`--train-columns`).

    The first layer's weights on the declared columns may move; every OTHER first-layer weight, and the whole second and
    third layer, must stay bit-identical for the parent's volume to be inherited (comparable.effective_volume). A drifted
    fine-tune reads a positive number here and keeps only its own games (L680).
    """
    keep = np.ones(params["w1"].shape[1], dtype=bool)
    keep[np.asarray(columns, dtype=np.int64)] = False
    untouched = np.abs(params["w1"][:, keep].astype(np.float64) - source["w1"][:, keep].astype(np.float64)).max()
    whole = max(float(np.abs(params[name].astype(np.float64) - source[name].astype(np.float64)).max())
                for name in ("b1", "w2", "b2", "w3", "b3"))
    return float(max(untouched, whole))


def load_exported_value(directory):
    """The parameters and metadata of an exported value model (weights.bin layout = mean, std, w1, b1, w2, b2, w3, b3).

    Accepts legacy `value_mlp` and `value_mlp_residual`; a residual model must satisfy the exact metadata and exported
    score-column zero-weight/mean-0/std-1 contract. Legacy output/arithmetic is unchanged.
    """
    import residual_common as rc
    meta = json.load(open(os.path.join(directory, "model.json"), encoding="utf-8"))
    if meta.get("kind") not in (rc.LEGACY_KIND, rc.KIND):
        raise SystemExit("%s: unsupported value model kind %r" % (directory, meta.get("kind")))
    rc.validate_residual_metadata(meta, require_kind=False)
    with open(os.path.join(directory, "weights.bin"), "rb") as handle:
        raw_bytes = handle.read()
    if "weightsSha256" in meta and hashlib.sha256(raw_bytes).hexdigest() != meta["weightsSha256"]:
        raise SystemExit("%s: weights.bin does not match model.json weightsSha256" % directory)
    if "weightsCount" in meta and len(raw_bytes) != int(meta["weightsCount"]) * 4:
        raise SystemExit("%s: weights.bin length does not match weightsCount" % directory)
    raw = np.frombuffer(raw_bytes, dtype="<f4")
    params, position = {}, 0
    for name, shape in value_weight_layout(meta["obsSize"], meta["hidden"]):
        size = int(np.prod(shape))
        chunk = raw[position:position + size]
        if len(chunk) != size:
            raise SystemExit("%s: weights.bin is shorter than its model.json layout" % directory)
        params[name] = np.array(chunk, dtype=np.float32).reshape(shape)
        position += size
    if position != raw.size:
        raise SystemExit("%s: weights.bin has %d unexpected values" % (directory, raw.size - position))
    if meta.get("kind") == rc.KIND:
        rc.validate_residual_params(meta, params)
    params["kind"] = meta.get("kind")
    if meta.get("kind") == rc.KIND:
        params["residual"] = dict(meta["residual"])
    params["meta"] = meta
    return params, meta

def clip_aware_twin_deltas(margin_raw, margin_scale=20.0, target_clip=TARGET_CLIP):
    """Per-row derivative of the clipped margin target (margin/scale clipped at +/-target_clip) for +1 own VP / +1 op VP."""
    margin = np.asarray(margin_raw, dtype=np.float64)
    limit = float(target_clip) * float(margin_scale)
    clipped = np.clip(margin, -limit, limit)
    d_own = (np.clip(margin + 1.0, -limit, limit) - clipped) / float(margin_scale)
    d_op = (np.clip(margin - 1.0, -limit, limit) - clipped) / float(margin_scale)
    return d_own, d_op


def validate_cue_twin_names(names_list):
    if not isinstance(names_list, list) or len(names_list) != 1282 \
            or names_list[727] != "score:my_winning_points" \
            or names_list[728] != "score:opponent_winning_points":
        raise SystemExit("--cue-twins names validation failed (1282 and columns 727/728)")
    return True


def validate_cue_twin_drop(drop):
    if len(drop) != 268 or len(set(drop)) != len(drop) \
            or min(drop) < 0 or max(drop) >= 1282 or 727 in drop or 728 in drop:
        raise SystemExit("--cue-twins drop-prefix mask must be 268 valid non-score columns")
    return True


LOCKED_INIT_FROM = "C:/ares/bundles/zero_world/models/value_3"
LOCKED_INIT_SHA = "7fe7c243973491ccb4dc6d140811ee8f5ab275489c0572fee6d27dd9e1d7d378"


def validate_value_init_from(directory):
    """Strict validation of a warm-start value model before any output directory is created."""
    directory_norm = os.path.normpath(directory).replace("\\", "/")
    locked_norm = os.path.normpath(LOCKED_INIT_FROM).replace("\\", "/")
    if directory_norm.lower() != locked_norm.lower():
        raise SystemExit("--cue-twins locks --init-from C:/ares/bundles/zero_world/models/value_3, got %s" % directory)
    mp = os.path.join(directory, "model.json")
    wp = os.path.join(directory, "weights.bin")
    if not os.path.exists(mp) or not os.path.exists(wp):
        raise SystemExit("init-from missing model.json/weights.bin: %s" % directory)
    meta = json.load(open(mp, encoding="utf-8"))
    expected = {"kind": "value_mlp", "obsSize": 1282, "hidden": [512, 256], "clip": 40.0,
                "weightsCount": 791045, "observationHash": "bb5a02d3f816b7bb",
                "weightsSha256": LOCKED_INIT_SHA}
    for key, want in expected.items():
        if meta.get(key) != want:
            raise SystemExit("init-from %s=%r != locked %r" % (key, meta.get(key), want))
    with open(wp, "rb") as handle:
        raw_bytes = handle.read()
    if len(raw_bytes) != int(meta["weightsCount"]) * 4:
        raise SystemExit("init-from weights.bin length mismatch")
    if hashlib.sha256(raw_bytes).hexdigest() != expected["weightsSha256"]:
        raise SystemExit("init-from weights.bin sha256 mismatch")
    return meta


def export_value(out_dir, observation_hash, obs_size, hidden, clip, params, reference, kind=None, extra_meta=None):
    layout = value_weight_layout(obs_size, hidden)
    chunks = []
    for name, shape in layout:
        arr = np.asarray(params[name], dtype="<f4")
        if arr.shape != tuple(shape):
            raise ValueError(f"{name}: expected shape {shape}, got {arr.shape}")
        if not np.isfinite(arr).all():
            raise ValueError(f"{name} contains NaN/Inf: the training diverged, the model is not exported")
        chunks.append(arr.reshape(-1).tobytes())
    raw = b"".join(chunks)
    meta = {"kind": KIND if kind is None else kind, "version": FORMAT_VERSION,
            "observationHash": observation_hash, "obsSize": obs_size,
            "hidden": list(hidden), "clip": clip, "weightsCount": len(raw) // 4,
            "weightsSha256": hashlib.sha256(raw).hexdigest()}
    if extra_meta:
        meta.update(extra_meta)
    for name, data in (("weights.bin", raw), ("model.json", json.dumps(meta, indent=1).encode()),
                       ("reference.json", json.dumps(reference).encode())):
        tmp = os.path.join(out_dir, name + ".tmp")
        with open(tmp, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, os.path.join(out_dir, name))
    return meta




class ValueNet(nn.Module):
    """obs -> logit of P(win). Same shape as the Java MlpValueModel reads."""

    def __init__(self, obs_size, hidden, mean, std, clip=40.0, dropout_first=0.0, dropout_second=0.0):
        super().__init__()
        self.clip = float(clip)
        self.register_buffer("mean", torch.as_tensor(mean))
        self.register_buffer("std", torch.as_tensor(std))
        self.w1 = nn.Linear(obs_size, hidden[0])
        self.w2 = nn.Linear(hidden[0], hidden[1])
        self.w3 = nn.Linear(hidden[1], 1)
        # The owner's NETWORK schedule (23/11): a strong 0.5 on the first layer, 0.2 on the second, nothing deeper.
        # Dropout has no parameters, so the exported weights and the Java MlpValueModel are unchanged.
        self.drop1 = nn.Dropout(dropout_first) if dropout_first > 0 else nn.Identity()
        self.drop2 = nn.Dropout(dropout_second) if dropout_second > 0 else nn.Identity()

    def forward(self, x):
        z = (x - self.mean) / self.std
        if self.clip > 0:
            z = torch.clamp(z, -self.clip, self.clip)
        h1 = self.drop1(torch.relu(self.w1(z)))
        h2 = self.drop2(torch.relu(self.w2(h1)))
        return self.w3(h2).squeeze(-1)


def scale_by_max(obs, index=None, percentile=None):
    """Per-feature division by the observed maximum (the owner's scheme): z = x / max, no centring, nothing clipped.

    A per-feature affine map cannot change what the network can represent - the first layer absorbs it - so the only thing
    that matters is WHERE the representation saturates. mean/std with a clamp saturates at mean + clip * sd, which for a rare
    counter can be 170 sd deep in the tail; dividing by the maximum saturates nowhere inside the observed range and simply
    extrapolates beyond it. The cost is different scales per feature (a rare counter stays small), so this is an A/B to be
    measured, not an assumption.
    """
    sample = np.asarray(obs[np.asarray(index, dtype=np.int64)]) if index is not None else obs
    if len(sample) > BLOCK_ROWS:
        sample = sample[:BLOCK_ROWS]
    values = sample.astype(np.float32)
    if percentile is None:
        scale = np.abs(values).max(axis=0)
    else:
        scale = np.percentile(np.abs(values), percentile, axis=0)
    scale = np.where(scale < 1e-6, 1.0, scale).astype(np.float32)
    return np.zeros_like(scale), scale


def standardize(obs, index=None):
    if index is not None:
        sample = np.asarray(obs[np.asarray(index, dtype=np.int64)])
    else:
        # NOTE: the pool is ordered by (game, seat, step), so "the first rows" are the OPENING of the first games. For a
        # block that is zero at the start of a game and dense later (the hand identity bits) those statistics are
        # systematically wrong: mean too low, std too low, so the block enters the first layer unnormalised. Pass a random
        # sample (--stats-random, ml/hand_ab.py) when the question is about such a block.
        sample = obs if len(obs) <= BLOCK_ROWS else obs[:BLOCK_ROWS]
    mean = sample.astype(np.float32).mean(0)
    std = sample.astype(np.float32).std(0)
    return mean, np.where(std < 1e-3, 1.0, std).astype(np.float32)


def fit_value(obs, outcome, hidden=(256, 128), epochs=6, lr=1e-3, weight_decay=1e-5, batch=4096,
              seed=1, device="cpu", val_fraction=0.1, steps=0, label_mean=None, verbose=True,
              train_idx=None, val_idx=None, target=None, target_kind="outcome", stats_idx=None,
              clip=40.0, scale="mean", optimizer="adam", momentum=0.9, game=None, batch_probe=0,
              shuffle=True, train_eval_rows=0, train_eval_games=200,
              dropout_first=0.0, dropout_second=0.0, fixed_scale=None, fixed_clip=1e6, init_from=None,
              train_columns=None, sample_weights=None, cue_twin=None, cue_preserve=None,
              public_zero_columns=None, public_hand_weight=0.0):
    """Trains V on (obs f16/f32 [n, obsSize], outcome f32 [n]). Returns the best epoch as numpy parameters.

    The split is by game (`train_idx` / `val_idx` from the caller, or a hash of the row's game id), so the same game
    never sits on both sides. `label_mean` is the constant predictor of the reference loss.

    `target_kind="margin"` trains on the final score difference instead of the win, as a regression: the score is the
    game's own objective and carries how *dominant* a position was, which a binary label throws away. `outcome` is still
    used for the reported AUC, so both targets are compared on the same footing.

    `optimizer="sgd"` with `momentum` is the owner's optimiser (SGD 0.01 + momentum 0.9): the critic trainer could not
    express it before, so every "batch size does not help" measurement was made with Adam, a different update rule.
    """
    rng = np.random.default_rng(seed)
    torch.manual_seed(int(seed))  # L1072: weight init/operations must be reproducible for a repeated seed in one process
    device = torch.device(device)
    target = outcome if target is None else target
    public_idx = None
    if public_zero_columns is not None:
        pub_cols = np.asarray(sorted(set(int(c) for c in public_zero_columns)), dtype=np.int64)
        if len(pub_cols) == 0 or pub_cols.min() < 0 or pub_cols.max() >= int(obs.shape[1]):
            raise SystemExit("public-hand-twin: zero column list is empty or out of range")
        if not np.isfinite(public_hand_weight) or not (0.0 < float(public_hand_weight) < 1.0):
            raise SystemExit("public-hand-twin: --public-hand-weight must be strictly between 0 and 1, got %r"
                             % (public_hand_weight,))
        public_idx = torch.as_tensor(pub_cols, dtype=torch.long, device=device)
        if verbose:
            print("  public-hand-twin: %d public-zeroed columns, loss weight %.3f"
                  % (len(pub_cols), float(public_hand_weight)), flush=True)
    elif float(public_hand_weight) != 0.0:
        raise SystemExit("public-hand-twin: weight set without columns (would silently do nothing)")
    if scale == "fixed":
        # A FROZEN scale vector (ml/frozen_scale.py): the same column is divided by the same number in every corpus, so a
        # cross-corpus comparison no longer re-scales the representation (L388). mean 0, and the clip is the caller's.
        if not fixed_scale:
            raise SystemExit("scale=fixed needs --scale-vector")
        mean = np.zeros(len(fixed_scale), dtype=np.float32)
        std = np.asarray(fixed_scale, dtype=np.float32)
        clip = fixed_clip
    elif scale == "max":
        mean, std = scale_by_max(obs, stats_idx)
        # Effectively no clamp. It cannot be 0: the Java model computes min(v, clip), so a zero would flatten every input
        # to 0 and the exported net would answer a constant. 1e6 is out of reach of any encoded value.
        clip = 1e6
    elif scale == "max99":
        mean, std = scale_by_max(obs, stats_idx, percentile=99.9)
        clip = 1e6
    else:
        mean, std = standardize(obs, stats_idx)
    if train_idx is None or val_idx is None:
        split = is_validation_game(np.arange(len(obs)).astype(np.uint64), val_fraction) if val_fraction else \
            np.zeros(len(obs), dtype=bool)
        train_idx, val_idx = np.flatnonzero(~split), np.flatnonzero(split)
    if len(val_idx) < 10:
        train_idx, val_idx = np.arange(len(obs)), np.arange(min(len(obs), 1000))
    seen_idx = None
    if train_eval_games > 0 and game is not None:
        # A RANDOM game-level sample of train games (not the corpus tail: rows are game-major, so the last 4096 rows are
        # ~11 games and their AUC has an effective sample of 11 outcomes - the owner's challenge, 23/11).
        train_games = np.unique(game[train_idx])
        pick = rng.choice(train_games, size=min(train_eval_games, len(train_games)), replace=False)
        seen_idx = train_idx[np.isin(game[train_idx], pick)]
    elif train_eval_rows > 0:
        seen_idx = train_idx[-train_eval_rows:]
    if init_from:
        # THE WARM START (11/12, L674): keep the source model's own input transform (mean/std) and every weight, then train.
        # The source's mean/std ARE the transform the weights were learned in; recomputing them here would silently rotate the
        # function the warm start is supposed to preserve.
        source, source_meta = load_exported_value(init_from)
        if source_meta.get("kind") == "value_mlp_residual":
            raise SystemExit("init_from residual value model is unsupported; refusing silent raw warm start")
        if int(source_meta["obsSize"]) != int(obs.shape[1]) or list(source_meta["hidden"]) != list(hidden):
            raise SystemExit("init-from %s is %dx%s, this run is %dx%s - a warm start must keep the shape"
                             % (init_from, source_meta["obsSize"], source_meta["hidden"], obs.shape[1], list(hidden)))
        mean = source["mean"]
        std = source["std"]
        clip = float(source_meta.get("clip", clip))
    else:
        source = None
        source_meta = None
    model = ValueNet(obs.shape[1], list(hidden), mean, std, clip=clip,
                     dropout_first=dropout_first, dropout_second=dropout_second).to(device)
    if init_from:
        with torch.no_grad():
            model.w1.weight.copy_(torch.as_tensor(source["w1"]))
            model.w1.bias.copy_(torch.as_tensor(source["b1"]))
            model.w2.weight.copy_(torch.as_tensor(source["w2"]))
            model.w2.bias.copy_(torch.as_tensor(source["b2"]))
            model.w3.weight.copy_(torch.as_tensor(source["w3"]).reshape(1, -1))
            model.w3.bias.copy_(torch.as_tensor(source["b3"]).reshape(1))
        if verbose:
            print("  warm start from %s (mean/std and all weights loaded; clip %.1f)" % (init_from, clip), flush=True)
    preserve_parent = None
    preserve_state = None
    if cue_preserve is not None:
        if init_from is None or source is None or source_meta is None:
            raise SystemExit("cue-preserve needs --init-from and the exact frozen parent source")
        if train_columns is not None:
            raise SystemExit("cue-preserve cannot be combined with --train-columns")
        cues = list(cue_preserve.get("cues", []))
        validate_a2_cue_specs(cues)
        preserve_weight = float(cue_preserve.get("weight", 50.0))
        if not np.isfinite(preserve_weight) or abs(preserve_weight - 50.0) > 1e-12:
            raise SystemExit("cue-preserve locks weight 50.0")
        preserve_parent = ValueNet(obs.shape[1], list(hidden), source["mean"], source["std"],
                                   clip=float(source_meta.get("clip", clip))).to(device)
        with torch.no_grad():
            preserve_parent.w1.weight.copy_(torch.as_tensor(source["w1"]))
            preserve_parent.w1.bias.copy_(torch.as_tensor(source["b1"]))
            preserve_parent.w2.weight.copy_(torch.as_tensor(source["w2"]))
            preserve_parent.w2.bias.copy_(torch.as_tensor(source["b2"]))
            preserve_parent.w3.weight.copy_(torch.as_tensor(source["w3"]).reshape(1, -1))
            preserve_parent.w3.bias.copy_(torch.as_tensor(source["b3"]).reshape(1))
        preserve_parent.eval()
        for p in preserve_parent.parameters():
            p.requires_grad_(False)
        verify_parent_copy(preserve_parent, source, source_meta, model=model)
        preserve_state = {
            "cues": cues, "weight": preserve_weight,
            "rows_per_batch": int(cue_preserve.get("rows_per_batch", 256)),
            "require_full_batch": bool(cue_preserve.get("require_full_batch", False)),
            "batches": 0, "active_cue_terms": 0, "active_cue_rows": 0,
            "per_cue_active_rows": {c["id"]: 0 for c in cues},
        }
        if not np.isfinite(float(preserve_weight)):
            raise SystemExit("cue-preserve weight non-finite")
    frozen = None
    if train_columns is not None:
        # THE MINIMAL INTERVENTION (11/12, after L677): a warm start that trains every weight drifts away from the function that
        # plays at the champion's level - 2 000 games cost 8 points of mirror, 8 000 cost 5.4. Training ONLY the declared columns
        # of the first layer keeps every other number exactly as it was, so the model can learn the new channel and nothing else.
        if init_from is None:
            raise SystemExit("--train-columns needs --init-from: there is nothing to preserve otherwise")
        columns = np.asarray(sorted(train_columns), dtype=np.int64)
        mask = torch.zeros(model.w1.weight.shape[1], dtype=torch.bool, device=device)
        mask[torch.as_tensor(columns, device=device)] = True
        frozen = {"mask": mask,
                  "w1": model.w1.weight.detach().clone(),
                  "b1": model.w1.bias.detach().clone(),
                  "w2w": model.w2.weight.detach().clone(), "w2b": model.w2.bias.detach().clone(),
                  "w3w": model.w3.weight.detach().clone(), "w3b": model.w3.bias.detach().clone()}
        if verbose:
            print("  minimal intervention: only %d observation column(s) of the first layer train" % len(columns), flush=True)
    optimizer = (torch.optim.SGD(model.parameters(), lr=lr, momentum=momentum, weight_decay=weight_decay)
                 if optimizer == "sgd"
                 else torch.optim.Adam(model.parameters(), lr=lr, weight_decay=weight_decay))
    regression = target_kind in ("margin", "myscore")
    loss_fn = nn.MSELoss() if regression else nn.BCEWithLogitsLoss()
    steps = steps or (len(train_idx) + batch - 1) // batch
    label_mean = float(target[train_idx].mean()) if label_mean is None else label_mean
    constant = (float(np.mean((target[train_idx] - label_mean) ** 2)) if regression
                else float(-(label_mean * np.log(max(label_mean, 1e-9))
                             + (1 - label_mean) * np.log(max(1 - label_mean, 1e-9)))))

    def tensor(array, idx):
        return torch.from_numpy(array[idx].astype(np.float32)).to(device)

    def evaluate(idx, zero_public=False):
        model.eval()
        logits = []
        with torch.no_grad():
            for s in range(0, len(idx), BLOCK_ROWS):
                xb = tensor(obs, idx[s:s + BLOCK_ROWS])
                if zero_public:
                    xb = xb.clone()
                    xb[:, public_idx] = 0.0
                logits.append(model(xb).float().cpu().numpy())
        model.train()
        return np.concatenate(logits)

    history, best = [], {"val_loss": float("inf"), "epoch": 0, "state": None}
    probe = []
    if preserve_state is not None and device.type == "cuda":
        torch.cuda.reset_peak_memory_stats()
    for epoch in range(1, epochs + 1):
        model.train()
        running, running_twin, running_preserve, seen, batches = 0.0, 0.0, 0.0, 0, 0
        permutation = rng.permutation(train_idx) if shuffle else np.asarray(train_idx)
        for b in range(steps):
            slice_ = permutation[b * batch:(b + 1) * batch]
            if len(slice_) < 2:
                break
            batches += 1
            xb = tensor(obs, slice_)
            logits = model(xb)
            yb = tensor(target, slice_)
            if sample_weights is None:
                loss = loss_fn(logits, yb)
            else:
                if regression:
                    per_example = nn.functional.mse_loss(logits, yb, reduction="none")
                else:
                    per_example = nn.functional.binary_cross_entropy_with_logits(logits, yb, reduction="none")
                wb = torch.from_numpy(np.asarray(sample_weights, dtype=np.float32)[slice_]).to(device)
                wb = wb / wb.mean().clamp_min(1e-12)
                loss = (per_example * wb).mean()
            if public_idx is not None:
                xb_public = xb.clone()
                xb_public[:, public_idx] = 0.0
                logits_public = model(xb_public)
                if sample_weights is None:
                    loss_public = loss_fn(logits_public, yb)
                else:
                    if regression:
                        per_example_public = nn.functional.mse_loss(logits_public, yb, reduction="none")
                    else:
                        per_example_public = nn.functional.binary_cross_entropy_with_logits(
                            logits_public, yb, reduction="none")
                    loss_public = (per_example_public * wb).mean()
                loss = (1.0 - float(public_hand_weight)) * loss + float(public_hand_weight) * loss_public
            twin_value = 0.0
            if cue_twin is not None:
                own_col = int(cue_twin["own_col"])
                op_col = int(cue_twin["op_col"])
                x_own = xb.clone()
                x_own[:, own_col] += 1.0
                x_op = xb.clone()
                x_op[:, op_col] += 1.0
                d_own = torch.from_numpy(np.asarray(cue_twin["delta_own"][slice_], dtype=np.float32)).to(device)
                d_op = torch.from_numpy(np.asarray(cue_twin["delta_op"][slice_], dtype=np.float32)).to(device)
                twin = (((model(x_own) - logits - d_own) ** 2).mean()
                        + ((model(x_op) - logits - d_op) ** 2).mean())
                if not torch.isfinite(twin):
                    raise SystemExit("the cue-twin loss is non-finite in epoch %d" % epoch)
                twin_value = float(twin.detach())
                loss = loss + float(cue_twin["weight"]) * twin
            preserve_value = 0.0
            if preserve_state is not None:
                if preserve_state["require_full_batch"] and len(slice_) < preserve_state["rows_per_batch"]:
                    raise SystemExit("cue-preserve: batch has %d rows < locked %d"
                                     % (len(slice_), preserve_state["rows_per_batch"]))
                n_sub = min(preserve_state["rows_per_batch"], len(slice_))
                xb_sub = xb[:n_sub]
                cand_base = logits[:n_sub]
                with torch.no_grad():
                    parent_base = preserve_parent(xb_sub)
                active = []
                for cue in preserve_state["cues"]:
                    idx_c = int(cue["idx"])
                    if idx_c < 0 or idx_c >= xb_sub.shape[1]:
                        raise SystemExit("cue-preserve: cue index out of range %d" % idx_c)
                    if cue.get("eligible") == "base_lt_0.5":
                        mask_c = xb_sub[:, idx_c] < 0.5
                    elif cue.get("eligible") is None:
                        mask_c = torch.ones(n_sub, dtype=torch.bool, device=device)
                    else:
                        raise SystemExit("cue-preserve: unknown eligibility %r" % cue.get("eligible"))
                    n_elig = int(mask_c.sum().item())
                    if n_elig > 0:
                        active.append((cue, mask_c, n_elig))
                if not active:
                    raise SystemExit("cue-preserve: zero active cues in batch %d" % b)
                blocks = []
                for cue, _mask_c, _n_elig in active:
                    block = xb_sub.clone()
                    delta_t = torch.tensor(float(cue["delta_obs"]), dtype=torch.float32, device=device)
                    block[:, int(cue["idx"])] = block[:, int(cue["idx"])] + delta_t
                    blocks.append(block)
                x_pert = torch.cat(blocks, dim=0)
                cand_pert = model(x_pert).reshape(len(active), n_sub)
                with torch.no_grad():
                    parent_pert = preserve_parent(x_pert).reshape(len(active), n_sub)
                terms = []
                for j, (cue, mask_c, n_elig) in enumerate(active):
                    cand_delta = cand_pert[j] - cand_base
                    parent_delta = parent_pert[j] - parent_base
                    diff = cand_delta - parent_delta
                    term = (diff[mask_c] ** 2).mean()
                    if not torch.isfinite(term):
                        raise SystemExit("cue-preserve: non-finite cue term at %s" % cue["id"])
                    terms.append(term)
                    preserve_state["per_cue_active_rows"][cue["id"]] += n_elig
                    preserve_state["active_cue_rows"] += n_elig
                preserve_state["active_cue_terms"] += len(active)
                preserve_state["batches"] += 1
                preserve_loss = torch.stack(terms).mean()
                if not torch.isfinite(preserve_loss):
                    raise SystemExit("cue-preserve: non-finite preserve loss")
                preserve_value = float(preserve_loss.detach())
                loss = loss + preserve_state["weight"] * preserve_loss
            if not torch.isfinite(loss):
                raise SystemExit(f"the value loss is {float(loss)} in epoch {epoch}: the training diverged")
            if batch_probe and epoch == 1 and len(probe) < batch_probe:
                # Batch-to-batch jumpiness is the visible sign of a broken shuffle: if consecutive batches carry rows of the
                # same game, their labels are nearly identical and the loss swings with whichever game is in front. Counting
                # the distinct games in the batch is the direct measure; the swing is what it looks like.
                labels = outcome[slice_]
                both = 0.0 < float(labels.mean()) < 1.0
                probe.append({"batch": b,
                              "loss": round(float(loss), 4),
                              "games": int(len(np.unique(game[slice_]))) if game is not None else None,
                              "label": round(float(labels.mean()), 3),
                              "row_game": int(game[slice_][0]) if game is not None else None,
                              "auc": round(float(auc(logits.detach().cpu().numpy(), labels)), 4) if both else None})
            optimizer.zero_grad()
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 5.0)
            optimizer.step()
            if frozen is not None:
                # project back everything the intervention did not declare: the model stays the champion's function except for
                # the columns being taught
                with torch.no_grad():
                    model.w1.weight[:, ~frozen["mask"]] = frozen["w1"][:, ~frozen["mask"]]
                    model.w1.bias.copy_(frozen["b1"])
                    model.w2.weight.copy_(frozen["w2w"])
                    model.w2.bias.copy_(frozen["w2b"])
                    model.w3.weight.copy_(frozen["w3w"])
                    model.w3.bias.copy_(frozen["w3b"])
            running += float(loss) * len(slice_)
            running_twin += twin_value * len(slice_)
            running_preserve += preserve_value * len(slice_)
            seen += len(slice_)
        val_logits = evaluate(val_idx)
        if regression:
            val_loss = float(nn.functional.mse_loss(
                torch.from_numpy(val_logits), torch.from_numpy(target[val_idx].astype(np.float32))))
        else:
            val_loss = float(nn.functional.binary_cross_entropy_with_logits(
                torch.from_numpy(val_logits), torch.from_numpy(outcome[val_idx].astype(np.float32))))
        row = {"epoch": epoch, "train_loss": running / max(seen, 1), "val_loss": val_loss,
               "constant_val_loss": constant, "auc": auc(val_logits, outcome[val_idx]),
               "brier": float(np.mean((1 / (1 + np.exp(-val_logits)) - outcome[val_idx]) ** 2)),
               "batches": batches}
        if public_idx is not None:
            val_logits_public = evaluate(val_idx, zero_public=True)
            if regression:
                val_loss_public = float(nn.functional.mse_loss(
                    torch.from_numpy(val_logits_public), torch.from_numpy(target[val_idx].astype(np.float32))))
            else:
                val_loss_public = float(nn.functional.binary_cross_entropy_with_logits(
                    torch.from_numpy(val_logits_public), torch.from_numpy(outcome[val_idx].astype(np.float32))))
            row["val_loss_full"] = val_loss
            row["val_loss_public"] = val_loss_public
            row["auc_public"] = auc(val_logits_public, outcome[val_idx])
            val_loss = (1.0 - float(public_hand_weight)) * val_loss + float(public_hand_weight) * val_loss_public
            row["val_loss"] = val_loss
        if cue_twin is not None:
            row["twin_loss"] = running_twin / max(seen, 1)
            row["twin_weight"] = float(cue_twin["weight"])
        if preserve_state is not None:
            row["preserve_loss"] = running_preserve / max(seen, 1)
            row["preserve_weight"] = float(preserve_state["weight"])
        if seen_idx is not None:
            seen_logits = evaluate(seen_idx)
            if regression:
                seen_loss = float(nn.functional.mse_loss(torch.from_numpy(seen_logits),
                                                         torch.from_numpy(target[seen_idx].astype(np.float32))))
            else:
                seen_loss = float(nn.functional.binary_cross_entropy_with_logits(
                    torch.from_numpy(seen_logits), torch.from_numpy(outcome[seen_idx].astype(np.float32))))
            row["seen_loss"] = seen_loss
            row["seen_auc"] = auc(seen_logits, outcome[seen_idx])
        history.append(row)
        if verbose:
            print(json.dumps({k: (round(v, 4) if isinstance(v, float) else v) for k, v in row.items()}), flush=True)
        if val_loss < best["val_loss"]:
            best = {"val_loss": val_loss, "epoch": epoch,
                    "state": {k: v.detach().clone() for k, v in model.state_dict().items()}}
    model.load_state_dict(best["state"])
    model.eval()
    state = {k: v.cpu() for k, v in model.state_dict().items()}
    params = {"mean": mean, "std": std,
              "w1": state["w1.weight"].numpy(), "b1": state["w1.bias"].numpy(),
              "w2": state["w2.weight"].numpy(), "b2": state["w2.bias"].numpy(),
              "w3": state["w3.weight"].numpy().reshape(-1), "b3": state["w3.bias"].numpy()}
    result = {"params": params, "state": state, "hidden": list(hidden), "mean": mean, "std": std,
              "history": history, "best_epoch": best["epoch"], "best_val_loss": best["val_loss"],
              "label_mean": label_mean, "constant_loss": constant, "device": str(device), "probe": probe}
    if preserve_state is not None:
        result["preserve"] = {
            "batches": int(preserve_state["batches"]),
            "active_cue_terms": int(preserve_state["active_cue_terms"]),
            "active_cue_rows": int(preserve_state["active_cue_rows"]),
            "per_cue_active_rows": dict(preserve_state["per_cue_active_rows"]),
            "active_cues_nonzero": int(sum(1 for v in preserve_state["per_cue_active_rows"].values() if v > 0)),
        }
    return result


def fit_stream(data_dirs, rows_per_game, hidden, epochs, lr, weight_decay, batch, seed, device,
               target_kind="outcome", margin_scale=20.0, val_every=10, stats_per_type=2, verbose=True,
         fixed_scale=None, fixed_clip=1e6,
               optimizer="adam", momentum=0.9, train_eval_chunks=1,
               dropout_first=0.0, dropout_second=0.0):
    """Trains V by streaming the chunk files: read one file, take its rows, update, throw it away.

    The dataset of a serious night does not fit in RAM (30 000 games with every decision is ~58 GB). Nothing about the
    value model needs all of it at once: the normalisation comes from a sample of files, the validation set is a
    HELD-OUT set of files (whole games, so no leakage), and an epoch is one pass over the remaining files in random
    order. Peak memory is one chunk plus the model.
    """
    rng = np.random.default_rng(seed)
    torch.manual_seed(int(seed))  # L1072: same-seed reproducibility for stream training too
    device = torch.device(device)
    by_type = {}
    for decision in decisions_of(data_dirs):
        by_type[decision] = list_chunks(data_dirs, decision)
    train_files, val_files = [], []
    for decision, files in by_type.items():
        for index, path in enumerate(files):
            (val_files if index % val_every == val_every - 1 else train_files).append((decision, path))
    if not train_files or not val_files:
        raise SystemExit(f"streaming needs several chunks per type: {len(train_files)} train / {len(val_files)} val files")

    def read_rows(path):
        schema, rows = read_decisions(path)
        if not len(rows):
            return None
        if rows_per_game:
            keep = cap_per_game(rows["game"].astype(np.uint64), rows_per_game, rng)
            rows = rows[keep]
            if not len(rows):
                return None
        return rows

    # ---- normalisation from a sample of files (cheap and stable: the values are bounded and ~90% zeros)
    total, sums, squares = 0, None, None
    for decision, files in by_type.items():
        for path in files[:stats_per_type]:
            rows = read_rows(path)
            if rows is None:
                continue
            x = rows["obs"].astype(np.float32)
            if sums is None:
                sums, squares = np.zeros(x.shape[1], np.float64), np.zeros(x.shape[1], np.float64)
            sums += x.sum(axis=0)
            squares += (x * x).sum(axis=0)
            total += len(x)
    if not total:
        raise SystemExit("no rows to compute the normalisation from")
    mean = (sums / total).astype(np.float32)
    std = np.sqrt(np.maximum(squares / total - (mean.astype(np.float64) ** 2), 0)).astype(np.float32)
    std[std < 1e-6] = 1.0

    model = ValueNet(sums.shape[0], list(hidden), mean, std,
                     dropout_first=dropout_first, dropout_second=dropout_second).to(device)
    opt = (torch.optim.SGD(model.parameters(), lr=lr, momentum=momentum) if optimizer == "sgd"
           else torch.optim.Adam(model.parameters(), lr=lr, weight_decay=weight_decay))
    regression = target_kind == "margin"
    loss_fn = nn.MSELoss() if regression else nn.BCEWithLogitsLoss()

    def to_target(rows):
        if regression:
            return torch.from_numpy(np.clip(rows["margin"] / margin_scale, -TARGET_CLIP, TARGET_CLIP).astype(np.float32)).to(device)
        return torch.from_numpy(rows["outcome"].astype(np.float32)).to(device)

    seen_files = train_files[-train_eval_chunks:] if train_eval_chunks > 0 else []

    def validate(files):
        model.eval()
        losses, logits, labels, margins = [], [], [], []
        with torch.no_grad():
            for _, path in files:
                rows = read_rows(path)
                if rows is None:
                    continue
                x = torch.from_numpy(rows["obs"].astype(np.float32)).to(device)
                out = model(x)
                y = to_target(rows)
                losses.append(float(loss_fn(out, y)) * len(rows))
                logits.append(out.float().cpu().numpy())
                labels.append(rows["outcome"].astype(np.float32))
                margins.append(rows["margin"].astype(np.float32))
                model.train()
        model.train()
        if not logits:
            return float("nan"), 0.0, 0.0, 0.0, None, None
        rows_seen = sum(len(l) for l in labels)
        scores = np.concatenate(logits)
        outcome = np.concatenate(labels)
        margin = np.concatenate(margins)
        return (sum(losses) / rows_seen, auc(scores, outcome), float(outcome.mean()),
                float(np.mean((scores - outcome) ** 2)) if not regression else float(np.mean((scores - margin / margin_scale) ** 2)),
                scores, outcome)

    history, best = [], {"val_loss": float("inf"), "epoch": 0, "state": None}
    label_mean = 0.0
    for epoch in range(1, epochs + 1):
        model.train()
        order = rng.permutation(len(train_files))
        running, seen, batches = 0.0, 0, 0
        for index in order:
            _, path = train_files[index]
            rows = read_rows(path)
            if rows is None:
                continue
            x_all = rows["obs"].astype(np.float32)
            y_all = to_target(rows)
            # Shuffle the rows of the chunk: they arrive grouped by game, and training on consecutive records of one game
            # is exactly how a model memorises that game (owner's warning, and the validation split by whole chunks would
            # show it as rising val loss - but no reason to create the problem).
            order = rng.permutation(len(x_all))
            x_all, y_all = x_all[order], y_all[order]
            for start in range(0, len(x_all), batch):
                x = torch.from_numpy(x_all[start:start + batch]).to(device)
                y = y_all[start:start + batch]
                if len(x) < 2:
                    continue
                loss = loss_fn(model(x), y)
                if not torch.isfinite(loss):
                    raise SystemExit(f"the value loss is {float(loss)} in epoch {epoch}: the training diverged")
                opt.zero_grad()
                loss.backward()
                nn.utils.clip_grad_norm_(model.parameters(), 5.0)
                opt.step()
                running += float(loss) * len(x)
                seen += len(x)
                batches += 1
        val_loss, val_auc, observed_mean, val_brier, _, _ = validate(val_files)
        label_mean = observed_mean
        row = {"epoch": epoch, "train_loss": running / max(seen, 1), "val_loss": val_loss, "auc": val_auc,
               "rows_seen": seen, "batches": batches}
        if seen_files:
            seen_loss, seen_auc, _, _, _, _ = validate(seen_files)
            row["seen_loss"] = seen_loss
            row["seen_auc"] = seen_auc
        history.append(row)
        if verbose:
            print(json.dumps({k: (round(v, 4) if isinstance(v, float) else v) for k, v in row.items()}), flush=True)
        if val_loss < best["val_loss"]:
            best = {"val_loss": val_loss, "epoch": epoch,
                    "state": {k: v.detach().clone() for k, v in model.state_dict().items()}}
    model.load_state_dict(best["state"])
    model.eval()
    state = {k: v.cpu() for k, v in model.state_dict().items()}
    params = {"mean": mean, "std": std,
              "w1": state["w1.weight"].numpy(), "b1": state["w1.bias"].numpy(),
              "w2": state["w2.weight"].numpy(), "b2": state["w2.bias"].numpy(),
              "w3": state["w3.weight"].numpy().reshape(-1), "b3": state["w3.bias"].numpy()}
    return {"params": params, "state": state, "hidden": list(hidden), "mean": mean, "std": std,
            "history": history, "best_epoch": best["epoch"], "best_val_loss": best["val_loss"],
            "label_mean": label_mean, "constant_loss": float("nan"), "device": str(device),
            "train_files": len(train_files), "val_files": len(val_files)}


def load_value_params(directory):
    """The exported value model (mean, std, w1, b1, w2, b2, w3, b3) as numpy arrays: the TD bootstrap reads its own kind.

    Accepts legacy and residual kinds; residual metadata and the exported score-column contract are validated.
    """
    import residual_common as rc
    meta = json.load(open(os.path.join(directory, "model.json"), encoding="utf-8"))
    if meta.get("kind") not in (rc.LEGACY_KIND, rc.KIND):
        raise SystemExit("%s: unsupported value model kind %r" % (directory, meta.get("kind")))
    rc.validate_residual_metadata(meta, require_kind=False)
    raw = np.fromfile(os.path.join(directory, "weights.bin"), dtype="<f4")
    obs, (h1, h2), clip = meta["obsSize"], meta["hidden"], float(meta["clip"])
    pos = 0

    def take(n):
        nonlocal pos
        chunk = raw[pos:pos + n]
        pos += n
        return chunk

    params = {"mean": take(obs), "std": take(obs), "w1": take(h1 * obs).reshape(h1, obs), "b1": take(h1),
              "w2": take(h2 * h1).reshape(h2, h1), "b2": take(h2), "w3": take(h2), "b3": take(1), "clip": clip}
    if pos != raw.size:
        raise SystemExit("%s: weights.bin size mismatch" % directory)
    if meta.get("kind") == rc.KIND:
        rc.validate_residual_params(meta, params)
        params["residual"] = dict(meta["residual"])
    params["kind"] = meta.get("kind")
    params["meta"] = meta
    return params

def _predict_raw(params, obs, batch=200_000, clip=CLIP):
    """Raw network output (no residual score addition), batched float32; the export/reference primitive."""
    mean, std = params["mean"], params["std"]
    result = np.empty(len(obs), dtype=np.float32)
    for s in range(0, len(obs), batch):
        z = (obs[s:s + batch].astype(np.float32) - mean) / std
        if clip > 0:
            z = np.clip(z, -clip, clip)
        h1 = np.maximum(z @ params["w1"].T + params["b1"], 0.0)
        h2 = np.maximum(h1 @ params["w2"].T + params["b2"], 0.0)
        raw = h2 @ params["w3"] + params["b3"][0]
        result[s:s + batch] = raw
    return result


def predict(params, obs, batch=200_000, squash=True, clip=CLIP, meta=None):
    """V of every row, batched, with the exported numpy parameters (no torch). `squash=False` keeps the raw output, which
    is what a margin model predicts. A residual model REQUIRES validated metadata and returns the exact absolute output
    (raw network + (own - opp) / marginScale); legacy models are bit/behavior-identical to the old path.
    """
    residual = params.get("kind") == "value_mlp_residual" or (meta is not None and meta.get("kind") == "value_mlp_residual")
    if residual:
        if meta is None:
            raise SystemExit("residual value model requires validated metadata; refusing raw scoring")
        import residual_common as rc
        rc.validate_residual_metadata(meta, require_kind=True)
        rc.validate_residual_params(meta, params)
        raw = _predict_raw(params, obs, batch=batch, clip=clip).astype(np.float64)
        o = np.asarray(obs, dtype=np.float64)
        r = meta["residual"]
        out = raw + (o[..., int(r["ownColumn"])] - o[..., int(r["oppColumn"])]) / float(r["marginScale"])
        if squash:
            out = 1.0 / (1.0 + np.exp(-out))
        return out
    mean, std = params["mean"], params["std"]
    result = np.empty(len(obs), dtype=np.float32)
    for s in range(0, len(obs), batch):
        z = (obs[s:s + batch].astype(np.float32) - mean) / std
        if clip > 0:
            z = np.clip(z, -clip, clip)
        h1 = np.maximum(z @ params["w1"].T + params["b1"], 0.0)
        h2 = np.maximum(h1 @ params["w2"].T + params["b2"], 0.0)
        raw = h2 @ params["w3"] + params["b3"][0]
        result[s:s + batch] = 1.0 / (1.0 + np.exp(-raw)) if squash else raw
    return result

def cap_per_game(games, k, rng):
    """Positions of at most k randomly chosen rows of every game (sorted, so a file is read forward)."""
    if not k:
        return np.arange(len(games))
    order = np.lexsort((rng.random(len(games)), games))
    g = games[order]
    first = np.r_[True, g[1:] != g[:-1]]
    group_start = np.maximum.accumulate(np.where(first, np.arange(len(g)), 0))
    return np.sort(order[(np.arange(len(g)) - group_start) < k])


def load_pool(data_dirs, rows_per_game, rng, val_fraction, keep_round=False, drop_columns=None,
              include_afterstates=False, score_columns=None, seat_filter=-1):
    """Reads every decision type, de-duplicates states, caps the rows of a game, splits by game.

    The value model sees only the observation, so the candidate layout (and with it the per-type schema hash) is
    irrelevant. The schema's observationLayout describes the observation first and the candidates after
    "; candidate=" -- that shared prefix is the identity of a value model.
    """
    obs, outcome, game, round_no, context, margin, step, seat = [], [], [], [], [], [], [], []
    obs_size, observation_layout = None, None
    seen_states = set()
    for decision in decisions_of(data_dirs):
        files = list_chunks(data_dirs, decision)
        for path in files:
            schema, rows = read_decisions(path)
            layout = schema["observationLayout"].split("; candidate=")[0]
            afterstate = decision == "AFTERSTATE"
            if afterstate and not include_afterstates:
                continue
            # AFTERSTATE rows are produced by the same encoder; only their layout TEXT is a placeholder ("one candidate,
            # no features"). They are the one exception to "one layout per pool": the identity of the pool is taken from
            # the decision chunks, and an afterstate chunk only has to agree on the width.
            if obs_size is None:
                obs_size = schema["obsSize"]
                if not afterstate:
                    observation_layout = layout
            elif schema["obsSize"] != obs_size:
                raise SystemExit(f"{path}: the observation width differs from the first chunk; mixed data is not supported")
            elif not afterstate:
                if observation_layout is None:
                    observation_layout = layout
                elif layout != observation_layout:
                    raise SystemExit(f"{path}: the observation layout differs from the first chunk; mixed data is not supported")
            if not len(rows):
                continue
            keys = rows["game"].astype(np.uint64) * np.uint64(1 << 16) + rows["step"].astype(np.uint64)
            fresh = np.array([k not in seen_states for k in keys.tolist()], dtype=bool)
            seen_states.update(keys[fresh].tolist())
            rows = rows[fresh]
            if not len(rows):
                continue
            # The cap is applied PER FILE, not after loading everything: a chunk holds whole games, so this is exact, and
            # it is the difference between a 23 GB pool and a pool that fits when the dataset has every decision of every
            # game. `rows_per_game=0` keeps everything.
            if rows_per_game:
                keep = cap_per_game(rows["game"].astype(np.uint64), rows_per_game, rng)
                rows = rows[keep]
                if not len(rows):
                    continue
            obs.append(rows["obs"].astype(np.float16))
            outcome.append(rows["outcome"].astype(np.float32))
            margin.append(rows["margin"].astype(np.float32))
            game.append(rows["game"].astype(np.uint64))
            context.append(rows["context"].astype(np.uint8))
            step.append(rows["step"].astype(np.uint16))
            seat.append(rows["seat"].astype(np.uint8))
            if keep_round:
                round_no.append(rows["round"].astype(np.uint16))
        if files:
            print(f"  {decision:22s} {len(files):4d} chunks", flush=True)
    if not obs:
        raise SystemExit(f"no decision chunks in {data_dirs}")
    obs = np.concatenate(obs)
    step = np.concatenate(step)
    seat = np.concatenate(seat)
    if drop_columns:
        # An A/B of one block of the representation on identical rows: the columns are zeroed, so their normalisation
        # becomes (0 - 0) / 1 and they carry no information.
        obs[:, drop_columns] = 0.0
    outcome = np.concatenate(outcome)
    margin = np.concatenate(margin)
    game = np.concatenate(game)
    context = np.concatenate(context)
    round_no = np.concatenate(round_no) if keep_round else np.zeros(len(obs), dtype=np.uint16)
    if rows_per_game:
        picked = cap_per_game(game, rows_per_game, rng)
    else:
        picked = np.arange(len(obs))
    if seat_filter is not None:
        seat_set = (list(seat_filter) if isinstance(seat_filter, (list, tuple, set, frozenset))
                    else ([seat_filter] if int(seat_filter) >= 0 else []))
        if seat_set:
            picked = picked[np.isin(seat[picked], [int(value) for value in seat_set])]
    obs, outcome, margin, game, context, round_no, step, seat = (obs[picked], outcome[picked], margin[picked],
                                                                 game[picked], context[picked], round_no[picked],
                                                                 step[picked], seat[picked])
    # Order by (game, step) so that every row knows the NEXT decision of the same game: the TD target needs the score
    # between the two and the value of the next state.
    order = np.lexsort((step, seat, game))
    obs, outcome, margin, game, context, round_no, step, seat = (
        obs[order], outcome[order], margin[order], game[order], context[order], round_no[order], step[order],
        seat[order])
    # A TD link may only join the NEXT decision of the SAME player, one step later. The score in the observation is the
    # decision maker's margin, so linking rows of different seats mixes two viewpoints (that bug produced a target that was
    # anti-correlated with the outcome, AUC 0.458, 2026-11-16), and linking a far-away row is not a one-step transition.
    next_row = np.full(len(obs), -1, dtype=np.int64)
    if len(obs) > 1:
        adjacent = (game[1:] == game[:-1]) & (seat[1:] == seat[:-1]) & (step[1:] == step[:-1] + 1)
        next_row[:-1][adjacent] = np.flatnonzero(adjacent) + 1
    score = None
    if score_columns:
        mine, other = score_columns
        score = (obs[:, mine].astype(np.float32) - obs[:, other].astype(np.float32))
    return {"obs": obs, "outcome": outcome, "margin": margin, "game": game, "context": context, "round": round_no,
            "step": step, "seat": seat, "next": next_row, "score": score,
            "validation": is_validation_game(game, val_fraction), "obsSize": obs_size,
            "observationHash": hashlib.sha256(observation_layout.encode("utf-8")).hexdigest()[:16],
            "observationLayout": observation_layout}


def load_packed(directory, rows_per_game, rng, val_fraction, drop_columns=None, score_columns=None,
                include_afterstates=False, with_breakdown=False, games_limit=0, seat_filter=-1,
                twin_columns=None, residual_score_columns=None):
    """The same pool as load_pool, read from a pack (ml/pack_dataset.py) instead of the raw chunks.

    Two costs dominated every earlier run and both are gone here: the raw files are 78% candidate blocks, which a value
    model never reads, and the cross-type duplicate set was rebuilt from 12 million keys on every start. The pack is one
    sequential pass over the corpus that keeps the observation and the labels (plus a de-duplication mask computed once),
    so a training run reads ~5 GB per epoch instead of ~120 GB per epoch.
    """
    # `directory` may be a comma-separated list of packs: REPLAY. Training only on the newest corpus is how a self-play
    # loop loses the styles it abandoned - the data that taught them is deleted, so nothing pulls the player back
    # (owner's objection, 2026-11-18: his NETWORK became narrower every iteration). Concatenating several packs of the same
    # encoder mixes the styles of the last few iterations into every batch.
    directories = [part.strip() for part in str(directory).split(",") if part.strip()]
    if not directories:
        raise SystemExit("no pack directory given")
    obs_size = None
    fields = ("outcome", "margin", "seat", "context", "round", "game", "step")
    arrays, sizes = [], []
    collected, keeps, breakdowns = {field: [] for field in fields}, [], []
    first_manifest = None
    for one in directories:
        manifest = json.load(open(os.path.join(one, "manifest.json"), encoding="utf-8"))
        if first_manifest is None:
            first_manifest = manifest
        if obs_size is None:
            obs_size = manifest["obsSize"]
        elif manifest["obsSize"] != obs_size:
            # a pack of another encoder cannot be concatenated with this one; say so instead of training on garbage
            raise SystemExit(f"{one}: observation size {manifest['obsSize']} against {obs_size} - repack it")
        types = [name for name in manifest["types"] if manifest["types"][name]["rows"] > 0
                 and (include_afterstates or name != "AFTERSTATE")
                 and (not TYPES_FILTER or name in TYPES_FILTER)]
        if not types:
            print(f"  {one}: empty, skipped", flush=True)
            continue
        for name in types:
            arrays.append(np.memmap(os.path.join(one, f"{name}.obs.f16"), dtype="<f2", mode="r",
                                    shape=(manifest["types"][name]["rows"], manifest["obsSize"])))
            sizes.append(manifest["types"][name]["rows"])
        for name in types:
            with np.load(os.path.join(one, f"{name}.lab.npz")) as labels:
                for field in fields:
                    collected[field].append(labels[field])
                keeps.append(labels["keep"])
                if with_breakdown:
                    if "breakdown" not in labels.files:
                        raise SystemExit(f"{one}/{name}: no score breakdown in the pack (repack it)")
                    breakdowns.append(labels["breakdown"])
    if not sizes:
        raise SystemExit(f"{directory}: every pack is empty")
    if len(directories) > 1:
        print(f"  replay over {len(directories)} packs: {int(sum(sizes))} rows", flush=True)
    total = int(sum(sizes))
    label = {field: np.concatenate(values) for field, values in collected.items()}
    keep = np.concatenate(keeps)
    index = np.flatnonzero(keep)  # global row numbers that survive de-duplication
    if (seat_filter is not None and not isinstance(seat_filter, (list, tuple, set, frozenset))
            and seat_filter >= 0):
        # One seat only: the player under training. The opponent's rows carry the opponent's continuation, and mixing
        # them shifts the label (measured 28/11 on the lineage corpus: -12 points).
        index = index[label["seat"][index] == seat_filter]
    elif seat_filter is not None and isinstance(seat_filter, (list, tuple, set, frozenset)):
        # A SET of seats: our agent alternates seats 0/1 between games, the opponent is seat 3, so "our rows" is {0, 1}.
        index = index[np.isin(label["seat"][index], [int(value) for value in seat_filter])]
    if games_limit:
        # A deterministic, NESTED subset: the first `games_limit` game ids in ascending order, so the 1 000-game run is a
        # strict subset of the 5 000-game run and the only thing that changes between the two volumes is the volume.
        wanted = nested_games_subset(label["game"], games_limit)
        index = index[np.isin(label["game"][index], wanted)]
    game = label["game"][index]
    if rows_per_game:
        picked = cap_per_game(game.astype(np.uint64), rows_per_game, rng)
        index = index[picked]
        game = game[picked]
    # Order by (game, seat, step) so that every row knows the NEXT decision of the same player: the TD target needs the
    # score between the two and the value of the next state.
    order = np.lexsort((label["step"][index], label["seat"][index], game))
    index = index[order]
    selected = {field: label[field][index] for field in fields}
    twin_from, twins = None, 0
    if twin_columns:
        # COUNTERFACTUAL TWINS (L630). Find the rows that carry the cue by reading only the cue columns, then repeat
        # each of them with the cue zeroed and the SAME label: "this position, but without the Austellar token". The
        # learner then cannot attribute the position's result to the token, which is what the selection effect was
        # doing (the games that took Austellar are the better games, L629). Same game id keeps the train/validation
        # split honest - a twin never crosses the split of its original.
        cue_hit = np.zeros(total, dtype=bool)
        offset = 0
        for array, size in zip(arrays, sizes):
            cue_hit[offset:offset + size] = np.asarray(array[:, twin_columns]).max(axis=1) > 0
            offset += size
        twin_index = index[cue_hit[index]]
        if twin_index.size:
            twin_from = len(index)
            twins = int(twin_index.size)
            index = np.concatenate([index, twin_index])
            selected = {field: label[field][index] for field in fields}
    obs = PackedObs(arrays, sizes, manifest["obsSize"], selection=index, drop_columns=drop_columns,
                    twin_from=twin_from, twin_columns=twin_columns if twins else None)

    game, seat, step = selected["game"], selected["seat"], selected["step"]
    next_row = np.full(len(index), -1, dtype=np.int64)
    if len(index) > 1:
        adjacent = (game[1:] == game[:-1]) & (seat[1:] == seat[:-1]) & (step[1:] == step[:-1] + 1)
        next_row[:-1][adjacent] = np.flatnonzero(adjacent) + 1

    score = None
    if score_columns:
        if residual_score_columns is not None:
            if len(residual_score_columns) != 2:
                raise SystemExit("residual_score_columns need exactly two columns")
            cols = [int(residual_score_columns[0]), int(residual_score_columns[1])]
            starts = np.r_[0, np.cumsum(sizes)].astype(np.int64)
            vals = np.empty((len(index), 2), dtype=np.float64)
            type_of = np.searchsorted(starts, index, side="right") - 1
            for t in np.unique(type_of):
                pos = np.flatnonzero(type_of == t)
                local = index[pos] - starts[t]
                vals[pos] = np.asarray(arrays[int(t)][local][:, cols], dtype=np.float64)
            score = vals[:, 0] - vals[:, 1]
        else:
            # Only two columns are needed for the TD score, and the pack is much larger than the pool: read them in
            # ascending row order (sequential for the disk) instead of gathering two columns out of every random row.
            mine, other = score_columns
            local_of = np.empty(total, dtype=np.int64)
            local_of[index] = np.arange(len(index))
            values = np.empty((len(index), 2), dtype=np.float32)
            ascending = np.argsort(index, kind="stable")
            block = 1 << 18
            for start in range(0, len(ascending), block):
                part = ascending[start:start + block]
                gathered = obs[local_of[index[part]]][:, [mine, other]]
                values[part] = gathered
            score = (values[:, 0] - values[:, 1]).astype(np.float32)

    self_score = None
    if with_breakdown:
        # The seat's own final score, summed from the game's seven channels: terraforming rating, forests, printed card
        # points, points on the resources of cards, milestones, awards, extra. It is the game's own arithmetic, and unlike
        # the outcome it has a gradient in games we lose: a card that prints two points adds two to this number always.
        table = np.concatenate(breakdowns, axis=0).astype(np.float32)[index]
        self_score = table.sum(axis=1)

    return {"self_score": self_score, "twins": twins,
            "obs": obs, "outcome": selected["outcome"].astype(np.float32),
            "margin": selected["margin"].astype(np.float32), "game": game, "context": selected["context"],
            "round": selected["round"], "step": step, "seat": seat, "next": next_row, "score": score,
            "validation": is_validation_game(game, val_fraction), "obsSize": obs_size,
            "observationHash": first_manifest["observationHash"], "totalRows": total}


def row_weights_for(game, seat, round_, train_mask, mode):
    """Per-row loss weights from TRAINING rows only (mean 1 over train; validation weights unused).

    `game` = 1/rows_in_game; `round` = 1/rows_in_(game,round); `round_seat` = 1/rows_in_(game,seat,round).
    Denominators are computed on the training rows only, never on validation rows.
    """
    if mode not in ("game", "round", "round_seat"):
        raise SystemExit("row_weights_for: unknown mode %r" % (mode,))
    idx = np.flatnonzero(train_mask)
    if len(idx) == 0:
        raise SystemExit("row_weights_for: no training rows")
    if mode == "game":
        _, inverse = np.unique(np.asarray(game[idx], dtype=np.uint64), return_inverse=True)
    elif mode == "round":
        keys = np.empty(len(idx), dtype=[("g", np.uint64), ("r", np.int32)])
        keys["g"] = np.asarray(game[idx], dtype=np.uint64)
        keys["r"] = np.asarray(round_[idx], dtype=np.int32)
        _, inverse = np.unique(keys, return_inverse=True)
    else:
        keys = np.empty(len(idx), dtype=[("g", np.uint64), ("s", np.int16), ("r", np.int32)])
        keys["g"] = np.asarray(game[idx], dtype=np.uint64)
        keys["s"] = np.asarray(seat[idx], dtype=np.int16)
        keys["r"] = np.asarray(round_[idx], dtype=np.int32)
        _, inverse = np.unique(keys, return_inverse=True)
    counts = np.bincount(inverse)
    per_row = 1.0 / counts[inverse].astype(np.float64)
    per_row = per_row * (len(per_row) / per_row.sum())
    weights = np.ones(len(game), dtype=np.float32)
    weights[idx] = per_row.astype(np.float32)
    train_weights = weights[idx]
    stats = {"mode": mode, "train_rows": int(len(idx)), "groups": int(len(counts)),
             "mean": float(train_weights.mean()), "min": float(train_weights.min()),
             "max": float(train_weights.max())}
    return weights, stats


def nested_games_subset(game_ids, limit):
    """The first `limit` game ids in ascending order, or None for no limit.

    A nested subset is what makes two volume runs comparable: the 1 000-game corpus is then a strict subset of the
    5 000-game one, so the only variable between them is the volume, not a different sample. Two packs with independently
    numbered games still yield a nested subset of the concatenation, which is all the comparison needs.
    """
    if not limit:
        return None
    return np.unique(game_ids)[:limit]


def dropped_columns(names_file, prefix):
    """Column indices to zero: the block can then be removed from the input without touching the data on disk.

    `prefix` may be a comma-separated list of prefixes, so one run can drop several blocks (the ablation may nominate more
    than one: ml/critic_ablation.py)."""
    names = json.load(open(names_file, encoding="utf-8"))
    prefixes = [p for p in str(prefix).split(",") if p]
    if not prefixes:
        return []
    return [i for i, name in enumerate(names) if any(name.startswith(p) for p in prefixes)]


def hand_mask_columns(names, include_summary=False):
    """The TRUE hand-identity mask (Review 46): both copies of the 268 card-presence bits.

    The 2026-12a observation carries the acting seat's hand identity TWICE: the V2 encoder's `hand:<Card>_hand` bits at
    421..688 and the appended `cards:in_my_hand_<Card>` bits at 729..996. They are the same 268 card classes in a
    different order. `--drop-prefix cards:in_my_hand_` dropped only the appended copy, leaving the V2 copy alive in every
    deployed critic. `include_summary=True` (for the diagnostic `--drop-hand-all`) also drops the 20 `hand:` summary
    columns at 1236..1255 (own-vs-public view parity).
    """
    v2 = [i for i, n in enumerate(names) if n.startswith("hand:") and n.endswith("_hand")]
    app = [i for i, n in enumerate(names) if n.startswith("cards:in_my_hand_")]
    summary = [i for i, n in enumerate(names) if n.startswith("hand:") and not n.endswith("_hand")]
    if len(v2) != 268 or v2 != list(range(421, 689)):
        raise SystemExit("true hand mask: V2 hand identity columns are not the contiguous 268 at 421..688 (got %d)"
                         % len(v2))
    if len(app) != 268 or app != list(range(729, 997)):
        raise SystemExit("true hand mask: appended cards:in_my_hand_ columns are not the contiguous 268 at 729..996 (got %d)"
                         % len(app))
    if len(summary) != 20 or summary != list(range(1236, 1256)):
        raise SystemExit("true hand mask: hand summary columns are not the 20 at 1236..1255 (got %d)" % len(summary))
    v2_suffix = [names[i][len("hand:"):-len("_hand")] for i in v2]
    app_suffix = [names[i][len("cards:in_my_hand_"):] for i in app]
    if len(set(v2_suffix)) != 268 or set(v2_suffix) != set(app_suffix):
        raise SystemExit("true hand mask: V2 hand:<Card>_hand and appended cards:in_my_hand_<Card> "
                         "suffix sets differ or are not unique")
    cols = sorted(v2 + app + (summary if include_summary else []))
    return cols


def assert_hand_identity_rows(a_bits, b_bits, order, where):
    """Verify two raw bit blocks are the same binary card-presence set after suffix mapping (raises on any mismatch)."""
    a = np.asarray(a_bits)
    b = np.asarray(b_bits)
    if not np.all((a == 0.0) | (a == 1.0)) or not np.all((b == 0.0) | (b == 1.0)):
        raise SystemExit("true hand mask: hand identity columns are not binary in %s" % where)
    a_bool = a > 0.5
    b_bool = b > 0.5
    if not np.array_equal(a_bool, b_bool[:, order]):
        raise SystemExit("true hand mask: V2 and appended hand identity sets differ after suffix mapping in %s"
                         % where)
    if not np.array_equal(a_bool.sum(axis=1), b_bool.sum(axis=1)):
        raise SystemExit("true hand mask: hand identity row sums differ in %s" % where)
    return int(len(a))


def verify_hand_identity_duplicates(packed, names, sample_per_type=2000, verbose=True):
    """Assert on raw packed rows that the two hand-identity blocks are the same presence set in different order.

    Must run BEFORE `load_packed(..., drop_columns=...)` zeroes columns (after zeroing the test is vacuous). Compares by
    card suffix, not raw column index: raw column equality is only ~0.89-0.94 because the card orders differ.
    """
    import ares_data  # local: only the packed path needs the reader
    v2 = [i for i, n in enumerate(names) if n.startswith("hand:") and n.endswith("_hand")]
    app = [i for i, n in enumerate(names) if n.startswith("cards:in_my_hand_")]
    v2_suffix = [names[i][len("hand:"):-len("_hand")] for i in v2]
    app_suffix = [names[i][len("cards:in_my_hand_"):] for i in app]
    pos = {suffix: j for j, suffix in enumerate(app_suffix)}
    order = [pos[suffix] for suffix in v2_suffix]
    manifest = ares_data.open_pack(packed)
    checked = 0
    for t in sorted(manifest["types"].keys()):
        d = ares_data.open_packed_type(packed, t, manifest)
        idx = np.flatnonzero(np.asarray(d["keep"], dtype=bool))[:sample_per_type]
        if len(idx) == 0:
            continue
        rows = d["obs"].take(idx)
        if not np.isfinite(rows).all():
            raise SystemExit("true hand mask: non-finite observation in %s" % t)
        checked += assert_hand_identity_rows(rows[:, v2], rows[:, app], order, t)
    if checked < 268:
        raise SystemExit("true hand mask: only %d rows checked for identity duplicates" % checked)
    if verbose:
        print("  true hand mask: %d raw rows checked; V2 hand:*_hand and appended cards:in_my_hand_ are the same "
              "268 card-presence set (suffix-mapped equality 100%%)" % checked, flush=True)
    return checked



def numpy_forward_absolute(meta, params, clip, obs):
    """Absolute output: raw numpy forward + exact residual score difference for value_mlp_residual."""
    import residual_common as rc
    if not isinstance(meta, dict) or meta.get("kind") not in (rc.LEGACY_KIND, rc.KIND):
        raise SystemExit("numpy_forward_absolute needs validated model metadata kind")
    rc.validate_residual_metadata(meta, require_kind=False)
    raw = numpy_forward(params, clip, obs)
    if meta.get("kind") == rc.KIND:
        rc.validate_residual_params(meta, params)
        r = meta["residual"]
        o = np.asarray(obs, dtype=np.float64)
        if o.shape[-1] != rc.OBS_SIZE:
            raise SystemExit("numpy_forward_absolute observation width mismatch")
        raw = np.asarray(raw, dtype=np.float64) + (o[..., int(r["ownColumn"])] - o[..., int(r["oppColumn"])]) / float(r["marginScale"])
    return raw


def validate_residual_args(args):
    import residual_common as rc
    mapping = rc.CANONICAL_TRAINING
    if args.packed not in mapping:
        raise SystemExit("--residual-score locks --packed to one of the three canonical pack strings")
    expected = mapping[args.packed]
    if args.out != expected["out"]:
        raise SystemExit("--residual-score maps %s to %s, got %s" % (args.packed, expected["out"], args.out))
    if os.path.exists(args.out):
        raise SystemExit("--residual-score refuses existing --out: %s" % args.out)
    if args.data != "" or args.stream or args.types.strip() != "" or args.token_twins \
            or args.td_bootstrap.strip() != "" or args.td_steps != 1 or args.include_afterstates \
            or args.balance_outcome or args.train_columns.strip() != "" or args.init_from != "" \
            or args.cue_twins or args.cue_preserve_a2 or args.cue_twin_weight != 0.0 \
            or args.cue_preserve_weight != 0.0 or args.drop_hand_identity or args.drop_hand_all \
            or args.drop_unprefixed or args.scale_vector != "" or args.no_shuffle \
            or args.weight_by != "off" or args.seats.strip() != "" or args.seat != -1 \
            or args.games_limit != 0 or args.rows_per_game != 0:
        raise SystemExit("--residual-score refuses conflicting flags/defaults")
    if args.names != "D:/ares/tmp/names_2026-12a.json":
        raise SystemExit("--residual-score locks --names D:/ares/tmp/names_2026-12a.json")
    if not os.path.exists(args.names):
        raise SystemExit("--residual-score names missing")
    names = json.load(open(args.names, encoding="utf-8"))
    if not isinstance(names, list) or len(names) != 1282 \
            or names[727] != "score:my_winning_points" or names[728] != "score:opponent_winning_points":
        raise SystemExit("--residual-score names[727/728] mismatch")
    locked = {
        "target": "margin", "target_clip": 3.0, "margin_scale": 20.0, "hidden": "512,256",
        "scale": "max99", "clip": 40.0, "epochs": 4, "batch": 4096, "lr": 1e-3,
        "weight_decay": 1e-3, "val_fraction": 0.1, "seed": 1, "optimizer": "adam",
        "momentum": 0.9, "stats": "random", "train_eval_games": 0, "train_eval_rows": 0,
        "batch_probe": 0, "steps": 0, "val_every": 10, "pool_ram_gb": 8.0, "score_scale": 30.0,
        "drop_prefix": "cards:in_my_hand_", "dropout_first": 0.0, "dropout_second": 0.0,
    }
    for k, want in locked.items():
        got = getattr(args, k)
        if isinstance(want, float):
            ok = abs(float(got) - want) <= 1e-12
        else:
            ok = got == want
        if not ok:
            raise SystemExit("--residual-score locks --%s=%r, got %r" % (k.replace("_", "-"), want, got))
    if args.device not in ("auto", "cpu", "cuda"):
        raise SystemExit("--residual-score device must be auto/cpu/cuda")
    hand_drop = dropped_columns(args.names, args.drop_prefix)
    if len(hand_drop) != 268 or len(set(hand_drop)) != 268 or 727 in hand_drop or 728 in hand_drop:
        raise SystemExit("--residual-score drop-prefix mask must be 268 non-score columns")
    drop_all = sorted(set(hand_drop) | {727, 728})
    if len(drop_all) != 270:
        raise SystemExit("--residual-score drop_all must be 270")
    return expected, names, drop_all


def disabled_cue_twins_object(args, train_count, val_count):
    limit = float(TARGET_CLIP) * float(args.margin_scale)
    delta_formula = ("own=(clip(m+1,-%g,%g)-clip(m,-%g,%g))/%g; "
                     "op=(clip(m-1,-%g,%g)-clip(m,-%g,%g))/%g"
                     % (limit, limit, limit, limit, float(args.margin_scale),
                        limit, limit, limit, limit, float(args.margin_scale)))
    return {
        "enabled": False, "mode": "clip_aware_paired_score_vp_consistency",
        "target_policy": "per_row_clipped_target_derivative", "own_column": 727, "op_column": 728,
        "delta_obs": 1.0, "margin_scale": float(args.margin_scale),
        "target_clip": float(TARGET_CLIP), "clip_bounds_margin": limit,
        "delta_formula": delta_formula, "delta_scaled_linear_own": 0.05,
        "delta_scaled_linear_op": -0.05, "weight": 0.0, "train_rows": int(train_count),
        "val_rows": int(val_count), "saturated_abs_margin_ge": limit,
        "saturated_train_rows": 0, "saturated_train_fraction": 0.0,
        "nonlinear_target_train_rows": 0, "nonlinear_target_train_fraction": 0.0,
    }


def run_residual_training(args):
    import residual_common as rc
    expected, names, drop_all = validate_residual_args(args)
    global TARGET_CLIP
    TARGET_CLIP = args.target_clip
    started = time.time()
    os.makedirs(args.out, exist_ok=True)
    rng = np.random.default_rng(args.seed)
    hidden = [int(x) for x in args.hidden.split(",")]
    device = (torch.device("cuda" if torch.cuda.is_available() else "cpu")
              if args.device == "auto" else torch.device(args.device))
    print("device %s, reading %s" % (device, args.packed), flush=True)
    pool = load_packed(args.packed, 0, rng, args.val_fraction, drop_columns=drop_all,
                       score_columns=(rc.OWN_COL, rc.OP_COL), include_afterstates=False,
                       with_breakdown=False, games_limit=0, seat_filter=-1, twin_columns=None,
                       residual_score_columns=(rc.OWN_COL, rc.OP_COL))
    raw_source = pool["obs"]
    if args.pool_ram_gb:
        mb = len(pool["obs"]) * pool["obsSize"] * 2 / 2 ** 20
        if mb <= args.pool_ram_gb * 1024:
            pool["obs"] = raw_source.to_ram()
    split = pool["validation"]
    train_mask = ~split
    for key in ("rows_train", "rows_val", "games"):
        want = expected[key]
        got = int(train_mask.sum()) if key == "rows_train" else (
            int(split.sum()) if key == "rows_val" else int(len(np.unique(pool["game"]))))
        if got != want:
            raise SystemExit("residual rows/games mismatch %s: %d != %d" % (key, got, want))
    if pool["score"] is None or len(pool["score"]) != len(pool["margin"]):
        raise SystemExit("residual raw score_diff missing/aligned")
    score_all = pool["score"].astype(np.float64)
    margin_all = pool["margin"].astype(np.float64)
    R_raw = margin_all - score_all
    target = np.clip(R_raw / float(args.margin_scale), -float(TARGET_CLIP), float(TARGET_CLIP)).astype(np.float32)
    target_res_all = np.clip(R_raw / float(args.margin_scale), -float(TARGET_CLIP), float(TARGET_CLIP))
    train_idx = np.flatnonzero(train_mask)
    val_idx = np.flatnonzero(split)
    stats_idx = np.random.default_rng(args.seed + 11).choice(train_idx, size=min(200_000, len(train_idx)),
                                                             replace=False)
    fitted = fit_value(pool["obs"], pool["outcome"], hidden=hidden, epochs=args.epochs, lr=args.lr,
                       weight_decay=args.weight_decay, batch=args.batch, seed=args.seed, device=device,
                       steps=args.steps,
                       train_idx=train_idx, val_idx=val_idx, target=target, target_kind="margin",
                       stats_idx=stats_idx, clip=args.clip, scale=args.scale, optimizer=args.optimizer,
                       momentum=args.momentum, game=pool["game"], batch_probe=args.batch_probe,
                       train_eval_rows=args.train_eval_rows, train_eval_games=args.train_eval_games,
                       shuffle=True, dropout_first=args.dropout_first, dropout_second=args.dropout_second,
                       init_from=None, train_columns=None, sample_weights=None, cue_twin=None,
                       cue_preserve=None)
    params = mask_features(fitted["params"], drop_all)
    history = fitted["history"]
    if len(history) != 4:
        raise SystemExit("residual history must have 4 rows")
    for row in history:
        if tuple(row.keys()) != rc.HISTORY_KEYS:
            raise SystemExit("residual history row keys mismatch: %s" % list(row.keys()))
    # residual and absolute validation metrics
    val_obs = pool["obs"][split]
    pred_res = _predict_raw(params, val_obs, clip=args.clip).astype(np.float64)
    score_val = score_all[split]
    target_res_val = target_res_all[split]
    abs_pred = pred_res + score_val / float(args.margin_scale)
    y_abs = np.clip(pool["margin"][split].astype(np.float64) / float(args.margin_scale),
                    -float(TARGET_CLIP), float(TARGET_CLIP))
    y_val = pool["outcome"][split]
    val_mse = float(np.mean((abs_pred - y_abs) ** 2))
    val_var = float(np.var(y_abs))
    val_r2 = round(1.0 - val_mse / val_var, 4) if val_var > 0 else 0.0
    res_mse = float(np.mean((pred_res - target_res_val) ** 2))
    res_var = float(np.var(target_res_val))
    residual_val_r2 = round(1.0 - res_mse / res_var, 4) if res_var > 0 else 0.0
    absolute_val_r2 = val_r2
    if not (np.isfinite(abs_pred).all() and np.isfinite(pred_res).all()):
        raise SystemExit("non-finite residual predictions")
    auc_val = auc(abs_pred, y_val)
    # reference raw rows pre-mask
    sample = np.unique(np.linspace(0, len(val_obs) - 1, min(8, len(val_obs))).astype(int))
    sample_pool_pos = val_idx[sample]
    raw_obs = np.asarray(raw_source._gather_global(raw_source.selection[sample_pool_pos]), dtype=np.float32)
    raw_score = raw_obs[:, rc.OWN_COL].astype(np.float64) - raw_obs[:, rc.OP_COL].astype(np.float64)
    if not np.allclose(raw_score, score_all[sample_pool_pos], atol=1e-6, rtol=0):
        raise SystemExit("residual raw reference score_diff misaligned")
    if not np.any(raw_score != 0.0):
        raise SystemExit("residual reference sampled rows have zero score differences")
    ref_raw = _predict_raw(params, raw_obs, clip=args.clip).astype(np.float64)
    ref_logits = ref_raw + raw_score / float(args.margin_scale)
    reference = {"inputs": raw_obs.astype(np.float32).tolist(), "logits": ref_logits.tolist()}
    meta_extra = {"residual": {"ownColumn": 727, "oppColumn": 728, "marginScale": 20.0}}
    meta = export_value(args.out, pool["observationHash"], pool["obsSize"], hidden, args.clip, params,
                        reference, kind=rc.KIND, extra_meta=meta_extra)
    rc.validate_residual_params(meta, params)
    rc.validate_reference_absolute(args.out, meta, params)
    worst = 0.0
    for row, lg in zip(raw_obs.astype(np.float64), ref_logits):
        worst = max(worst, abs(float(numpy_forward_absolute(meta, params, args.clip, row)) - float(lg)))
    if worst > 5e-3:
        raise SystemExit("residual export forward mismatch %.3g" % worst)
    # mask / invariance check
    masked_gain = 0.0
    probe = raw_obs[0].astype(np.float64)
    base = float(numpy_forward(params, args.clip, probe))
    for col in drop_all:
        one = probe.copy(); one[col] = 1.0
        masked_gain = max(masked_gain, abs(base - float(numpy_forward(params, args.clip, one))))
    if masked_gain > 1e-6:
        raise SystemExit("residual masked_gain %.3g > 1e-6" % masked_gain)
    if np.any(params["w1"][:, 727] != 0) or np.any(params["w1"][:, 728] != 0) \
            or params["mean"][727] != 0 or params["mean"][728] != 0 \
            or params["std"][727] != 1 or params["std"][728] != 1:
        raise SystemExit("residual exported score column weights/mean/std contract violated")
    # residual_score statistics
    def ms(arr):
        return round(float(np.mean(arr)), 6), round(float(np.std(arr, ddof=0)), 6)
    td_m, td_s = ms(score_all[train_mask])
    vd_m, vd_s = ms(score_val)
    ad_m, ad_s = ms(score_all)
    tt_m, tt_s = ms(target_res_all[train_mask])
    vt_m, vt_s = ms(target_res_val)
    at_m, at_s = ms(target_res_all)
    sat_res_all = np.abs(R_raw) >= 60.0
    sat_res_train = sat_res_all[train_mask]
    sat_res_val = sat_res_all[split]
    sat_abs_all = np.abs(margin_all) >= 60.0
    train_count, val_count, all_count = int(train_mask.sum()), int(split.sum()), len(margin_all)
    residual_obj = {
        "enabled": True, "mode": "exact_additive_score_difference", "own_column": 727,
        "opp_column": 728, "own_name": "score:my_winning_points",
        "opp_name": "score:opponent_winning_points", "score_scale": 1.0, "margin_scale": 20.0,
        "target_clip": 3.0,
        "target_policy": "clip((final_margin - (own_points - opp_points))/20, -3, 3)",
        "inference_policy": "raw_network_logit + (own_points - opp_points) / 20",
        "score_columns_masked_in_network": True, "hand_prefix_dropped": 268,
        "residual_score_columns_dropped": 2, "dropped_columns_total": 270,
        "network_weights_on_score_columns_zero": True,
        "train_rows": train_count, "val_rows": val_count, "all_rows": all_count,
        "train_score_diff_mean": td_m, "train_score_diff_sd": td_s,
        "val_score_diff_mean": vd_m, "val_score_diff_sd": vd_s,
        "all_score_diff_mean": ad_m, "all_score_diff_sd": ad_s,
        "train_residual_target_mean": tt_m, "train_residual_target_sd": tt_s,
        "val_residual_target_mean": vt_m, "val_residual_target_sd": vt_s,
        "all_residual_target_mean": at_m, "all_residual_target_sd": at_s,
        "train_residual_saturated_rows": int(sat_res_train.sum()),
        "train_residual_saturated_fraction": round(float(sat_res_train.mean()), 6),
        "val_residual_saturated_rows": int(sat_res_val.sum()),
        "val_residual_saturated_fraction": round(float(sat_res_val.mean()), 6),
        "all_residual_saturated_rows": int(sat_res_all.sum()),
        "all_residual_saturated_fraction": round(float(sat_res_all.mean()), 6),
        "all_abs_margin_saturated_rows": int(sat_abs_all.sum()),
        "all_abs_margin_saturated_fraction": round(float(sat_abs_all.mean()), 6),
        "residual_val_r2": residual_val_r2, "absolute_val_r2": absolute_val_r2,
    }
    if tuple(residual_obj.keys()) != rc.RESIDUAL_SCORE_KEYS:
        raise SystemExit("internal residual_score key order mismatch")
    # calibration from absolute predictions
    calibration = []
    val_round = pool["round"][split]
    val_context = pool["context"][split]
    for lo, hi in ((1, 4), (5, 8), (9, 12), (13, 16), (17, 99)):
        grp = (val_round >= lo) & (val_round <= hi)
        if int(grp.sum()) < 50:
            continue
        calibration.append({"rounds": f"{lo}-{hi}", "rows": int(grp.sum()),
                            "predicted": round(float(abs_pred[grp].mean()), 4),
                            "observed": round(float(y_abs[grp].mean()), 4)})
    for ctx in sorted(set(val_context.tolist())):
        grp = val_context == ctx
        calibration.append({"context": int(ctx), "rows": int(grp.sum()),
                            "predicted": round(float(abs_pred[grp].mean()), 4),
                            "observed": round(float(y_abs[grp].mean()), 4)})
    cfg = dict(rc.EXPECTED_CONFIG)
    cfg["hidden"] = hidden
    metrics = {
        "rows_train": train_count, "rows_val": val_count, "target": args.target,
        "games": int(len(np.unique(pool["game"]))), "label_mean": round(float(target_res_all[train_mask].mean()), 4),
        "config": {k: cfg[k] for k in rc.CONFIG_KEYS},
        "constant_val_loss": round(float(np.var(target_res_val)), 4),
        "best_epoch": int(fitted["best_epoch"]), "best_val_loss": round(float(fitted["best_val_loss"]), 4),
        "val_r2": val_r2, "auc": round(float(auc_val), 4), "brier": None,
        "export_check": worst, "calibration": calibration, "rows_per_game_cap": 0,
        "batch_probe": [], "data": expected["data"], "observation_hash": pool["observationHash"],
        "dropped_columns": len(drop_all), "masked_gain": masked_gain, "token_twins": 0,
        "drop_hand_identity": False, "drop_hand_all": False, "weight_by": "off", "weight_stats": None,
        "device": fitted.get("device", str(device)), "seconds": round(time.time() - started, 1),
        "weightsSha256": meta["weightsSha256"],
        "cue_twins": disabled_cue_twins_object(args, train_count, val_count),
        "residual_score": residual_obj, "residual_val_r2": residual_val_r2,
        "absolute_val_r2": absolute_val_r2,
    }
    if tuple(metrics.keys()) != rc.TOP_LEVEL_METRICS_KEYS:
        raise SystemExit("internal residual metrics key order mismatch")
    if fitted["best_epoch"] < 1 or fitted["best_epoch"] > 4:
        raise SystemExit("residual best_epoch invalid")
    rc.validate_metrics_doc(metrics, history, meta, expected)
    torch.save({"model": fitted["state"], "observation_hash": pool["observationHash"],
                "hidden": hidden, "epoch": fitted["best_epoch"], "target": args.target,
                "residual_score": True}, os.path.join(args.out, "model.pt"))
    with open(os.path.join(args.out, "train_metrics.json"), "w", encoding="utf-8") as fh:
        json.dump(metrics, fh, indent=1)
    with open(os.path.join(args.out, "history.json"), "w", encoding="utf-8") as fh:
        json.dump(history, fh, indent=1)
    peak_mb = 0.0
    try:
        if device.type == "cuda" and torch.cuda.is_available():
            peak_mb = float(torch.cuda.max_memory_allocated()) / (1024.0 * 1024.0)
    except Exception:
        pass
    elapsed = time.time() - started
    print("[RESIDUAL] rows_train=%d rows_val=%d dropped=%d score_diff_mean=%.6f score_diff_sd=%.6f "
          "target_mean=%.6f target_sd=%.6f best_epoch=%d residual_val_r2=%.4f absolute_val_r2=%.4f "
          "seconds=%.1f peak_memory_mb=%.1f"
          % (train_count, val_count, len(drop_all), ad_m, ad_s, at_m, at_s, int(fitted["best_epoch"]),
             residual_val_r2, absolute_val_r2, elapsed, peak_mb), flush=True)
    print("VAL mse %.4f (constant %.4f) R2 %s auc %s epoch %d"
          % (float(fitted["best_val_loss"]), float(np.var(target_res_val)),
             val_r2, metrics["auc"], int(fitted["best_epoch"])), flush=True)
    return 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", default="", help="comma-separated directories with *.NNNNNN.ares chunks")
    parser.add_argument("--pool-ram-gb", type=float, default=8.0,
                        help="with --packed: read the selected pool into RAM once (one sequential pass) as long as it is "
                             "at most this large; every epoch then runs from memory. 0 keeps the lazy memmap view")
    parser.add_argument("--packed", default="",
                        help="a directory made by ml/pack_dataset.py: the observation-only pack. Reads ~5 GB "
                             "per epoch instead of the whole corpus, which is what the disk bottleneck was")
    parser.add_argument("--out", required=True)
    parser.add_argument("--epochs", type=int, default=4,
                        help="the DEPLOYED recipe: the champion's value members trained for 4 epochs at batch 4096 with "
                             "weight_decay 1e-3 (L669). A default of 6 epochs at batch 64 with 1e-5 read as a corpus verdict "
                             "for two days")
    parser.add_argument("--steps", type=int, default=0, help="batches between two validations (0 = one pass)")
    parser.add_argument("--train-columns", default="",
                        help="comma-separated observation-column PREFIXES to train (with --init-from): every other weight is "
                             "projected back after each step, so the model keeps the source's function and learns only the declared "
                             "columns - the minimal intervention for a new channel (L677/L679)")
    parser.add_argument("--init-from", default="",
                        help="warm-start from an exported value model (model.json + weights.bin): its input transform and every "
                             "weight are loaded and then trained. The shortest honest path to a BUILDER-aware member (L674): the "
                             "padded champion already carries the four new columns at weight 0")
    parser.add_argument("--hidden", default="512,256",
                        help="hidden layers. The default is the DEPLOYED shape: the champion's value members are [512,256] and "
                             "every 1260 member in the record was trained on the old default [256,128] - a quarter of the "
                             "parameters - which then read as a corpus verdict (L665/L666). A member is not comparable with the "
                             "champion unless its width is declared")
    parser.add_argument("--lr", type=float, default=1e-3)
    parser.add_argument("--weight-decay", type=float, default=1e-3,
                        help="the DEPLOYED recipe (L669): the champion's members used 1e-3. At 1e-5 the same corpus reads "
                             "0.5762 on a foreign pack instead of 0.6367 and 0.5619 in distribution instead of 0.6257")
    parser.add_argument("--batch", type=int, default=DEFAULT_BATCH)
    parser.add_argument("--optimizer", choices=("adam", "sgd"), default="adam",
                        help="the owner's optimiser was SGD 0.01 + momentum 0.9; ours was always Adam, so a batch-size "
                             "comparison made with Adam is not the recipe he measured")
    parser.add_argument("--momentum", type=float, default=0.9)
    parser.add_argument("--batch-probe", type=int, default=0,
                        help="record the loss, label mean, distinct games and AUC of the first K batches of epoch 1: the "
                             "batch-to-batch swing is how a broken shuffle shows itself")
    parser.add_argument("--balance-outcome", action="store_true",
                        help="keep the same number of GAMES where our seat won and lost (the owner's mix, 23/11; the "
                             "unbalanced vs-NETWORK corpus was 70 percent losses and taught 'my positions lose')")
    parser.add_argument("--train-eval-games", type=int, default=200,
                        help="a RANDOM sample of this many TRAIN games evaluated as 'seen' at every epoch (the owner's "
                             "challenge 23/11: the corpus tail is ~11 games, not a sample); 0 = off")
    parser.add_argument("--train-eval-rows", type=int, default=0,
                        help="also evaluate the last N TRAIN rows (the corpus end) for comparison with the random sample")
    parser.add_argument("--dropout-first", type=float, default=0.0,
                        help="dropout after the first hidden layer (the owner's NETWORK used 0.5 on a same-width input)")
    parser.add_argument("--dropout-second", type=float, default=0.0,
                        help="dropout after the second hidden layer (the owner's NETWORK used 0.2)")
    parser.add_argument("--no-shuffle", action="store_true",
                        help="iterate the rows in order instead of permuting them (a diagnostic: rows of one game then sit "
                             "together in every batch, which is what the probe is meant to catch)")
    parser.add_argument("--rows-per-game", type=int, default=0,
                        help="at most this many states of one game (0 = all). The owner's rule (23/11): no per-game cuts, "
                             "even for the critics")
    parser.add_argument("--games-limit", type=int, default=0,
                        help="keep only the first N game ids (ascending), a NESTED subset: the 1 000-game run is a strict "
                             "subset of the 5 000-game run, so the only variable between two volumes is the volume")
    parser.add_argument("--seats", default="",
                        help="comma-separated seat numbers to keep, e.g. `0,1`: OUR rows in a world whose opponent is seat 3. "
                             "The agent alternates seats 0/1 between games, so `--seat 0` silently halves our data; a caller "
                             "corpus trained with the default (every seat) put the opponent's own decisions into the critic "
                             "(review 10, 07/12)")
    parser.add_argument("--seat", type=int, default=-1,
                        help="keep only the rows of one seat (-1 = both). A league corpus records both players; the "
                             "critic of the player under training must be read from the player's own seat only, or the "
                             "label mixes two continuations (measured 28/11: the mixed lineage corpus cost 12 points)")
    parser.add_argument("--val-fraction", type=float, default=0.1)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--stats", choices=("random", "head"), default="random",
                        help="where the mean/std of the observation come from: `head` = the first 200k rows of the pool, "
                             "which is the opening of the first games (that block is nearly empty there, so a hand block "
                             "enters the first layer unnormalised); `random` = a uniform sample of the training rows")
    parser.add_argument("--device", default="auto")
    parser.add_argument("--td-steps", type=int, default=1,
                        help="how many decision steps the TD target spans (1 = one step, then the bootstrap value). "
                             "A curriculum 1 -> 3 -> 8 -> 32 mixes more of the terminal outcome in and carries the early-game "
                             "engine value backwards faster, which is the point: in the first rounds the score does not move, "
                             "so only the bootstrap can tell a good engine from a bad one")
    parser.add_argument("--td-bootstrap", default="",
                        help="an exported margin model: its V of the NEXT decision state bootstraps the target, "
                             "V(s_t) <- (M(s_t+1) - M(s_t)) + V(s_t+1), with the final margin at the end of a game. "
                             "The game's score is visible at every state, so this is TD on an exact intermediate reward - "
                             "the standard answer to a single terminal label (TD-Gammon), and it makes the target far less "
                             "noisy than regressing a state onto the distant final outcome")
    parser.add_argument("--weight-by", choices=("off", "game", "round", "round_seat"), default="off",
                        help="per-example loss weights from TRAINING rows only: `game` = 1/rows_in_game, `round` = "
                             "1/rows_in_(game,round), `round_seat` = 1/rows_in_(game,seat,round), each normalised to mean 1 "
                             "over the training rows; validation stays unweighted; packed path only")
    parser.add_argument("--drop-unprefixed", action="store_true",
                        help="zero every observation column without a 'name:' prefix - the 417 legacy V2 table values. "
                             "A/B of the block the network inherited from the old encoder against the newer named blocks")
    parser.add_argument("--include-afterstates", action="store_true",
                        help="also train on AFTERSTATE rows: they carry the same encoder observation but a placeholder "
                             "layout string (they are the states the one-ply search actually reads, so they are what the "
                             "critic is deployed on)")
    parser.add_argument("--token-twins", action="store_true",
                        help="repeat every row that carries the Austellar token with the token zeroed and the same label "
                             "(a counterfactual twin; removes the selection weight, L630). Needs --names.")
    parser.add_argument("--cue-twins", action="store_true",
                        help="round 26 paired score-twin consistency regularizer (requires the locked cue-twin flags)")
    parser.add_argument("--cue-twin-weight", type=float, default=0.0,
                        help="weight of the clip-aware score-twin consistency term (locked 50.0 with --cue-twins)")
    parser.add_argument("--cue-preserve-a2", action="store_true",
                        help="round 27 frozen-parent A2 cue-Jacobian preservation regularizer (requires --cue-twins)")
    parser.add_argument("--cue-preserve-weight", type=float, default=0.0,
                        help="weight of the A2 cue-Jacobian preservation term (locked 50.0 with --cue-preserve-a2)")
    parser.add_argument("--residual-score", action="store_true",
                        help="round 28 from-scratch residual-target value model with exact score-difference addition")
    parser.add_argument("--names", default="", help="feature names of the current encoder (--mode names)")
    parser.add_argument("--types", default="",
                        help="comma-separated decision types to train on (default: every type in the corpus)")
    parser.add_argument("--drop-prefix", default="",
                        help="zero every observation column whose name starts with this prefix (comma-separated for "
                             "several blocks): an A/B of a block of the representation without regenerating the data. "
                             "The exported model provably ignores the dropped columns (mask_features + invariance gate)")
    parser.add_argument("--drop-hand-identity", action="store_true",
                        help="TRUE hand mask (Review 46): drop BOTH copies of the 268 hand card-presence bits "
                             "(V2 hand:*_hand 421..688 AND cards:in_my_hand_* 729..996 = 536 columns), verifying on raw "
                             "packed rows that they are the same suffix-mapped presence set. Packed path only.")
    parser.add_argument("--drop-hand-all", action="store_true",
                        help="--drop-hand-identity plus the 20 hand summary columns 1236..1255 (556 columns): identity "
                             "and summary; own-vs-public hand parity diagnostic. Packed path only.")
    parser.add_argument("--public-hand-twin", action="store_true",
                        help="train each row both as the full private observation and as the buildPublic view (zero all "
                             "hand/plan columns) with the same label, so V is calibrated on the hand-zeroed opponent "
                             "observation the symmetric search actually evaluates. Requires --names.")
    parser.add_argument("--public-hand-weight", type=float, default=0.0,
                        help="loss weight of the public-view copy when --public-hand-twin is set (must be in (0,1)); "
                             "the full private copy gets 1 minus this weight")
    parser.add_argument("--score-scale", type=float, default=30.0,
                        help="the divisor for --target myscore (a typical final score, so the regression is ~O(1))")
    parser.add_argument("--target", default="outcome", choices=["outcome", "margin", "myscore"],
                        help="`outcome`: predict the win (BCE). `margin`: regress the final score difference "
                             "(scaled by --margin-scale) - the game's own objective, carrying how dominant a position was")
    parser.add_argument("--stream", action="store_true",
                        help="read the chunks one file at a time instead of loading the whole dataset into RAM "
                             "(the only option for a night of games: 30 000 games with every decision is ~58 GB)")
    parser.add_argument("--val-every", type=int, default=10,
                        help="every N-th chunk file per type is held out for validation (whole games, no leakage)")
    parser.add_argument("--scale-vector", default="",
                        help="a JSON list of per-column scales; with --scale fixed the representation is frozen")
    parser.add_argument("--target-clip", type=float, default=3.0,
                        help="the winsorising of the margin TARGET (margin/20 clipped at +/- this). 3.0 is the deployed "
                             "recipe; a tighter clip (1.5) trains the critic on the typical margin and ignores the blowouts "
                             "- the open question the end-game line's +1.22 winsorised margin (L723) left behind")
    parser.add_argument("--scale", choices=("mean", "max", "max99", "fixed"), default="max99",
                        help="how the observation is scaled before the first layer: `mean` = standardise and clamp at "
                             "--clip sigmas; `max` = divide by the observed maximum, no clamp (the owner's scheme); "
                             "`max99` = the same with the 99.9th percentile as the divisor, so one freak maximum cannot "
                             "compress the working range")
    parser.add_argument("--clip", type=float, default=40.0,
                        help="the input clamp in sigmas (mean +/- clip * std). Measured on the exported models "
                             "(ml/clip_probe.py): at clip 5 the response to money is FLAT above ~58 MC; at clip 20 it is "
                             "flat above ~250 MC (250 and 300 MC give the same V to five decimals). At 40 the probe "
                             "distinguishes 100 / 200 / 250 / 300 MC (dV +0.12 / +0.025 / +0.015), because the encoder "
                             "divides money by 100 and the distribution is zero-inflated at the start of a game, so a "
                             "tight clamp simply hides the rich positions that decide games")
    parser.add_argument("--margin-scale", type=float, default=20.0,
                        help="margin target is margin/scale; only used with --target margin")
    args = parser.parse_args()
    if args.steps < 0:
        raise SystemExit("--steps must be >= 0 (got %d)" % args.steps)
    if args.drop_prefix and not args.names:
        raise SystemExit("--drop-prefix needs --names: a masked prefix is named, not numbered; without --names it "
                         "would silently drop 0 columns (the L984 unmasked artifact class)")
    if args.drop_prefix and args.names:
        drop_names = json.load(open(args.names, encoding="utf-8"))
        drop_prefixes = [p for p in str(args.drop_prefix).split(",") if p]
        if not drop_prefixes:
            raise SystemExit("--drop-prefix has no non-empty prefix entries: refusing a silent no-op mask")
        for prefix in drop_prefixes:
            if not any(str(name).startswith(prefix) for name in drop_names):
                raise SystemExit("--drop-prefix %r matches 0 columns in %s: refusing a silent no-op mask"
                                 % (prefix, args.names))
    if args.public_hand_twin:
        if not args.names:
            raise SystemExit("--public-hand-twin needs --names to identify the private hand/plan columns")
        if not np.isfinite(args.public_hand_weight) or not (0.0 < float(args.public_hand_weight) < 1.0):
            raise SystemExit("--public-hand-twin requires --public-hand-weight strictly between 0 and 1, got %r"
                             % (args.public_hand_weight,))
        if args.cue_twins or args.cue_preserve_a2:
            raise SystemExit("--public-hand-twin cannot be combined with --cue-twins/--cue-preserve-a2")
        if args.residual_score:
            raise SystemExit("--public-hand-twin is not supported on the residual-score path")
    elif float(args.public_hand_weight) != 0.0:
        raise SystemExit("--public-hand-weight requires --public-hand-twin (otherwise it is a silent no-op)")
    from plan_gate import require_launch_gate
    require_launch_gate(" ".join(sys.argv))
    if args.residual_score:
        return run_residual_training(args)
    seat_filter = ([int(part) for part in args.seats.split(",") if part.strip()] if args.seats.strip() else args.seat)

    global TARGET_CLIP
    TARGET_CLIP = args.target_clip

    global TYPES_FILTER
    TYPES_FILTER = {t.strip() for t in args.types.split(",") if t.strip()}
    if TYPES_FILTER:
        if args.packed:
            known = set()
            for one in args.packed.split(","):
                with open(os.path.join(one, "manifest.json"), encoding="utf-8") as handle:
                    known |= set(json.load(handle)["types"])
        else:
            known = set(discover_decisions(args.data.split(",")))
        unknown = TYPES_FILTER - known
        if unknown:
            raise SystemExit(f"--types names decisions the corpus does not carry: {sorted(unknown)} (has {sorted(known)})")

    if not args.data and not args.packed:
        raise SystemExit("--data or --packed is required")
    if args.packed and args.stream:
        raise SystemExit("--packed already streams from the disk; do not combine it with --stream")
    if args.stream and (args.drop_prefix or args.drop_unprefixed or args.drop_hand_identity or args.drop_hand_all):
        raise SystemExit("--stream ignores observation drop masks: refusing a silent no-op (use --packed)")
    if (args.drop_hand_identity or args.drop_hand_all) and (not args.packed or args.stream):
        raise SystemExit("--drop-hand-identity/--drop-hand-all are implemented for --packed only (not raw "
                         "--data/--stream): refusing a silent no-op")
    if (args.drop_hand_identity or args.drop_hand_all) and not args.names:
        raise SystemExit("--drop-hand-identity/--drop-hand-all need --names to identify the 536/556 columns")
    if getattr(args, "weight_by", "off") != "off" and (not args.packed or args.stream):
        raise SystemExit("--weight-by is implemented for --packed only (not raw --data/--stream): refusing a silent no-op")
    if not args.cue_twins and args.cue_twin_weight != 0.0:
        raise SystemExit("--cue-twin-weight requires --cue-twins")
    if not args.cue_preserve_a2 and args.cue_preserve_weight != 0.0:
        raise SystemExit("--cue-preserve-weight requires --cue-preserve-a2")
    if args.cue_preserve_a2 and not args.cue_twins:
        raise SystemExit("--cue-preserve-a2 requires --cue-twins")
    cue_drop = None
    cue_twin_columns = None
    a2_cues_for_train = None
    if args.cue_twins:
        if not np.isfinite(args.cue_twin_weight) or args.cue_twin_weight <= 0 \
                or abs(float(args.cue_twin_weight) - 50.0) > 1e-12:
            raise SystemExit("--cue-twins locks --cue-twin-weight 50.0")
        locked_packs = [os.path.normpath(p).replace("\\", "/") for p in str(args.packed).split(",")]
        if locked_packs != ["C:/ares/pack/cycle8", "C:/ares/pack/world_ps0"]:
            raise SystemExit("--cue-twins locks --packed C:/ares/pack/cycle8,C:/ares/pack/world_ps0")
        if args.data.strip() or args.stream or args.games_limit != 0 or args.seat != -1 or args.seats.strip():
            raise SystemExit("--cue-twins refuses --data/--stream/--games-limit/seat overrides")
        if args.types.strip() != "" or args.token_twins or args.td_bootstrap.strip() or args.td_steps != 1:
            raise SystemExit("--cue-twins refuses types/token-twins/td-bootstrap/td-steps overrides")
        if args.include_afterstates or getattr(args, "weight_by", "off") != "off" \
                or getattr(args, "balance_outcome", False):
            raise SystemExit("--cue-twins refuses afterstates/weight-by/balance-outcome")
        if args.target != "margin" or abs(float(args.target_clip) - 3.0) > 1e-12 \
                or abs(float(args.margin_scale) - 20.0) > 1e-12:
            raise SystemExit("--cue-twins locks --target margin --target-clip 3.0 --margin-scale 20.0")
        if args.optimizer != "adam" or abs(float(args.momentum) - 0.9) > 1e-12 \
                or [int(x) for x in args.hidden.split(",")] != [512, 256] or args.scale != "max99" \
                or abs(float(args.clip) - 40.0) > 1e-12 or args.rows_per_game != 0 \
                or abs(float(args.val_fraction) - 0.1) > 1e-12 or args.epochs != 1 \
                or abs(float(args.lr) - 3e-4) > 1e-12 or args.batch != 4096 or args.seed != 1 \
                or abs(float(args.weight_decay) - 1e-3) > 1e-12 or args.stats != "random" \
                or args.dropout_first != 0.0 or args.dropout_second != 0.0:
            raise SystemExit("--cue-twins flags differ from the locked recipe")
        if args.drop_unprefixed or args.drop_hand_identity or args.drop_hand_all \
                or str(args.train_columns).strip() != "":
            raise SystemExit("--cue-twins refuses drop-unprefixed/hand-drop flags and --train-columns")
        if str(args.drop_prefix).strip() != "cards:in_my_hand_":
            raise SystemExit("--cue-twins locks --drop-prefix cards:in_my_hand_")
        names_path = os.path.normpath(args.names).replace("\\", "/")
        if names_path != "D:/ares/tmp/names_2026-12a.json":
            raise SystemExit("--cue-twins locks --names D:/ares/tmp/names_2026-12a.json")
        if not os.path.exists(names_path):
            raise SystemExit("--cue-twins names file missing: %s" % names_path)
        names_list = json.load(open(names_path, encoding="utf-8"))
        validate_cue_twin_names(names_list)
        cue_drop = dropped_columns(names_path, args.drop_prefix)
        validate_cue_twin_drop(cue_drop)
        init_path = os.path.normpath(args.init_from).replace("\\", "/")
        locked_init = os.path.normpath(LOCKED_INIT_FROM).replace("\\", "/")
        if init_path.lower() != locked_init.lower():
            raise SystemExit("--cue-twins locks --init-from C:/ares/bundles/zero_world/models/value_3")
        validate_value_init_from(init_path)
        out_norm = os.path.normpath(args.out).replace("\\", "/")
        if not os.path.isabs(out_norm) or not out_norm.lower().startswith("c:/"):
            raise SystemExit("--cue-twins requires an absolute C: --out")
        if os.path.exists(out_norm):
            raise SystemExit("--cue-twins refuses existing --out (no stale reuse): %s" % out_norm)
        cue_twin_columns = (727, 728)
        if args.cue_preserve_a2:
            if not np.isfinite(args.cue_preserve_weight) or args.cue_preserve_weight <= 0 \
                    or abs(float(args.cue_preserve_weight) - 50.0) > 1e-12:
                raise SystemExit("--cue-preserve-a2 locks --cue-preserve-weight 50.0")
            locked_out = os.path.normpath(LOCKED_PRESERVE_RUN_DIR).replace("\\", "/")
            if out_norm.lower() != locked_out.lower():
                raise SystemExit("--cue-preserve-a2 locks --out %s, got %s"
                                 % (LOCKED_PRESERVE_RUN_DIR, out_norm))
            import cue_preserve_common as cpc
            a2_cues_for_train = [dict(c) for c in cpc.A2_CUES]
            validate_a2_cue_specs(a2_cues_for_train, drop_columns=cue_drop)
    started = time.time()
    os.makedirs(args.out, exist_ok=True)
    rng = np.random.default_rng(args.seed)
    hidden = [int(x) for x in args.hidden.split(",")]
    device = (torch.device("cuda" if torch.cuda.is_available() else "cpu")
              if args.device == "auto" else torch.device(args.device))
    print(f"device {device}, reading {args.packed or args.data}", flush=True)
    if args.stream:
        fitted = fit_stream(args.data, args.rows_per_game, hidden, epochs=args.epochs, lr=args.lr,
                            weight_decay=args.weight_decay, batch=args.batch, seed=args.seed, device=device,
                            target_kind=args.target, margin_scale=args.margin_scale, val_every=args.val_every,
        fixed_scale=(json.load(open(args.scale_vector)) if args.scale_vector else None),
        fixed_clip=args.clip,
                            optimizer=args.optimizer, momentum=args.momentum,
                            dropout_first=args.dropout_first, dropout_second=args.dropout_second)
        # one validation file supplies the export reference (the Java loader replays it against the exported weights)
        reference_rows, reference_scores = None, None
        for decision in decisions_of(args.data):
            for index, path in enumerate(list_chunks(args.data, decision)):
                if index % args.val_every != args.val_every - 1:
                    continue
                schema, rows = read_decisions(path)
                if not len(rows):
                    continue
                sample = np.unique(np.linspace(0, len(rows) - 1, min(8, len(rows))).astype(int))
                obs = rows["obs"][sample].astype(np.float32)
                layout = schema["observationLayout"].split("; candidate=")[0]
                observation_hash = hashlib.sha256(layout.encode("utf-8")).hexdigest()[:16]
                scores = predict(fitted["params"], obs, squash=args.target == "outcome")
                raw = (scores if args.target in ("margin", "myscore")
                       else predict(fitted["params"], obs, squash=False))
                reference_rows = obs
                reference_scores = raw
                break
            if reference_rows is not None:
                break
        if reference_rows is None:
            raise SystemExit("no validation rows for the export reference")
        logits = reference_scores.astype(float)
        reference = {"inputs": reference_rows.astype(np.float32).tolist(), "logits": logits.tolist()}
        meta = export_value(args.out, observation_hash, fitted["params"]["mean"].shape[0], hidden, CLIP,
                            fitted["params"], reference, extra_meta={"target": args.target})
        worst = max(abs(float(numpy_forward(fitted["params"], CLIP, o.astype(np.float64))) - float(l))
                    for o, l in zip(reference_rows.astype(np.float64), logits))
        # The reference logits come from the torch model (float32 activations) while numpy_forward runs the exported
        # float32 weights in float64: on a streamed model over a million rows the two paths legitimately differ by a few
        # thousandths. The check exists to catch a broken export (weights in the wrong order), not float drift, so the
        # tolerance is one order of magnitude above what the two paths can differ by - it used to reject a healthy model
        # (v_rand_outcome: 0.0019) and leave the night with a half-written bundle.
        if worst > 5e-3:
            raise SystemExit(f"the exported model disagrees with numpy by {worst}: refusing to finish")
        torch.save({"model": fitted["state"], "hidden": hidden, "epoch": fitted["best_epoch"],
                    "target": args.target, "stream": True}, os.path.join(args.out, "model.pt"))
        metrics = {"rows_per_game_cap": args.rows_per_game, "data": args.data, "target": args.target,
                   "stream": True, "train_files": fitted["train_files"], "val_files": fitted["val_files"],
                   "best_epoch": fitted["best_epoch"], "best_val_loss": round(fitted["best_val_loss"], 4),
                   "history": fitted["history"], "export_check": worst,
                   "seconds": round(time.time() - started, 1), "weightsSha256": meta["weightsSha256"]}
        with open(os.path.join(args.out, "train_metrics.json"), "w", encoding="utf-8") as f:
            json.dump(metrics, f, indent=1)
        with open(os.path.join(args.out, "history.json"), "w", encoding="utf-8") as f:
            json.dump(fitted["history"], f, indent=1)
        print(json.dumps({k: v for k, v in metrics.items() if k != "history"}, indent=1), flush=True)
        return 0
    drop = cue_drop if args.cue_twins else (dropped_columns(args.names, args.drop_prefix) if (args.names and args.drop_prefix) else [])
    if args.drop_hand_identity or args.drop_hand_all:
        hand_names = json.load(open(args.names, encoding="utf-8"))
        hand_drop = hand_mask_columns(hand_names, include_summary=args.drop_hand_all)
        if args.packed:
            verify_hand_identity_duplicates(args.packed, hand_names)
        drop = sorted(set(drop) | set(hand_drop))
    if args.drop_unprefixed:
        if not args.names:
            raise SystemExit("--drop-unprefixed needs --names")
        names_for_drop = json.load(open(args.names, encoding="utf-8"))
        drop = sorted(set(drop) | {i for i, name in enumerate(names_for_drop) if ":" not in name})
    public_zero_columns = None
    if args.public_hand_twin:
        public_names = json.load(open(args.names, encoding="utf-8"))
        public_zero_columns = sorted(
            i for i, name in enumerate(public_names)
            if str(name).startswith("hand:") or str(name).startswith("cards:in_my_hand_")
            or str(name).startswith("plan:my_code_bit_"))
        if not public_zero_columns or len(public_zero_columns) >= len(public_names):
            raise SystemExit("--public-hand-twin matched %d of %d columns; refusing a malformed mask"
                             % (len(public_zero_columns), len(public_names)))
        print("public-hand-twin: zeroing %d private hand/plan columns in the public copy, weight %.3f"
              % (len(public_zero_columns), float(args.public_hand_weight)), flush=True)
    score_columns = None
    if args.names:
        names = json.load(open(args.names, encoding="utf-8"))
        if "score:my_winning_points" in names and "score:opponent_winning_points" in names:
            score_columns = (names.index("score:my_winning_points"), names.index("score:opponent_winning_points"))
    token_columns = None
    if args.token_twins:
        # A flag that can do nothing must fail (METHOD 4): no names, no twin columns, no run.
        if not args.names:
            raise SystemExit("--token-twins needs --names to find the token columns")
        if args.td_steps != 1:
            raise SystemExit("--token-twins assumes td-steps 1: the twin has no next state")
        if not args.packed:
            raise SystemExit("--token-twins is implemented for --packed (the stream path has no pool to twin)")
        twin_names = json.load(open(args.names, encoding="utf-8"))
        token_columns = [i for i, name in enumerate(twin_names) if name.endswith("_isAustellarPick")]
        if not token_columns:
            raise SystemExit("--token-twins found no *_isAustellarPick columns in --names")
    if args.packed:
        pool = load_packed(args.packed, args.rows_per_game, rng, args.val_fraction,
                           drop_columns=drop, score_columns=score_columns,
                           include_afterstates=args.include_afterstates,
                           with_breakdown=args.target == "myscore",
                           games_limit=args.games_limit, seat_filter=seat_filter,
                           twin_columns=token_columns)
        if args.token_twins:
            if not pool["twins"]:
                raise SystemExit("--token-twins is on but the pack has no row with the token - refusing a silent no-op")
            print(f"  counterfactual twins: {pool['twins']} rows repeated with the token zeroed", flush=True)
        print(f"  packed pool: {len(pool['obs'])} rows of {pool['totalRows']} packed, "
              f"{pool['obsSize']} observation features", flush=True)
        megabytes = len(pool["obs"]) * pool["obsSize"] * 2 / 2 ** 20
        if args.pool_ram_gb and megabytes <= args.pool_ram_gb * 1024:
            started_ram = time.time()
            pool["obs"] = pool["obs"].to_ram()
            print(f"  pool read into RAM once: {megabytes:.0f} MB in {time.time() - started_ram:.1f} s "
                  f"(the epochs no longer read the pack)", flush=True)
        else:
            print(f"  pool stays on disk ({megabytes:.0f} MB): every epoch gathers from the pack", flush=True)
    else:
        pool = load_pool(args.data, args.rows_per_game, rng, args.val_fraction, keep_round=True, drop_columns=drop,
                         include_afterstates=args.include_afterstates, score_columns=score_columns,
                         seat_filter=seat_filter)
    split = pool["validation"]
    row_keep = None
    if getattr(args, "balance_outcome", False):
        # The owner's mix (23/11): the same number of games where OUR seat won and where it lost. The earlier
        # vs-NETWORK corpus was 70% losses and the value learned "my positions lose" (12.5-16.8% in play); equalising the
        # two classes at GAME level is the direct control for that bias.
        games = pool["game"]
        unique, first = np.unique(games, return_index=True)
        game_outcome = pool["outcome"][first]
        winners, losers = unique[game_outcome > 0.5], unique[game_outcome < 0.5]
        n = min(len(winners), len(losers))
        if n == 0:
            raise SystemExit("--balance-outcome: one outcome class is empty")
        pick = np.random.default_rng(args.seed + 31)
        keep_games = np.concatenate([pick.choice(winners, n, replace=False),
                                     pick.choice(losers, n, replace=False)])
        row_keep = np.isin(games, keep_games)
        split = split & row_keep
        print(f"  balance-outcome: {n} winning + {n} losing games, {int(row_keep.sum())} rows of {len(games)} kept",
              flush=True)
    train_mask = ~pool["validation"] if row_keep is None else (~pool["validation"] & row_keep)
    train_count, val_count = int(train_mask.sum()), int(split.sum())
    val = pool["obs"][split]
    y_val = pool["outcome"][split]
    if train_count < 1000 or val_count < 100:
        raise SystemExit(f"not enough data: {train_count} train / {val_count} validation rows")
    target = pool["outcome"]
    if args.target == "margin":
        target = np.clip(pool["margin"] / args.margin_scale, -float(TARGET_CLIP), float(TARGET_CLIP)).astype(np.float32)
    if args.target == "myscore":
        # Predicting MY score rather than the difference is the one target that still points at the cards the game pays
        # points for after economy has already won every game in the corpus we can generate: the margin answers "who won",
        # this answers "what did this position turn into". Ranking candidates compares two afterstates of one position, so
        # the shift by the current score cancels and only the remaining points matter.
        target = np.clip(pool["self_score"] / args.score_scale, 0.0, 6.0).astype(np.float32)
        print(f"  target: own final score, mean {pool['self_score'][train_mask].mean():.2f}, "
              f"sd {pool['self_score'][train_mask].std():.2f}", flush=True)
    if args.td_bootstrap:
        # TD on the game's own score: the target of a row is the score it actually gained until the next decision plus
        # the value of that next state; the last row of a game keeps the final margin. The bootstrap values come from an
        # already trained margin model, so this is one round of fitted value iteration and the labels never see the future
        # outcome of a state that the model itself is judging.
        if score_columns is None:
            raise SystemExit("--td-bootstrap needs --names with the score columns")
        bootstrap = load_value_params(args.td_bootstrap)
        # A margin model's raw output is margin/scale: predict() batches the rows and keeps it unsquashed.
        values = predict(bootstrap, pool["obs"], squash=False).astype(np.float32)
        nxt = pool["next"]
        rows = np.arange(len(pool["obs"]))
        # The value this trains is the REMAINING margin R(s) = final margin - current margin, because that is the quantity
        # the TD identity holds for: R(s_t) = (M(s_t+1) - M(s_t)) + R(s_t+1), with R = 0 after the game ends. The current
        # score is exact and visible at every state, so the reward is exact - no terminal noise in it at all. Ranking at
        # play time compares two afterstates of the same position, where the current score is equal, so the shift by M(s)
        # changes nothing about the order; it only makes the target much less noisy to fit.
        # An absolute-margin model bootstraps as R = V_abs - M.
        values = values - pool["score"] / args.margin_scale
        steps = max(1, args.td_steps)
        target = np.zeros(len(pool["obs"]), dtype=np.float32)
        ended = np.zeros(len(pool["obs"]), dtype=bool)
        current = rows.copy()
        for _ in range(steps):
            step_next = nxt[current]
            alive = ~ended & (step_next >= 0)
            target[alive] += (pool["score"][step_next[alive]]
                              - pool["score"][current[alive]]) / args.margin_scale
            ended |= ~alive
            current = np.where(step_next >= 0, step_next, current)
        alive = ~ended
        target[alive] += values[current[alive]]
        # Where the recorded game ends, the return is exact: final margin minus the score of this row.
        target[ended] = (pool["margin"][ended] - pool["score"][ended]) / args.margin_scale
        target = np.clip(target, -3.0, 3.0).astype(np.float32)
        has_next = nxt >= 0
        print(f"  TD targets from {args.td_bootstrap}: {int(has_next.sum())} rows with a next state, "
              f"{int((~has_next).sum())} terminal; mean {target.mean():.3f}, sd {target.std():.3f}", flush=True)
    sample_weights = None
    weight_stats = None
    if getattr(args, "weight_by", "off") != "off":
        sample_weights, weight_stats = row_weights_for(pool["game"], pool["seat"], pool["round"], train_mask,
                                                        args.weight_by)
        print(f"  weight-by {args.weight_by}: train-row weights mean {weight_stats['mean']:.4f} "
              f"min {weight_stats['min']:.4f} max {weight_stats['max']:.4f} groups {weight_stats['groups']}", flush=True)
    cue_twin_arg = None
    limit = float(TARGET_CLIP) * float(args.margin_scale)
    delta_formula = ("own=(clip(m+1,-%g,%g)-clip(m,-%g,%g))/%g; "
                     "op=(clip(m-1,-%g,%g)-clip(m,-%g,%g))/%g"
                     % (limit, limit, limit, limit, float(args.margin_scale),
                        limit, limit, limit, limit, float(args.margin_scale)))
    if args.cue_twins:
        own_col, op_col = cue_twin_columns
        margin_raw = pool["margin"].astype(np.float64)
        d_own64, d_op64 = clip_aware_twin_deltas(margin_raw, float(args.margin_scale), float(TARGET_CLIP))
        d_own = d_own64.astype(np.float32)
        d_op = d_op64.astype(np.float32)
        cue_twin_arg = {"own_col": own_col, "op_col": op_col, "delta_own": d_own, "delta_op": d_op,
                        "weight": float(args.cue_twin_weight)}
        train_d_own = d_own64[train_mask]
        train_d_op = d_op64[train_mask]
        sat = np.abs(margin_raw[train_mask]) >= limit
        nonlin = (np.abs(train_d_own - 0.05) > 1e-9) | (np.abs(train_d_op + 0.05) > 1e-9)
        cue_twin_metrics = {
            "enabled": True,
            "mode": "clip_aware_paired_score_vp_consistency",
            "target_policy": "per_row_clipped_target_derivative",
            "own_column": own_col, "op_column": op_col, "delta_obs": 1.0,
            "margin_scale": float(args.margin_scale), "target_clip": float(TARGET_CLIP),
            "clip_bounds_margin": limit, "delta_formula": delta_formula,
            "delta_scaled_linear_own": 0.05, "delta_scaled_linear_op": -0.05,
            "weight": float(args.cue_twin_weight), "train_rows": int(train_count),
            "val_rows": int(val_count), "saturated_abs_margin_ge": limit,
            "saturated_train_rows": int(np.sum(sat)),
            "saturated_train_fraction": float(np.mean(sat)),
            "nonlinear_target_train_rows": int(np.sum(nonlin)),
            "nonlinear_target_train_fraction": float(np.mean(nonlin)),
        }
    else:
        cue_twin_metrics = {
            "enabled": False,
            "mode": "clip_aware_paired_score_vp_consistency",
            "target_policy": "per_row_clipped_target_derivative",
            "own_column": 727, "op_column": 728, "delta_obs": 1.0,
            "margin_scale": float(args.margin_scale), "target_clip": float(TARGET_CLIP),
            "clip_bounds_margin": limit, "delta_formula": delta_formula,
            "delta_scaled_linear_own": 0.05, "delta_scaled_linear_op": -0.05,
            "weight": float(args.cue_twin_weight), "train_rows": int(train_count),
            "val_rows": int(val_count), "saturated_abs_margin_ge": limit,
            "saturated_train_rows": 0, "saturated_train_fraction": 0.0,
            "nonlinear_target_train_rows": 0, "nonlinear_target_train_fraction": 0.0,
        }
    cue_preserve_arg = None
    if args.cue_preserve_a2:
        cue_preserve_arg = {"cues": a2_cues_for_train, "weight": float(args.cue_preserve_weight),
                            "rows_per_batch": 256, "require_full_batch": True}
    train_idx = np.flatnonzero(train_mask)
    stats_idx = None
    if args.stats == "random":
        # Uniform over the training rows, not over the first 200k rows of the pool: the pool is ordered by
        # (game, seat, step), so its head is the opening, where a hand block is nearly empty and its mean/std are wrong
        # (measured: the same recipe fits better with random statistics, ml/hand_ab.py, 2026-11-16).
        stats_idx = np.random.default_rng(args.seed + 11).choice(train_idx, size=min(200_000, len(train_idx)),
                                                                replace=False)
    fitted = fit_value(pool["obs"], pool["outcome"], hidden=hidden, epochs=args.epochs, lr=args.lr,
                       weight_decay=args.weight_decay, batch=args.batch, seed=args.seed, device=device,
                       steps=args.steps,
                       train_idx=train_idx, val_idx=np.flatnonzero(split),
                       fixed_scale=(json.load(open(args.scale_vector)) if args.scale_vector else None),
                       fixed_clip=args.clip,
                       label_mean=None if args.target != "outcome" else float(pool["outcome"][train_mask].mean()),
                       target=target, target_kind=args.target, stats_idx=stats_idx, clip=args.clip,
                       train_eval_rows=args.train_eval_rows, train_eval_games=args.train_eval_games,
                       scale=args.scale, optimizer=args.optimizer, momentum=args.momentum,
                       game=pool["game"], batch_probe=args.batch_probe, shuffle=not args.no_shuffle,
                       dropout_first=args.dropout_first, dropout_second=args.dropout_second,
                       init_from=(args.init_from or None),
                       train_columns=column_indices(args.names, args.train_columns),
                       sample_weights=sample_weights, cue_twin=cue_twin_arg, cue_preserve=cue_preserve_arg,
                       public_zero_columns=public_zero_columns,
                       public_hand_weight=(float(args.public_hand_weight) if public_zero_columns is not None else 0.0))
    params, history = fitted["params"], fitted["history"]
    cue_preserve_metrics = None
    if cue_preserve_arg is not None:
        ps = fitted.get("preserve")
        if not isinstance(ps, dict):
            raise SystemExit("cue-preserve: missing counters from fit_value")
        if int(ps["batches"]) != 867 or int(ps["active_cues_nonzero"]) != 30 \
                or any(int(ps["per_cue_active_rows"].get(c["id"], 0)) <= 0 for c in a2_cues_for_train):
            raise SystemExit("cue-preserve: locked batch/cue activity check failed: %r" % ps)
        cue_preserve_metrics = {
            "enabled": True,
            "mode": "parent_a2_cue_jacobian_preservation",
            "target_policy": "frozen_parent_per_row_a2_cue_derivative",
            "cue_count": 30,
            "resource_income_cues": 8,
            "milestone_cues": 22,
            "rows_per_batch": 256,
            "row_selection": "first_min_256_rows_of_seeded_batch",
            "delta_policy": "cue_table_real_unit_step_before_model_normalization",
            "eligibility": "resources_all_rows; milestones_base_lt_0.5",
            "weight": float(args.cue_preserve_weight),
            "parent_path": "C:/ares/bundles/zero_world/models/value_3",
            "parent_weights_sha256": LOCKED_INIT_SHA,
            "train_rows": int(train_count),
            "val_rows": int(val_count),
            "batches": int(ps["batches"]),
            "active_cue_terms": int(ps["active_cue_terms"]),
            "active_cue_rows": int(ps["active_cue_rows"]),
            "active_cues_nonzero": int(ps["active_cues_nonzero"]),
            "per_cue_active_rows": {c["id"]: int(ps["per_cue_active_rows"][c["id"]])
                                    for c in a2_cues_for_train},
        }
    if drop:
        # The A/B may drop a block; then the DEPLOYED model must ignore it, not just the training rows.
        params = mask_features(params, drop)
    predicted = predict(params, val, squash=args.target == "outcome", clip=args.clip)
    if args.target == "outcome":
        val_loss = float(nn.functional.binary_cross_entropy_with_logits(
            torch.from_numpy(np.log(np.clip(predicted, 1e-9, 1 - 1e-9) / np.clip(1 - predicted, 1e-9, 1))),
            torch.from_numpy(y_val.astype(np.float32))))
    elif args.target == "myscore":
        val_loss = float(nn.functional.mse_loss(
            torch.from_numpy(predicted),
            torch.from_numpy(target[split].astype(np.float32))))
    else:
        val_loss = float(nn.functional.mse_loss(
            torch.from_numpy(predicted), torch.from_numpy((pool["margin"][split] / args.margin_scale)
                                                          .astype(np.float32))))
    auc_of_prediction = auc(predicted, y_val)
    public_metrics = None
    if public_zero_columns is not None:
        val_public = val.copy()
        val_public[:, public_zero_columns] = 0.0
        predicted_public = predict(params, val_public, squash=args.target == "outcome", clip=args.clip)
        if args.target == "outcome":
            pub_loss = float(nn.functional.binary_cross_entropy_with_logits(
                torch.from_numpy(np.log(np.clip(predicted_public, 1e-9, 1 - 1e-9)
                                         / np.clip(1 - predicted_public, 1e-9, 1))),
                torch.from_numpy(y_val.astype(np.float32))))
            pub_r2 = (round(1.0 - float(np.mean((predicted_public - y_val) ** 2)) / float(np.var(y_val)), 4)
                      if float(np.var(y_val)) > 0 else None)
        elif args.target == "myscore":
            pub_loss = float(nn.functional.mse_loss(
                torch.from_numpy(predicted_public), torch.from_numpy(target[split].astype(np.float32))))
            pub_r2 = (round(1.0 - pub_loss / fitted["constant_loss"], 4)
                      if fitted["constant_loss"] else None)
        else:
            pub_loss = float(nn.functional.mse_loss(
                torch.from_numpy(predicted_public),
                torch.from_numpy((pool["margin"][split] / args.margin_scale).astype(np.float32))))
            pub_r2 = (round(1.0 - pub_loss / fitted["constant_loss"], 4)
                      if fitted["constant_loss"] else None)
        pub_bias = (round(float(np.mean(predicted_public * args.margin_scale - pool["margin"][split])), 3)
                    if args.target == "margin" else None)
        pub_mae = (round(float(np.mean(np.abs(predicted_public * args.margin_scale - pool["margin"][split]))), 3)
                   if args.target == "margin" else None)
        public_metrics = {
            "public_hand_twin": True,
            "public_hand_weight": float(args.public_hand_weight),
            "public_hand_columns": int(len(public_zero_columns)),
            "public_val_loss": round(pub_loss, 4),
            "public_val_r2": pub_r2,
            "public_auc": round(float(auc(predicted_public, y_val)), 4),
            "public_bias_pts": pub_bias,
            "public_mae_pts": pub_mae,
        }
    if args.target == "outcome":
        # Proper probability R2 on the ordinal outcome (0/0.5/1): Brier skill against the validation variance.
        outcome_var = float(np.var(y_val))
        outcome_brier = float(np.mean((predicted - y_val) ** 2))
        outcome_r2 = round(1.0 - outcome_brier / outcome_var, 4) if outcome_var > 0 else None
        outcome_pseudo_r2 = round(1.0 - val_loss / fitted["constant_loss"], 4) if fitted["constant_loss"] else None
    else:
        outcome_r2 = None
        outcome_pseudo_r2 = None

    # Where does V have information? Compare predictions with the OBSERVED VALUE IN THE SAME UNITS: probabilities for
    # outcome, clipped margin/20 for margin, scaled own score for myscore (audit L903).
    calibration = []
    observed_for_calibration = y_val if args.target == "outcome" else target[split]
    for lo, hi in ((1, 4), (5, 8), (9, 12), (13, 16), (17, 99)):
        group = (pool["round"][split] >= lo) & (pool["round"][split] <= hi)
        if group.sum() < 50:
            continue
        calibration.append({"rounds": f"{lo}-{hi}", "rows": int(group.sum()),
                            "predicted": round(float(predicted[group].mean()), 4),
                            "observed": round(float(observed_for_calibration[group].mean()), 4)})
    for context in sorted(set(pool["context"][split].tolist())):
        group = pool["context"][split] == context
        calibration.append({"context": int(context), "rows": int(group.sum()),
                            "predicted": round(float(predicted[group].mean()), 4),
                            "observed": round(float(observed_for_calibration[group].mean()), 4)})

    sample = np.unique(np.linspace(0, len(val) - 1, min(8, len(val))).astype(int))
    # The export gate compares the file's forward pass (RAW output, pre-sigmoid) with the reference. For the outcome target
    # the probabilities saturate at 0/1, and log(p/(1-p)) then caps at about +-20.7 while the raw logit is +-30: the gate
    # read a 21.98 "disagreement" and refused to write a healthy model (the BCE cell of the batch matrix, 21/11). The
    # reference is therefore the raw logit, which is exactly what numpy_forward returns.
    logits = (predicted[sample] if args.target in ("margin", "myscore")
              else predict(params, val[sample], squash=False, clip=args.clip))
    reference = {"inputs": val[sample].astype(np.float32).tolist(), "logits": logits.astype(float).tolist()}
    meta = export_value(args.out, pool["observationHash"], pool["obsSize"], hidden, args.clip, params, reference,
                        extra_meta={"target": args.target})
    worst = max(abs(float(numpy_forward(params, args.clip, o.astype(np.float64))) - float(l))
                for o, l in zip(val[sample].astype(np.float64), logits))
    if worst > 5e-3:
        raise SystemExit(f"the exported model disagrees with numpy by {worst}: refusing to finish")
    masked_gain = 0.0
    if drop:
        # Invariance gate: the deployed model must not react to ANY dropped column AT ALL (per-column, so cancellation
        # between weights cannot hide a leak). The engine feeds the real values (the training rows had zeros).
        probe = val[sample[0]].astype(np.float64)
        base = float(numpy_forward(params, args.clip, probe))
        bumped = probe.copy()
        bumped[drop] = 1.0
        masked_gain = abs(base - float(numpy_forward(params, args.clip, bumped)))
        per_column_max = 0.0
        for col in drop:
            one = probe.copy()
            one[col] = 1.0
            per_column_max = max(per_column_max, abs(base - float(numpy_forward(params, args.clip, one))))
        masked_gain = max(masked_gain, per_column_max)
        if masked_gain > 1e-6:
            raise SystemExit(f"the exported model reacts to the {len(drop)} dropped columns by {masked_gain}: refusing to finish")

    torch.save({"model": fitted["state"], "observation_hash": pool["observationHash"], "hidden": hidden,
                "epoch": fitted["best_epoch"], "target": args.target}, os.path.join(args.out, "model.pt"))
    metrics = {"rows_train": train_count, "rows_val": val_count, "target": args.target,
               "games": int(len(np.unique(pool["game"]))), "label_mean": round(fitted["label_mean"], 4),
               # The training config is part of the artifact: without it a comparison is reconstructed from memory, which
               # is exactly how the batch size stayed at 4096 for months.
               "config": {"batch": args.batch, "epochs": args.epochs, "lr": args.lr, "optimizer": args.optimizer,
                          "momentum": args.momentum, "weight_decay": args.weight_decay, "seed": args.seed,
                          "rows_per_game": args.rows_per_game, "games_limit": args.games_limit,
                          "include_afterstates": args.include_afterstates, "scale": args.scale, "clip": args.clip,
                          "target_clip": float(args.target_clip), "margin_scale": float(args.margin_scale),
                          "val_fraction": float(args.val_fraction), "drop_prefix": args.drop_prefix,
                          "drop_hand_identity": bool(args.drop_hand_identity), "drop_hand_all": bool(args.drop_hand_all),
                          "drop_unprefixed": bool(args.drop_unprefixed),
                          "hidden": [int(x) for x in args.hidden.split(",")],
                          "cue_twins": bool(args.cue_twins), "cue_twin_weight": float(args.cue_twin_weight)},
               "constant_val_loss": round(fitted["constant_loss"], 4),
               "best_epoch": fitted["best_epoch"], "best_val_loss": round(val_loss, 4),
               # The value is a regression on the margin: the loss (MSE against the constant predictor) is the objective,
               # and AUC only ranks win/loss states. They move independently (same AUC 0.925, val 1.67 vs 1.33), so R2 is
               # reported next to it instead of letting a flat AUC hide a better fit.
               "val_r2": (outcome_r2 if args.target == "outcome" else
                          (round(1.0 - val_loss / fitted["constant_loss"], 4) if fitted["constant_loss"] else None)),
               "auc": round(auc_of_prediction, 4),
               "brier": round(float(np.mean((predicted - y_val) ** 2)), 4) if args.target == "outcome" else None,
               "export_check": worst, "calibration": calibration, "rows_per_game_cap": args.rows_per_game,
               "batch_probe": fitted.get("probe", []),
               "data": args.packed or args.data, "observation_hash": pool["observationHash"],
               "dropped_columns": len(drop), "masked_gain": masked_gain, "token_twins": int((pool or {}).get("twins", 0) or 0),
               "drop_hand_identity": bool(args.drop_hand_identity or args.drop_hand_all),
               "drop_hand_all": bool(args.drop_hand_all),
               "weight_by": getattr(args, "weight_by", "off"), "weight_stats": weight_stats,
               "device": fitted.get("device", str(device)),
               "seconds": round(time.time() - started, 1), "weightsSha256": meta["weightsSha256"]}
    if args.target == "outcome":
        metrics["val_pseudo_r2"] = outcome_pseudo_r2
    if args.cue_preserve_a2:
        metrics["config"]["cue_preserve_a2"] = True
        metrics["config"]["cue_preserve_weight"] = float(args.cue_preserve_weight)
    metrics["cue_twins"] = cue_twin_metrics
    if public_metrics is not None:
        metrics.update(public_metrics)
    if args.cue_preserve_a2:
        metrics["cue_preserve"] = cue_preserve_metrics
    # THE INTERVENTION IS PART OF THE ARTEFACT (review 31): without these three fields a 2 000-game minimal fine-tune is
    # indistinguishable from a from-scratch 2 000-game member, and the gate refused the served player's own value_1 for
    # being "2 000 games". `frozen_delta_max` is measured, not claimed: it is the max |delta| over every tensor the
    # declared columns did NOT touch, and it must be exactly 0.0 for the volume to be inherited from the parent.
    # 13/12: the block referenced `init_from`, `train_columns`, `frozen` and `model`, none of which exist in main - every
    # training run since commit 66937197 died HERE, after writing the weights and before writing train_metrics.json (the
    # zero lineage's first trio was the run that found it). The parent's export is read back by `load_exported_value`.
    init_from = args.init_from or None
    train_columns = column_indices(args.names, args.train_columns)
    if init_from:
        with open(os.path.join(init_from, "weights.bin"), "rb") as handle:
            source_sha = hashlib.sha256(handle.read()).hexdigest()
        metrics["init_from"] = {"path": init_from, "weights_sha256": source_sha}
        if train_columns:
            source, _ = load_exported_value(init_from)
            metrics["train_columns"] = args.train_columns
            metrics["frozen_delta_max"] = frozen_delta_max(params, source, train_columns)
    with open(os.path.join(args.out, "train_metrics.json"), "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=1)
    with open(os.path.join(args.out, "history.json"), "w", encoding="utf-8") as f:
        json.dump(history, f, indent=1)
    print(json.dumps({k: v for k, v in metrics.items() if k != "calibration"}, indent=1), flush=True)
    print(json.dumps(metrics["calibration"], indent=1), flush=True)
    if fitted.get("probe"):
        print("BATCH PROBE (epoch 1): batch, loss, distinct games, label mean, row's game, batch auc", flush=True)
        for row in fitted["probe"]:
            print(f"  {row['batch']:3d}  loss {row['loss']:.4f}  games {row['games']}  "
                  f"label {row['label']:.3f}  game {row['row_game']}  auc {row['auc']}", flush=True)
        losses = [r["loss"] for r in fitted["probe"]]
        print(f"  loss mean {float(np.mean(losses)):.4f} "
              f"cv {float(np.std(losses) / max(np.mean(losses), 1e-9)):.3f}", flush=True)
    print(f"VAL mse {metrics['best_val_loss']:.4f} (constant {metrics['constant_val_loss']:.4f}) "
          f"R2 {metrics['val_r2']} auc {metrics['auc']} epoch {metrics['best_epoch']}", flush=True)
    if args.cue_preserve_a2:
        elapsed_s = time.time() - started
        peak_mb = 0.0
        try:
            if device.type == "cuda" and torch.cuda.is_available():
                peak_mb = float(torch.cuda.max_memory_allocated()) / (1024.0 * 1024.0)
            else:
                try:
                    import psutil
                    peak_mb = float(psutil.Process().memory_info().rss) / (1024.0 * 1024.0)
                except Exception:
                    peak_mb = 0.0
        except Exception:
            peak_mb = 0.0
        print(preserve_timing_line(cue_preserve_metrics["batches"],
                                   cue_preserve_metrics["active_cues_nonzero"],
                                   cue_preserve_metrics["active_cue_terms"],
                                   cue_preserve_metrics["active_cue_rows"],
                                   elapsed_s, peak_mb), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
