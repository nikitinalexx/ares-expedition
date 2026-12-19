"""Fine-tune ONLY the STANDARD_ACTION policy head on round-22 paired STOP/ACT continuous labels.

Target: t = clip(delta / tau, -clip_t, clip_t), p = sigmoid(t); z = logit(stopIndex) - logit(deployedChosenIndex)
over the real `count` candidates; loss = mean(softplus(z) - p * z) over TRAIN states. Best epoch selected by lowest
VAL loss only; TEST is never used in training/selection. The other 13 policy heads are copied byte-identically;
modelHash/schemaHash/obsSize/candFeatures/hidden/clip/weightsCount and the prev chain are preserved.
All output is built in a C: staging sibling directory and atomically moved to --out only after checks pass.
"""
import argparse
import hashlib
import json
import math
import os
import shutil
import sys
import time

import numpy as np
import torch
from torch import nn

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import adv_label_common as common  # noqa: E402
import phase_model  # noqa: E402

CLIP = 5.0
EXPECTED_WEIGHTS_COUNT = 369157
MODEL_HASH = "cb4435f2c565373b"
SCHEMA_HASH = "0d05f00f83333ee9"


def check_c_out(path):
    if not isinstance(path, str) or not os.path.isabs(path):
        raise SystemExit("train_adv_policy: --out must be an absolute C: path, got %r" % path)
    norm = os.path.normpath(path).replace("\\", "/")
    if not norm.lower().startswith("c:/") or "/../" in ("/" + norm.lower() + "/"):
        raise SystemExit("train_adv_policy: --out must be a canonical C: path, got %s" % norm)
    return norm


class StopHead(nn.Module):
    def __init__(self, obs_size, cand_features, hidden, mean, std, clip=CLIP):
        super().__init__()
        h1, h2 = hidden
        self.clip = float(clip)
        self.register_buffer("mean", torch.as_tensor(np.asarray(mean, dtype=np.float32)))
        self.register_buffer("std", torch.as_tensor(np.asarray(std, dtype=np.float32)))
        self.obs_layer = nn.Linear(obs_size, h1)
        self.cand_layer = nn.Linear(cand_features, h1, bias=False)
        self.mid = nn.Linear(h1, h2)
        self.out = nn.Linear(h2, 1)

    def forward(self, obs, cands):
        z = torch.clamp((obs - self.mean) / self.std, -self.clip, self.clip)
        a = self.obs_layer(z)
        h1 = torch.relu(a.unsqueeze(1) + self.cand_layer(cands))
        h2 = torch.relu(self.mid(h1))
        return self.out(h2).squeeze(-1)


def heads_tree_hash(policy_root):
    h = hashlib.sha256()
    names = sorted(d for d in os.listdir(policy_root)
                   if os.path.isdir(os.path.join(policy_root, d)))
    for name in names:
        root = os.path.join(policy_root, name)
        for base, dirs, files in os.walk(root):
            dirs.sort()
            for fn in sorted(files):
                fp = os.path.join(base, fn)
                rel = os.path.relpath(fp, policy_root).replace("\\", "/")
                h.update(rel.encode("utf-8"))
                with open(fp, "rb") as fh:
                    h.update(fh.read())
    return h.hexdigest()


def load_parent_head(parent_root):
    head_dir = os.path.join(parent_root, "STANDARD_ACTION")
    meta, params = phase_model.load_exported(head_dir)
    if meta.get("decisionType") != "STANDARD_ACTION":
        raise SystemExit("train_adv_policy: parent head decisionType mismatch: %r" % meta.get("decisionType"))
    checks = {"obsSize": 1282, "candFeatures": 20, "hidden": [256, 128], "weightsCount": EXPECTED_WEIGHTS_COUNT}
    for key, want in checks.items():
        if meta.get(key) != want:
            raise SystemExit("train_adv_policy: parent meta %s=%r != %r" % (key, meta.get(key), want))
    if int(meta.get("clip", -1) * 1000) != int(CLIP * 1000):
        raise SystemExit("train_adv_policy: parent clip %r != %r" % (meta.get("clip"), CLIP))
    if meta.get("schemaHash") != SCHEMA_HASH or meta.get("modelHash") != MODEL_HASH:
        raise SystemExit("train_adv_policy: parent schemaHash/modelHash mismatch")
    return meta, params, head_dir


