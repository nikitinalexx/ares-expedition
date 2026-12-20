"""Round 23: fine-tune ONLY the STANDARD_ACTION policy head on matched V-STOP binary labels."""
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
import vstop_common as common  # noqa: E402
import phase_model  # noqa: E402

CLIP = 5.0
LOCKED_SEED = 1
LOCKED_EPOCHS = 10
LOCKED_LR = 1e-3
LOCKED_WD = 1e-2
LOCKED_BATCH = 64
METRICS_TYPE = "vstop_policy_metrics"


def check_c_out(path):
    if not isinstance(path, str) or not os.path.isabs(path):
        raise SystemExit("train_vstop_policy: --out must be an absolute C: path, got %r" % path)
    raw = path.replace("\\", "/")
    if any(part == ".." for part in raw.split("/")):
        raise SystemExit("train_vstop_policy: --out escapes via '..'")
    norm = os.path.normpath(path).replace("\\", "/")
    if not norm.lower().startswith("c:/"):
        raise SystemExit("train_vstop_policy: --out must be a canonical C: path, got %s" % norm)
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
    names = sorted(d for d in os.listdir(policy_root) if os.path.isdir(os.path.join(policy_root, d)))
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
        raise SystemExit("train_vstop_policy: parent decisionType mismatch")
    for key, want in (("obsSize", 1282), ("candFeatures", 20), ("hidden", [256, 128]),
                      ("weightsCount", common.EXPECTED_WEIGHTS_COUNT)):
        if meta.get(key) != want:
            raise SystemExit("train_vstop_policy: parent %s=%r != %r" % (key, meta.get(key), want))
    if abs(float(meta.get("clip", -1)) - CLIP) > 1e-9 or meta.get("schemaHash") != common.SCHEMA_HASH \
            or meta.get("modelHash") != common.MODEL_HASH:
        raise SystemExit("train_vstop_policy: parent clip/schemaHash/modelHash mismatch")
    return meta, params, head_dir


def collate(rows, indices):
    indices = np.asarray(indices, dtype=np.int64)
    obs = np.stack([rows[int(i)]["observation"] for i in indices]).astype(np.float32)
    counts = np.asarray([int(rows[int(i)]["count"]) for i in indices], dtype=np.int64)
    maxc = int(counts.max())
    cands = np.zeros((len(indices), maxc, common.CAND_FEATURES), dtype=np.float32)
    stop = np.asarray([int(rows[int(i)]["stopIndex"]) for i in indices], dtype=np.int64)
    best = np.asarray([int(rows[int(i)]["bestActIndex"]) for i in indices], dtype=np.int64)
    for b, i in enumerate(indices):
        r = rows[int(i)]
        if not (0 <= stop[b] < counts[b] and 0 <= best[b] < counts[b]):
            raise common.ValidationError("target index outside real count")
        cands[b, :counts[b]] = np.asarray(r["menuFeatures"], dtype=np.float32)
    y = np.asarray([1.0 if rows[int(i)]["labelStop"] else 0.0 for i in indices], dtype=np.float32)
    return torch.from_numpy(obs), torch.from_numpy(cands), torch.from_numpy(stop), torch.from_numpy(best), y


def pair_loss(model, obs, cands, stop_idx, best_idx, y):
    logits = model(obs, cands)
    batch = torch.arange(len(stop_idx), device=logits.device)
    z = logits[batch, torch.as_tensor(stop_idx, dtype=torch.long, device=logits.device)] \
        - logits[batch, torch.as_tensor(best_idx, dtype=torch.long, device=logits.device)]
    yt = torch.as_tensor(y, dtype=logits.dtype, device=logits.device)
    loss = torch.nn.functional.softplus(z) - yt * z
    if not torch.isfinite(loss).all():
        raise SystemExit("train_vstop_policy: non-finite loss")
    return loss.mean()


def eval_loss(model, rows, indices):
    indices = np.asarray(indices, dtype=np.int64)
    if len(indices) == 0:
        raise SystemExit("train_vstop_policy: empty split")
    model.eval()
    total, count = 0.0, 0
    with torch.no_grad():
        for start in range(0, len(indices), 128):
            take = indices[start:start + 128]
            obs, cands, stop, best, y = collate(rows, take)
            loss = pair_loss(model, obs, cands, stop, best, y)
            total += float(loss.detach()) * len(take)
            count += len(take)
    return total / max(1, count)


def parent_scores(params, meta, row):
    logits = np.asarray(phase_model.numpy_forward(params, float(meta.get("clip", CLIP)),
                                                  np.asarray(row["observation"], dtype=np.float64),
                                                  np.asarray(row["menuFeatures"], dtype=np.float64)), dtype=np.float64)
    if not np.isfinite(logits).all():
        raise common.ValidationError("non-finite parent logits")
    return logits