def collate(rows, indices):
    indices = np.asarray(indices, dtype=np.int64)
    obs = np.stack([rows[int(i)]["observation"] for i in indices]).astype(np.float32)
    counts = np.asarray([rows[int(i)]["count"] for i in indices], dtype=np.int64)
    maxc = int(counts.max())
    cands = np.zeros((len(indices), maxc, common.CAND_FEATURES), dtype=np.float32)
    for b, i in enumerate(indices):
        r = rows[int(i)]
        cands[b, :r["count"]] = np.asarray(r["menuFeatures"], dtype=np.float32)
    return (torch.from_numpy(obs), torch.from_numpy(cands), counts,
            np.asarray([rows[int(i)]["stopIndex"] for i in indices], dtype=np.int64),
            np.asarray([rows[int(i)]["deployedChosenIndex"] for i in indices], dtype=np.int64))


def soft_targets(rows, indices, tau=common.TAU, clip_t=common.CLIP_T):
    deltas = common.deltas([rows[int(i)] for i in indices])
    ts = []
    for d in deltas:
        t, _ = common.continuous_target(float(d), tau, clip_t)
        ts.append(t)
    t_arr = np.asarray(ts, dtype=np.float64)
    p_arr = 1.0 / (1.0 + np.exp(-t_arr))
    return t_arr, p_arr


def ce_loss(model, obs, cands, stop_idx, dep_idx, p_targets):
    logits = model(obs, cands)
    batch = torch.arange(len(stop_idx), device=logits.device)
    z = logits[batch, torch.as_tensor(stop_idx, dtype=torch.long, device=logits.device)] \
        - logits[batch, torch.as_tensor(dep_idx, dtype=torch.long, device=logits.device)]
    p = torch.as_tensor(np.asarray(p_targets, dtype=np.float32), dtype=logits.dtype, device=logits.device)
    loss = torch.nn.functional.softplus(z) - p * z
    if not torch.isfinite(loss).all():
        raise SystemExit("train_adv_policy: non-finite loss")
    return loss.mean()


def eval_loss(model, rows, indices, tau=common.TAU, clip_t=common.CLIP_T):
    indices = np.asarray(indices, dtype=np.int64)
    if len(indices) == 0:
        raise SystemExit("train_adv_policy: empty evaluation split")
    _, p_targets = soft_targets(rows, indices, tau, clip_t)
    model.eval()
    total, count = 0.0, 0
    with torch.no_grad():
        for start in range(0, len(indices), 128):
            take = indices[start:start + 128]
            obs, cands, _counts, stop_idx, dep_idx = collate(rows, take)
            p = p_targets[start:start + 128]
            loss = ce_loss(model, obs, cands, stop_idx, dep_idx, p)
            total += float(loss.detach()) * len(take)
            count += len(take)
    return total / max(1, count)


def parent_scores(params, meta, row):
    obs = np.asarray(row["observation"], dtype=np.float64)
    cands = np.asarray(row["menuFeatures"], dtype=np.float64)
    if cands.shape != (int(row["count"]), common.CAND_FEATURES):
        raise SystemExit("train_adv_policy: parent score candidate shape mismatch")
    return np.asarray(phase_model.numpy_forward(params, float(meta.get("clip", CLIP)), obs, cands),
                      dtype=np.float64)


def parent_val_loss(params, meta, rows, indices, tau=common.TAU, clip_t=common.CLIP_T):
    indices = np.asarray(indices, dtype=np.int64)
    if len(indices) == 0:
        raise SystemExit("train_adv_policy: empty VAL split")
    _, p_targets = soft_targets(rows, indices, tau, clip_t)
    total = 0.0
    for k, i in enumerate(indices):
        r = rows[int(i)]
        logits = parent_scores(params, meta, r)
        stop = int(r["stopIndex"])
        dep = int(r["deployedChosenIndex"])
        if not (0 <= stop < r["count"] and 0 <= dep < r["count"]):
            raise SystemExit("train_adv_policy: target index outside real count")
        z = float(logits[stop] - logits[dep])
        p = float(p_targets[k])
        total += float(np.logaddexp(0.0, z) - p * z)
    return total / len(indices)


def predict_stop_parent(params, meta, rows, indices, tau=common.TAU, clip_t=common.CLIP_T):
    preds = []
    for i in indices:
        r = rows[int(i)]
        logits = parent_scores(params, meta, r)
        if not np.isfinite(logits).all():
            raise SystemExit("train_adv_policy: non-finite parent logits")
        pick = int(np.argmax(logits))
        preds.append(bool(pick == int(r["stopIndex"])))
    return np.asarray(preds, dtype=bool)


def train_and_export(args):
    out = check_c_out(args.out)
    if os.path.exists(out):
        raise SystemExit("train_adv_policy: output exists (refusing overwrite): %s" % out)
    try:
        tau, clip_t = common.check_tau_clip(args.tau, args.clip_t)
    except ValueError as error:
        raise SystemExit("train_adv_policy: %s" % error)
    if args.epochs < 1 or args.batch < 1 or not math.isfinite(args.lr) or args.lr <= 0 \
            or not math.isfinite(args.weight_decay) or args.weight_decay < 0:
        raise SystemExit("train_adv_policy: invalid training arguments")
    if not os.path.isdir(args.parent):
        raise SystemExit("train_adv_policy: parent policy root not found: %s" % args.parent)
    if not os.path.exists(args.labels):
        raise SystemExit("train_adv_policy: labels not found: %s" % args.labels)
    try:
        with open(args.labels, encoding="utf-8") as handle:
            raw_rows = json.load(handle)
        rows = common.validate_rows(raw_rows, expected_worlds=common.WORLDS, expected_type="STANDARD_ACTION")
    except (ValueError, KeyError, TypeError, common.ValidationError) as error:
        print("train_adv_policy: VOID invalid labels: %s" % error, flush=True)
        return 1
    meta, parent_params, head_dir = load_parent_head(args.parent)
    manifest = common.split_manifest(rows)
    splits = common.split_indices(rows)
    train_idx, val_idx, test_idx = splits["train"], splits["val"], splits["test"]
    if len(train_idx) == 0 or len(val_idx) == 0 or len(test_idx) == 0:
        print("train_adv_policy: VOID empty split train/val/test=%d/%d/%d"
              % (len(train_idx), len(val_idx), len(test_idx)), flush=True)
        return 1
    labels_report = {}
    for name, idx in (("train", train_idx), ("val", val_idx), ("test", test_idx)):
        deltas = common.deltas([rows[int(i)] for i in idx])
        ts = np.clip(deltas / tau, -clip_t, clip_t)
        labels_report[name] = {
            "rows": int(len(idx)), "delta_mean": float(np.mean(deltas)),
            "delta_sd": float(np.std(deltas, ddof=1)) if len(deltas) > 1 else 0.0,
            "positive_stop_delta_gt_2": int(np.sum(deltas > common.POSITIVE_STOP_DELTA)),
            "saturation_share_abs_delta_gt_6": float(np.mean(np.abs(deltas) > common.SATURATION_ABS_DELTA)),
            "t_mean": float(np.mean(ts)), "p_mean": float(np.mean(1.0 / (1.0 + np.exp(-ts)))),
        }
    # TEST consistency check only (rows are filtered to deployed non-STOP): parent must predict non-STOP on every TEST state.
    if predict_stop_parent(parent_params, meta, rows, test_idx, tau, clip_t).any():
        print("train_adv_policy: VOID parent predicts STOP on at least one TEST state", flush=True)
        return 1
    parent_val = parent_val_loss(parent_params, meta, rows, val_idx, tau, clip_t)
    parent_heads_hash = heads_tree_hash(args.parent)
    parent_other_dirs = sorted(d for d in os.listdir(args.parent)
                               if os.path.isdir(os.path.join(args.parent, d)) and d != "STANDARD_ACTION")
    if len(parent_other_dirs) != 13:
        raise SystemExit("train_adv_policy: parent must carry exactly 13 non-target head dirs, found %d"
                         % len(parent_other_dirs))

    torch.manual_seed(int(args.seed))
    np.random.seed(int(args.seed))
    try:
        torch.use_deterministic_algorithms(True)
    except Exception:
        pass
    torch.set_num_threads(max(1, min(4, os.cpu_count() or 1)))
    mean32 = np.asarray(parent_params["mean"], dtype=np.float32)
    std32 = np.asarray(parent_params["std"], dtype=np.float32)
    model = StopHead(int(meta["obsSize"]), int(meta["candFeatures"]), meta["hidden"], mean32, std32,
                     float(meta.get("clip", CLIP))).cpu()
    with torch.no_grad():
        model.obs_layer.weight.copy_(torch.as_tensor(parent_params["w_obs"], dtype=torch.float32))
        model.obs_layer.bias.copy_(torch.as_tensor(parent_params["b_obs"], dtype=torch.float32))
        model.cand_layer.weight.copy_(torch.as_tensor(parent_params["w_cand"], dtype=torch.float32))
        model.mid.weight.copy_(torch.as_tensor(parent_params["w_mid"], dtype=torch.float32))
        model.mid.bias.copy_(torch.as_tensor(parent_params["b_mid"], dtype=torch.float32))
        model.out.weight.copy_(torch.as_tensor(parent_params["w_out"], dtype=torch.float32).reshape(1, -1))
        model.out.bias.copy_(torch.as_tensor(parent_params["b_out"], dtype=torch.float32).reshape(-1)[:1])
    for _name, buf in model.named_buffers():
        buf.requires_grad_(False)
    optimizer = torch.optim.Adam([p for p in model.parameters() if p.requires_grad], lr=args.lr,
                                 weight_decay=args.weight_decay)
    batch = min(int(args.batch), len(train_idx))
    history = []
    best = {"val_loss": float("inf"), "epoch": 0, "state": None}
    started = time.time()
    for epoch in range(1, int(args.epochs) + 1):
        model.train()
        rng = np.random.RandomState(int(args.seed) + epoch)
        perm = train_idx[rng.permutation(len(train_idx))]
        total_loss, seen = 0.0, 0
        for start in range(0, len(perm), batch):
            take = perm[start:start + batch]
            obs, cands, _counts, stop_idx, dep_idx = collate(rows, take)
            _t, p = soft_targets(rows, take, tau, clip_t)
            loss = ce_loss(model, obs, cands, stop_idx, dep_idx, p)
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            total_loss += float(loss.detach()) * len(take)
            seen += len(take)
        train_ce = total_loss / max(1, seen)
        val_loss = eval_loss(model, rows, val_idx, tau, clip_t)
        if not math.isfinite(train_ce) or not math.isfinite(val_loss):
            raise SystemExit("train_adv_policy: non-finite epoch loss")
        history.append({"epoch": epoch, "train_loss": float(train_ce), "val_loss": float(val_loss)})
        print(json.dumps({"epoch": epoch, "train_loss": round(train_ce, 6),
                          "val_loss": round(val_loss, 6)}), flush=True)
        if val_loss < best["val_loss"]:
            best = {"val_loss": float(val_loss), "epoch": epoch,
                    "state": {k: v.detach().clone() for k, v in model.state_dict().items()}}
    if best["state"] is None:
        raise SystemExit("train_adv_policy: no finite validation epoch")
    model.load_state_dict(best["state"])
    if not (np.array_equal(model.mean.numpy(), mean32) and np.array_equal(model.std.numpy(), std32)):
        raise SystemExit("train_adv_policy: frozen parent mean/std buffers changed")
    export_params = {
        "mean": mean32.copy(), "std": std32.copy(),
        "w_obs": model.obs_layer.weight.detach().numpy().astype(np.float32),
        "b_obs": model.obs_layer.bias.detach().numpy().astype(np.float32),
        "w_cand": model.cand_layer.weight.detach().numpy().astype(np.float32),
        "w_mid": model.mid.weight.detach().numpy().astype(np.float32),
        "b_mid": model.mid.bias.detach().numpy().astype(np.float32),
        "w_out": model.out.weight.detach().numpy().reshape(-1).astype(np.float32),
        "b_out": model.out.bias.detach().numpy().astype(np.float32),
    }
    raw_weights = b"".join(np.asarray(export_params[name], dtype="<f4").reshape(-1).tobytes()
                           for name, _shape in phase_model.weight_layout(int(meta["obsSize"]),
                                                                         int(meta["candFeatures"]),
                                                                         meta["hidden"]))
    new_sha = hashlib.sha256(raw_weights).hexdigest()
    if new_sha == meta.get("weightsSha256"):
        raise SystemExit("train_adv_policy: target weights identical to parent (no-op)")
    # Reference rows from VAL only, never TEST.
    ref_idx = val_idx[:min(4, len(val_idx))]
    reference_rows = [rows[int(i)] for i in ref_idx]
    ref_inputs = [r["observation"].tolist() for r in reference_rows]
    ref_candidates = [np.asarray(r["menuFeatures"], dtype=np.float64).tolist() for r in reference_rows]
    ref_logits = [phase_model.numpy_forward(export_params, float(meta.get("clip", CLIP)),
                                            np.asarray(r["observation"], dtype=np.float64),
                                            np.asarray(r["menuFeatures"], dtype=np.float64)).tolist()
                  for r in reference_rows]
    reference = {"inputs": ref_inputs, "candidates": ref_candidates, "logits": ref_logits}

    parent_dir = os.path.dirname(out)
    if not os.path.isdir(parent_dir):
        os.makedirs(parent_dir, exist_ok=True)
    staging = out + ".tmp"
    if os.path.exists(staging):
        raise SystemExit("train_adv_policy: staging dir exists (refusing overwrite): %s" % staging)
    os.makedirs(staging, exist_ok=False)
    moved = False
    try:
        for name in parent_other_dirs:
            shutil.copytree(os.path.join(args.parent, name), os.path.join(staging, name))
            for base, dirs, files in os.walk(os.path.join(args.parent, name)):
                dirs.sort()
                for fn in sorted(files):
                    src = os.path.join(base, fn)
                    rel = os.path.relpath(src, args.parent)
                    dst = os.path.join(staging, rel)
                    if not os.path.exists(dst):
                        raise SystemExit("train_adv_policy: copied head missing %s" % rel)
                    with open(src, "rb") as f1, open(dst, "rb") as f2:
                        if f1.read() != f2.read():
                            raise SystemExit("train_adv_policy: non-target head %s not byte-identical" % name)
        head_out = os.path.join(staging, "STANDARD_ACTION")
        export_meta = phase_model.export_from_arrays(head_out, meta["schemaHash"], int(meta["obsSize"]),
                                                     int(meta["candFeatures"]), list(meta["hidden"]),
                                                     float(meta.get("clip", CLIP)), export_params, reference,
                                                     decision_type="STANDARD_ACTION", model_hash_value=meta["modelHash"])
        if export_meta.get("modelHash") != MODEL_HASH or export_meta.get("schemaHash") != SCHEMA_HASH:
            raise SystemExit("train_adv_policy: modelHash/schemaHash not preserved")
        if int(export_meta.get("weightsCount", -1)) != EXPECTED_WEIGHTS_COUNT:
            raise SystemExit("train_adv_policy: weightsCount changed")
        if export_meta.get("weightsSha256") == meta.get("weightsSha256"):
            raise SystemExit("train_adv_policy: exported weights identical to parent")
        loaded_meta, loaded_params = phase_model.load_exported(head_out)
        if loaded_meta.get("decisionType") != "STANDARD_ACTION" or loaded_meta.get("modelHash") != MODEL_HASH:
            raise SystemExit("train_adv_policy: reloaded head contract mismatch")
        worst = 0.0
        with torch.no_grad():
            model.eval()
            for k, r in enumerate(reference_rows):
                obs_t = torch.as_tensor(np.asarray(r["observation"], dtype=np.float32))[None, :]
                cand_t = torch.as_tensor(np.asarray(r["menuFeatures"], dtype=np.float32))[None, :, :]
                torch_logits = model(obs_t, cand_t)[0].numpy().astype(np.float64)
                numpy_logits = phase_model.numpy_forward(loaded_params, float(meta.get("clip", CLIP)),
                                                         np.asarray(r["observation"], dtype=np.float64),
                                                         np.asarray(r["menuFeatures"], dtype=np.float64))
                worst = max(worst, float(np.max(np.abs(torch_logits - numpy_logits))))
                worst = max(worst, float(np.max(np.abs(numpy_logits - np.asarray(ref_logits[k])))))
        if worst > 1e-4:
            raise SystemExit("train_adv_policy: export forward mismatch %.3g" % worst)
        candidate_heads_hash = heads_tree_hash(staging)
        if candidate_heads_hash == parent_heads_hash:
            raise SystemExit("train_adv_policy: candidate heads tree identical to parent")
        parent_info = {}
        info_path = os.path.join(args.parent, "MODEL_INFO.json")
        if os.path.exists(info_path):
            with open(info_path, encoding="utf-8") as handle:
                parent_info = json.load(handle)
        counts = {"train": int(len(train_idx)), "val": int(len(val_idx)), "test": int(len(test_idx))}
        model_info = {
            "trainer": "train_adv_policy",
            "target": "continuous binary STOP-vs-deployed ACT logistic (softplus(z)-p*z)",
            "objective": "continuous_paired_cf_ce",
            "type": "STANDARD_ACTION", "decision_type": "STANDARD_ACTION",
            "data": args.labels, "base": args.parent, "fine_tuned_from": head_dir,
            "prev": parent_info.get("prev"),
            "chain_note": "within-lap STANDARD_ACTION head refinement; prev preserved so laps()/lineage cycle stays 9",
            "schemaHash": meta["schemaHash"], "modelHash": meta["modelHash"],
            "tau": tau, "clip_t": clip_t, "epochs": int(args.epochs), "best_epoch": best["epoch"],
            "lr": args.lr, "weight_decay": args.weight_decay, "batch": args.batch, "seed": int(args.seed),
            "split_manifest": manifest, "label_counts": counts, "label_stats": labels_report,
            "parent_val_loss": parent_val, "candidate_val_loss": best["val_loss"],
        }
        metrics = {
            "trainer": "train_adv_policy", "objective": "continuous_paired_cf_ce", "type": "STANDARD_ACTION",
            "labels": args.labels, "parent": args.parent, "out": out,
            "tau": tau, "clip_t": clip_t, "epochs": int(args.epochs), "best_epoch": best["epoch"],
            "history": history, "parent_val_loss": parent_val, "candidate_val_loss": best["val_loss"],
            "split_manifest": manifest, "label_counts": counts, "label_stats": labels_report,
            "parent_weightsSha256": meta.get("weightsSha256"), "candidate_weightsSha256": export_meta["weightsSha256"],
            "parent_heads_tree_sha256": parent_heads_hash, "candidate_heads_tree_sha256": candidate_heads_hash,
            "modelHash": export_meta.get("modelHash"), "schemaHash": export_meta.get("schemaHash"),
            "obsSize": export_meta.get("obsSize"), "candFeatures": export_meta.get("candFeatures"),
            "hidden": export_meta.get("hidden"), "clip": export_meta.get("clip"),
            "weightsCount": export_meta.get("weightsCount"),
            "parent_mean_std_preserved": True, "non_target_heads_byte_identical": True,
            "args": {"seed": int(args.seed), "epochs": int(args.epochs), "lr": args.lr,
                     "weight_decay": args.weight_decay, "batch": int(args.batch), "tau": tau, "clip_t": clip_t},
            "seconds": round(time.time() - started, 1),
        }
        with open(os.path.join(staging, "MODEL_INFO.json"), "w", encoding="utf-8") as handle:
            json.dump(model_info, handle, indent=1)
        with open(os.path.join(staging, "adv_metrics.json"), "w", encoding="utf-8") as handle:
            json.dump(metrics, handle, indent=1)
        with open(os.path.join(staging, "DONE"), "w", encoding="utf-8") as handle:
            handle.write("train_adv_policy complete\n")
        if os.path.exists(os.path.join(staging, "ce_metrics.json")):
            raise SystemExit("train_adv_policy: stale ce_metrics.json in output")
        if os.path.exists(out):
            raise SystemExit("train_adv_policy: output appeared during training: %s" % out)
        os.rename(staging, out)
        moved = True
        print("[TRAIN-ADV] out=%s best_epoch=%d val_loss=%.6f parent_val_loss=%.6f weights=%s"
              % (out, best["epoch"], best["val_loss"], parent_val, export_meta["weightsSha256"][:16]), flush=True)
        return 0
    finally:
        if not moved and os.path.isdir(staging):
            shutil.rmtree(staging, ignore_errors=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--labels", required=True)
    parser.add_argument("--parent", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--epochs", type=int, default=6)
    parser.add_argument("--lr", type=float, default=1e-4)
    parser.add_argument("--weight-decay", type=float, default=1e-2)
    parser.add_argument("--batch", type=int, default=64)
    parser.add_argument("--tau", type=float, default=common.TAU)
    parser.add_argument("--clip-t", type=float, default=common.CLIP_T)
    args = parser.parse_args()
    from plan_gate import require_launch_gate
    require_launch_gate(" ".join(sys.argv))
    return train_and_export(args)


if __name__ == "__main__":
    sys.exit(main())