def parent_val_metrics(params, meta, rows, indices):
    total = 0.0
    stop_pred = 0
    n = len(indices)
    for i in indices:
        r = rows[int(i)]
        logits = parent_scores(params, meta, r)
        stop = int(r["stopIndex"])
        best = int(r["bestActIndex"])
        if not (0 <= stop < int(r["count"]) and 0 <= best < int(r["count"])):
            raise common.ValidationError("target index bounds")
        z = float(logits[stop] - logits[best])
        y = 1.0 if r["labelStop"] else 0.0
        total += float(np.logaddexp(0.0, z) - y * z)
        if int(np.argmax(logits)) == stop:
            stop_pred += 1
    return total / max(1, n), stop_pred, n


def predict_parent_stop(params, meta, rows, indices):
    count = 0
    for i in indices:
        r = rows[int(i)]
        logits = parent_scores(params, meta, r)
        if int(np.argmax(logits)) == int(r["stopIndex"]):
            count += 1
    return count


def train_and_export(args):
    out = check_c_out(args.out)
    if os.path.exists(out):
        raise SystemExit("train_vstop_policy: output exists (refusing overwrite): %s" % out)
    if int(args.seed) != LOCKED_SEED or int(args.epochs) != LOCKED_EPOCHS \
            or abs(float(args.lr) - LOCKED_LR) > 1e-12 or abs(float(args.weight_decay) - LOCKED_WD) > 1e-12 \
            or int(args.batch) != LOCKED_BATCH:
        raise SystemExit("train_vstop_policy: hyperparameters are locked to seed=1 epochs=10 lr=1e-3 "
                         "weight_decay=1e-2 batch=64")
    if not os.path.isdir(args.parent):
        raise SystemExit("train_vstop_policy: parent policy root not found: %s" % args.parent)
    if not os.path.exists(args.labels):
        raise SystemExit("train_vstop_policy: labels not found: %s" % args.labels)
    try:
        with open(args.labels, encoding="utf-8") as handle:
            doc = json.load(handle)
        common.validate_labels(doc)
    except (ValueError, KeyError, TypeError, common.ValidationError) as error:
        print("train_vstop_policy: VOID invalid labels: %s" % error, flush=True)
        return 1
    preflight_path = getattr(args, "preflight", "C:/ares/tmp/coplan22/parentstop_preflight.json")
    try:
        with open(preflight_path, encoding="utf-8") as handle:
            preflight_doc = json.load(handle)
        pre_policy = common.validate_preflight(preflight_doc)
    except (OSError, ValueError, KeyError, common.ValidationError) as error:
        raise SystemExit("train_vstop_policy: invalid/missing preflight %s: %s" % (preflight_path, error))
    rows = doc["rows"]
    manifest = common.split_manifest(rows)
    splits = common.split_indices(rows)
    train_idx, val_idx, test_idx = splits["train"], splits["val"], splits["test"]
    if len(train_idx) == 0 or len(val_idx) == 0 or len(test_idx) == 0:
        print("train_vstop_policy: VOID empty split", flush=True)
        return 1
    meta, parent_params, head_dir = load_parent_head(args.parent)
    # VAL consistency check: parent first-max STOP rate must be <= preflight tolerance.
    parent_val_stop_count = predict_parent_stop(parent_params, meta, rows, val_idx)
    parent_val_stop_rate = parent_val_stop_count / float(len(val_idx))
    if parent_val_stop_rate > pre_policy["tolerance"]:
        print("train_vstop_policy: VOID parent VAL STOP rate %.6f > tol %.6f"
              % (parent_val_stop_rate, pre_policy["tolerance"]), flush=True)
        return 1
    parent_val = parent_val_metrics(parent_params, meta, rows, val_idx)[0]
    parent_heads_hash = heads_tree_hash(args.parent)
    other_dirs = sorted(d for d in os.listdir(args.parent)
                        if os.path.isdir(os.path.join(args.parent, d)) and d != "STANDARD_ACTION")
    if len(other_dirs) != 13:
        raise SystemExit("train_vstop_policy: parent must carry exactly 13 non-target head dirs, found %d"
                         % len(other_dirs))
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
            obs, cands, stop, best_idx, y = collate(rows, take)
            loss = pair_loss(model, obs, cands, stop, best_idx, y)
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            total_loss += float(loss.detach()) * len(take)
            seen += len(take)
        train_loss = total_loss / max(1, seen)
        val_loss = eval_loss(model, rows, val_idx)
        if not math.isfinite(train_loss) or not math.isfinite(val_loss):
            raise SystemExit("train_vstop_policy: non-finite epoch loss")
        history.append({"epoch": epoch, "train_loss": float(train_loss), "val_loss": float(val_loss)})
        print(json.dumps({"epoch": epoch, "train_loss": round(train_loss, 6),
                          "val_loss": round(val_loss, 6)}), flush=True)
        if val_loss < best["val_loss"]:
            best = {"val_loss": float(val_loss), "epoch": epoch,
                    "state": {k: v.detach().clone() for k, v in model.state_dict().items()}}
    if best["state"] is None:
        raise SystemExit("train_vstop_policy: no finite validation epoch")
    model.load_state_dict(best["state"])
    if not (np.array_equal(model.mean.numpy(), mean32) and np.array_equal(model.std.numpy(), std32)):
        raise SystemExit("train_vstop_policy: frozen parent mean/std changed")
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
                                                                         int(meta["candFeatures"]), meta["hidden"]))
    new_sha = hashlib.sha256(raw_weights).hexdigest()
    if new_sha == meta.get("weightsSha256"):
        raise SystemExit("train_vstop_policy: target weights identical to parent (no-op)")
    ref_idx = val_idx[:min(4, len(val_idx))]
    reference_rows = [rows[int(i)] for i in ref_idx]
    reference = {
        "inputs": [np.asarray(r["observation"], dtype=np.float64).tolist() for r in reference_rows],
        "candidates": [np.asarray(r["menuFeatures"], dtype=np.float64).tolist() for r in reference_rows],
        "logits": [phase_model.numpy_forward(export_params, float(meta.get("clip", CLIP)),
                                            np.asarray(r["observation"], dtype=np.float64),
                                            np.asarray(r["menuFeatures"], dtype=np.float64)).tolist()
                   for r in reference_rows],
    }
    parent_dir = os.path.dirname(out)
    if not os.path.isdir(parent_dir):
        os.makedirs(parent_dir, exist_ok=True)
    staging = out + ".tmp"
    if os.path.exists(staging):
        raise SystemExit("train_vstop_policy: staging exists (refusing overwrite): %s" % staging)
    os.makedirs(staging, exist_ok=False)
    moved = False
    try:
        for name in other_dirs:
            shutil.copytree(os.path.join(args.parent, name), os.path.join(staging, name))
            for base, dirs, files in os.walk(os.path.join(args.parent, name)):
                dirs.sort()
                for fn in sorted(files):
                    src = os.path.join(base, fn)
                    rel = os.path.relpath(src, args.parent)
                    dst = os.path.join(staging, rel)
                    with open(src, "rb") as f1, open(dst, "rb") as f2:
                        if f1.read() != f2.read():
                            raise SystemExit("train_vstop_policy: non-target head %s not byte-identical" % name)
        head_out = os.path.join(staging, "STANDARD_ACTION")
        export_meta = phase_model.export_from_arrays(head_out, meta["schemaHash"], int(meta["obsSize"]),
                                                     int(meta["candFeatures"]), list(meta["hidden"]),
                                                     float(meta.get("clip", CLIP)), export_params, reference,
                                                     decision_type="STANDARD_ACTION",
                                                     model_hash_value=common.MODEL_HASH)
        if export_meta.get("modelHash") != common.MODEL_HASH or export_meta.get("schemaHash") != common.SCHEMA_HASH:
            raise SystemExit("train_vstop_policy: export modelHash/schemaHash mismatch")
        if int(export_meta.get("weightsCount", -1)) != common.EXPECTED_WEIGHTS_COUNT:
            raise SystemExit("train_vstop_policy: export weightsCount mismatch")
        if export_meta.get("weightsSha256") == meta.get("weightsSha256"):
            raise SystemExit("train_vstop_policy: exported weights identical to parent")
        loaded_meta, loaded_params = phase_model.load_exported(head_out)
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
                worst = max(worst, float(np.max(np.abs(numpy_logits - np.asarray(reference["logits"][k])))))
        if worst > 1e-4:
            raise SystemExit("train_vstop_policy: export forward mismatch %.3g" % worst)
        candidate_heads_hash = heads_tree_hash(staging)
        if candidate_heads_hash == parent_heads_hash:
            raise SystemExit("train_vstop_policy: candidate heads tree identical to parent")
        parent_info = {}
        info_path = os.path.join(args.parent, "MODEL_INFO.json")
        if os.path.exists(info_path):
            with open(info_path, encoding="utf-8") as handle:
                parent_info = json.load(handle)
        split_stats = {name: common.label_metrics(rows, splits[name]) for name in ("train", "val", "test")}
        overall = common.label_metrics(rows)
        hyper = {"seed": int(args.seed), "epochs": int(args.epochs), "lr": float(args.lr),
                 "weight_decay": float(args.weight_decay), "batch": int(args.batch)}
        model_info = {
            "trainer": "train_vstop_policy", "target": "binary V-STOP vs best ACT logistic",
            "objective": "binary_vstop_vs_best_act_logistic", "type": "STANDARD_ACTION",
            "decision_type": "STANDARD_ACTION", "data": args.labels, "base": args.parent,
            "fine_tuned_from": head_dir, "prev": parent_info.get("prev"),
            "chain_note": "within-lap STANDARD_ACTION head refinement; prev preserved so laps()/lineage cycle stays 9",
            "schemaHash": meta["schemaHash"], "modelHash": meta["modelHash"],
            "gap_kind": "matched_symmetric_stop", "gap_threshold": 0.0,
            "hyperparams": hyper, "split_manifest": manifest, "best_epoch": best["epoch"],
            "epochs": int(args.epochs), "lr": float(args.lr), "weight_decay": float(args.weight_decay),
            "batch": int(args.batch), "seed": int(args.seed),
            "parent_val_loss": float(parent_val), "candidate_val_loss": float(best["val_loss"]),
            "teacher_stop_share": overall["stop_share"],
        }
        metrics = {
            "type": METRICS_TYPE, "schema": 1, "trainer": "train_vstop_policy",
            "objective": "binary_vstop_vs_best_act_logistic", "labels_path": args.labels,
            "label_sha256": common.file_sha256(args.labels),
            "gap_kind": "matched_symmetric_stop", "gap_threshold": 0.0, "hyperparams": hyper,
            "split_manifest": manifest, "model": {
                "decisionType": "STANDARD_ACTION", "modelHash": export_meta.get("modelHash"),
                "schemaHash": export_meta.get("schemaHash"), "obsSize": export_meta.get("obsSize"),
                "candFeatures": export_meta.get("candFeatures"), "hidden": export_meta.get("hidden"),
                "clip": export_meta.get("clip"), "weightsCount": export_meta.get("weightsCount"),
            },
            "parent_weightsSha256": meta.get("weightsSha256"),
            "candidate_weightsSha256": export_meta["weightsSha256"],
            "parent_heads_tree_sha256": parent_heads_hash,
            "candidate_heads_tree_sha256": candidate_heads_hash,
            "non_target_heads_byte_equal": True, "frozen_mean_std_equal": True,
            "parent_val_loss": float(parent_val), "candidate_val_loss": float(best["val_loss"]),
            "history": history, "best_epoch": best["epoch"],
            "teacher": {"stop_share": overall["stop_share"], "matched_gap": overall["matched_gap"],
                        "raw_gap": overall["raw_gap"], "splits": split_stats},
            "parent_val_stop_count": int(parent_val_stop_count), "parent_val_stop_rate": float(parent_val_stop_rate),
            "preflight_baseline_mode": pre_policy["baseline_mode"], "preflight_tolerance": pre_policy["tolerance"],
            "preflight_path": preflight_path,
            "forward_equivalence_max_abs_diff": float(worst),
            "parent_heads_tree_sha256_before": parent_heads_hash,
            "seconds": round(time.time() - started, 1),
        }
        with open(os.path.join(staging, "MODEL_INFO.json"), "w", encoding="utf-8") as handle:
            json.dump(model_info, handle, indent=1)
        with open(os.path.join(staging, "vstop_metrics.json"), "w", encoding="utf-8") as handle:
            json.dump(metrics, handle, indent=1)
        with open(os.path.join(staging, "DONE"), "w", encoding="utf-8") as handle:
            handle.write("train_vstop_policy complete\n")
        if os.path.exists(os.path.join(staging, "ce_metrics.json")):
            raise SystemExit("train_vstop_policy: stale ce_metrics.json in output")
        if os.path.exists(out):
            raise SystemExit("train_vstop_policy: output appeared during training: %s" % out)
        os.rename(staging, out)
        moved = True
        print("[TRAIN-VSTOP] out=%s best_epoch=%d val_loss=%.6f parent_val_loss=%.6f weights=%s"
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
    parser.add_argument("--seed", type=int, default=LOCKED_SEED)
    parser.add_argument("--epochs", type=int, default=LOCKED_EPOCHS)
    parser.add_argument("--lr", type=float, default=LOCKED_LR)
    parser.add_argument("--weight-decay", type=float, default=LOCKED_WD)
    parser.add_argument("--batch", type=int, default=LOCKED_BATCH)
    parser.add_argument("--preflight", default="C:/ares/tmp/coplan22/parentstop_preflight.json")
    args = parser.parse_args()
    from plan_gate import require_launch_gate
    require_launch_gate(" ".join(sys.argv))
    return train_and_export(args)


if __name__ == "__main__":
    sys.exit(main())
