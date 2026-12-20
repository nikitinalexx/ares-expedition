"""Fine-tune ONLY the BUILD_CARD policy head on round-21 quality STOP/ACT counterfactual labels.

Warm-starts from the parent BUILD_CARD head, freezes parent mean/std buffers, trains CE over the `count` real
candidates only (target = stopIndex if delta>1.0 else deployedChosenIndex), selects best epoch by lowest VAL CE
(TEST never used), preserves modelHash/schemaHash/prev chain (laps 9), copies the other 13 heads byte-identically,
omits stale ce_metrics.json, and writes truthful MODEL_INFO.json + stopq_metrics.json + DONE.
"""
import argparse
import hashlib
import json
import os
import shutil
import sys
import time

import numpy as np
import torch
from torch import nn

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import phase_model  # noqa: E402
import stop_label_common as common  # noqa: E402

CLIP = 5.0


def check_c_out(path):
    if not os.path.isabs(path):
        raise SystemExit("train_stop_policy: --out must be an absolute C: path, got %r" % path)
    norm = os.path.normpath(path).replace("\\", "/")
    if not norm.lower().startswith("c:/") or "/../" in ("/" + norm.lower() + "/"):
        raise SystemExit("train_stop_policy: --out must be a canonical C: path, got %s" % norm)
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
        # obs [B, obs], cands [B, maxC, candFeatures]; padding rows are ignored by the CE mask.
        z = torch.clamp((obs - self.mean) / self.std, -self.clip, self.clip)
        a = self.obs_layer(z)
        h1 = torch.relu(a.unsqueeze(1) + self.cand_layer(cands))
        h2 = torch.relu(self.mid(h1))
        return self.out(h2).squeeze(-1)


def load_parent_head(parent_root, decision="BUILD_CARD"):
    head_dir = os.path.join(parent_root, decision)
    meta, params = phase_model.load_exported(head_dir)
    if meta.get("decisionType") != decision:
        raise SystemExit("train_stop_policy: parent head decisionType mismatch")
    return meta, params, head_dir


def build_dataset(rows):
    obs = np.asarray([r["observation"] for r in rows], dtype=np.float32)
    cands = [np.asarray(r["menuFeatures"], dtype=np.float32) for r in rows]
    counts = np.asarray([r["count"] for r in rows], dtype=np.int64)
    stop_idx = np.asarray([r["stopIndex"] for r in rows], dtype=np.int64)
    dep_idx = np.asarray([r["deployedChosenIndex"] for r in rows], dtype=np.int64)
    return obs, cands, counts, stop_idx, dep_idx


def collate(rows, indices):
    indices = np.asarray(indices, dtype=np.int64)
    obs = np.stack([rows[i]["observation"] for i in indices]).astype(np.float32)
    counts = np.asarray([rows[i]["count"] for i in indices], dtype=np.int64)
    maxc = int(counts.max())
    cands = np.zeros((len(indices), maxc, common.CAND_FEATURES), dtype=np.float32)
    for b, i in enumerate(indices):
        cands[b, :rows[i]["count"]] = np.asarray(rows[i]["menuFeatures"], dtype=np.float32)
    return torch.from_numpy(obs), torch.from_numpy(cands), counts


def ce_loss(model, obs, cands, counts, target_indices):
    logits = model(obs, cands)
    legal = np.arange(logits.shape[1])[None, :] < counts[:, None]
    legal_t = torch.from_numpy(legal).to(logits.device)
    logits = logits.masked_fill(~legal_t, -1e9)
    logp = torch.log_softmax(logits, dim=1)
    rows = torch.arange(len(target_indices), device=logits.device)
    tgt = torch.from_numpy(np.asarray(target_indices, dtype=np.int64)).to(logits.device)
    return -logp[rows, tgt].mean()


def eval_ce(model, rows, indices, targets):
    if len(indices) == 0:
        raise SystemExit("train_stop_policy: empty evaluation split")
    model.eval()
    total, count = 0.0, 0
    with torch.no_grad():
        for start in range(0, len(indices), 128):
            take = np.asarray(indices[start:start + 128], dtype=np.int64)
            obs, cands, counts = collate(rows, take)
            loss = ce_loss(model, obs, cands, counts, targets[take])
            if not torch.isfinite(loss):
                raise SystemExit("train_stop_policy: non-finite evaluation CE")
            total += float(loss.detach()) * len(take)
            count += len(take)
    return total / max(1, count)


def parent_val_ce(params, meta, rows, val_idx, targets):
    total = 0.0
    for i in val_idx:
        r = rows[int(i)]
        logits = phase_model.numpy_forward(params, float(meta.get("clip", CLIP)),
                                           np.asarray(r["observation"], dtype=np.float64),
                                           np.asarray(r["menuFeatures"], dtype=np.float64))
        logits = np.asarray(logits, dtype=np.float64)
        logits = logits - np.max(logits)
        logp = logits - np.log(np.sum(np.exp(logits)))
        total += -float(logp[int(targets[int(i)])])
    return total / max(1, len(val_idx))


def parent_stop_predictions(params, meta, rows):
    preds = []
    for r in rows:
        logits = phase_model.numpy_forward(params, float(meta.get("clip", CLIP)),
                                           np.asarray(r["observation"], dtype=np.float64),
                                           np.asarray(r["menuFeatures"], dtype=np.float64))
        idx = int(np.argmax(np.asarray(logits, dtype=np.float64)))
        preds.append(bool(idx == int(r["stopIndex"])))
    return np.asarray(preds, dtype=bool)


def train_and_export(args):
    out = check_c_out(args.out)
    if os.path.exists(out):
        raise SystemExit("train_stop_policy: output exists (refusing overwrite): %s" % out)
    try:
        threshold = common.check_threshold(args.drop_threshold)
    except ValueError as error:
        raise SystemExit("train_stop_policy: %s" % error)
    if args.stop_fraction_min < 0 or args.stop_fraction_max > 1 or args.stop_fraction_min > args.stop_fraction_max:
        raise SystemExit("train_stop_policy: invalid stop-fraction band")
    if args.epochs < 1 or args.batch < 1 or args.lr <= 0 or args.weight_decay < 0:
        raise SystemExit("train_stop_policy: invalid training arguments")
    if not os.path.isdir(args.parent):
        raise SystemExit("train_stop_policy: parent policy root not found: %s" % args.parent)
    if not os.path.exists(args.labels):
        raise SystemExit("train_stop_policy: labels not found: %s" % args.labels)
    try:
        with open(args.labels, encoding="utf-8") as handle:
            raw_rows = json.load(handle)
        rows = common.validate_rows(raw_rows, expected_worlds=8, expected_type="BUILD_CARD")
    except (ValueError, KeyError, TypeError, common.ValidationError) as error:
        print("train_stop_policy: VOID invalid labels: %s" % error, flush=True)
        return 1
    meta, parent_params, head_dir = load_parent_head(args.parent)
    if (int(meta["obsSize"]) != common.OBS_SIZE or int(meta["candFeatures"]) != common.CAND_FEATURES
            or list(meta["hidden"]) != [256, 128] or float(meta["clip"]) != CLIP):
        raise SystemExit("train_stop_policy: parent BUILD_CARD architecture mismatch: %s" % meta)
    manifest = common.split_manifest(rows)
    splits = common.split_indices(rows)
    train_idx, val_idx, test_idx = splits["train"], splits["val"], splits["test"]
    if len(train_idx) == 0 or len(val_idx) == 0 or len(test_idx) == 0:
        print("train_stop_policy: VOID empty split train/val/test=%d/%d/%d"
              % (len(train_idx), len(val_idx), len(test_idx)), flush=True)
        return 1
    quality = common.quality_stop(rows, threshold)
    targets = np.where(quality, np.asarray([r["stopIndex"] for r in rows], dtype=np.int64),
                       np.asarray([r["deployedChosenIndex"] for r in rows], dtype=np.int64)).astype(np.int64)
    train_stop_fraction = float(np.mean(quality[train_idx]))
    counts_report = {
        "train": {"rows": int(len(train_idx)), "quality_stop": int(np.sum(quality[train_idx])),
                  "fraction": train_stop_fraction},
        "val": {"rows": int(len(val_idx)), "quality_stop": int(np.sum(quality[val_idx])),
                "fraction": float(np.mean(quality[val_idx]))},
        "test": {"rows": int(len(test_idx)), "quality_stop": int(np.sum(quality[test_idx])),
                 "fraction": float(np.mean(quality[test_idx]))},
    }
    if not (args.stop_fraction_min <= train_stop_fraction <= args.stop_fraction_max):
        print("train_stop_policy: NO_GO train qualityStop fraction %.4f outside [%.2f, %.2f] (no model written)"
              % (train_stop_fraction, args.stop_fraction_min, args.stop_fraction_max), flush=True)
        return 3
    # Pre-training gate: parent predicts non-STOP on every TEST state (else VOID).
    test_rows = [rows[int(i)] for i in test_idx]
    if parent_stop_predictions(parent_params, meta, test_rows).any():
        print("train_stop_policy: VOID parent predicts STOP on at least one TEST state", flush=True)
        return 1
    parent_val = parent_val_ce(parent_params, meta, rows, val_idx, targets)

    torch.manual_seed(args.seed)
    torch.set_num_threads(max(1, min(4, os.cpu_count() or 1)))
    mean = np.asarray(parent_params["mean"], dtype=np.float32)
    std = np.asarray(parent_params["std"], dtype=np.float32)
    model = StopHead(int(meta["obsSize"]), int(meta["candFeatures"]), meta["hidden"], mean, std,
                     float(meta.get("clip", CLIP))).cpu()
    with torch.no_grad():
        model.obs_layer.weight.copy_(torch.as_tensor(parent_params["w_obs"], dtype=torch.float32))
        model.obs_layer.bias.copy_(torch.as_tensor(parent_params["b_obs"], dtype=torch.float32))
        model.cand_layer.weight.copy_(torch.as_tensor(parent_params["w_cand"], dtype=torch.float32))
        model.mid.weight.copy_(torch.as_tensor(parent_params["w_mid"], dtype=torch.float32))
        model.mid.bias.copy_(torch.as_tensor(parent_params["b_mid"], dtype=torch.float32))
        model.out.weight.copy_(torch.as_tensor(parent_params["w_out"], dtype=torch.float32).reshape(1, -1))
        model.out.bias.copy_(torch.as_tensor(parent_params["b_out"], dtype=torch.float32).reshape(-1)[:1])
    # Freeze normalization buffers (parent mean/std must remain byte-unchanged).
    for name, buf in model.named_buffers():
        buf.requires_grad_(False)
    optimizer = torch.optim.Adam(model.parameters(), lr=args.lr, weight_decay=args.weight_decay)
    batch = min(args.batch, len(train_idx))
    history = []
    best = {"val_ce": float("inf"), "epoch": 0, "state": None}
    started = time.time()
    for epoch in range(1, args.epochs + 1):
        model.train()
        rng = np.random.RandomState(args.seed + epoch)
        perm = train_idx[rng.permutation(len(train_idx))]
        total_loss, seen = 0.0, 0
        for start in range(0, len(perm), batch):
            take = perm[start:start + batch]
            obs, cands, counts = collate(rows, take)
            loss = ce_loss(model, obs, cands, counts, targets[take])
            if not torch.isfinite(loss):
                raise SystemExit("train_stop_policy: non-finite training loss")
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            total_loss += float(loss.detach()) * len(take)
            seen += len(take)
        train_ce = total_loss / max(1, seen)
        val_ce = eval_ce(model, rows, val_idx, targets)
        if not np.isfinite(val_ce):
            raise SystemExit("train_stop_policy: non-finite val CE")
        history.append({"epoch": epoch, "train_ce": float(train_ce), "val_ce": float(val_ce)})
        print(json.dumps({"epoch": epoch, "train_ce": round(train_ce, 6), "val_ce": round(val_ce, 6)}), flush=True)
        if val_ce < best["val_ce"]:
            best = {"val_ce": float(val_ce), "epoch": epoch,
                    "state": {k: v.detach().clone() for k, v in model.state_dict().items()}}
    if best["state"] is None:
        raise SystemExit("train_stop_policy: no finite validation epoch")
    model.load_state_dict(best["state"])
    # Buffers must be unchanged from the parent.
    if not (np.array_equal(model.mean.numpy(), mean) and np.array_equal(model.std.numpy(), std)):
        raise SystemExit("train_stop_policy: parent mean/std buffers changed")
    export_params = {
        "mean": mean.copy(), "std": std.copy(),
        "w_obs": model.obs_layer.weight.detach().numpy().astype(np.float32),
        "b_obs": model.obs_layer.bias.detach().numpy().astype(np.float32),
        "w_cand": model.cand_layer.weight.detach().numpy().astype(np.float32),
        "w_mid": model.mid.weight.detach().numpy().astype(np.float32),
        "b_mid": model.mid.bias.detach().numpy().astype(np.float32),
        "w_out": model.out.weight.detach().numpy().reshape(-1).astype(np.float32),
        "b_out": model.out.bias.detach().numpy().astype(np.float32),
    }
    if not np.array_equal(export_params["mean"], np.asarray(parent_params["mean"], dtype=np.float32)) or \
            not np.array_equal(export_params["std"], np.asarray(parent_params["std"], dtype=np.float32)):
        raise SystemExit("train_stop_policy: exported mean/std differs from parent")
    raw_weights = b"".join(np.asarray(export_params[name], dtype="<f4").reshape(-1).tobytes()
                           for name, _shape in phase_model.weight_layout(meta["obsSize"], meta["candFeatures"],
                                                                          meta["hidden"]))
    new_sha = hashlib.sha256(raw_weights).hexdigest()
    if new_sha == meta.get("weightsSha256"):
        raise SystemExit("train_stop_policy: target weights identical to parent (no-op)")
    reference_rows = [rows[int(i)] for i in val_idx[:min(4, len(val_idx))]]
    ref_inputs = [r["observation"].tolist() for r in reference_rows]
    ref_candidates = [np.asarray(r["menuFeatures"], dtype=np.float32).tolist() for r in reference_rows]
    ref_logits = [phase_model.numpy_forward(export_params, float(meta.get("clip", CLIP)),
                                           r["observation"].astype(np.float64),
                                           np.asarray(r["menuFeatures"], dtype=np.float64)).tolist()
                  for r in reference_rows]
    reference = {"inputs": ref_inputs, "candidates": ref_candidates, "logits": ref_logits}
    # Build output policy root: 13 non-target heads copied byte-identically, target exported fresh.
    os.makedirs(out, exist_ok=True)
    for name in sorted(os.listdir(args.parent)):
        src = os.path.join(args.parent, name)
        if not os.path.isdir(src) or name == "BUILD_CARD":
            continue
        shutil.copytree(src, os.path.join(out, name))
    out_head = os.path.join(out, "BUILD_CARD")
    export_meta = phase_model.export_from_arrays(out_head, meta["schemaHash"], int(meta["obsSize"]),
                                                 int(meta["candFeatures"]), list(meta["hidden"]),
                                                 float(meta.get("clip", CLIP)), export_params, reference,
                                                 decision_type="BUILD_CARD",
                                                 model_hash_value=meta.get("modelHash"))
    if meta.get("modelHash") and export_meta.get("modelHash") != meta.get("modelHash"):
        raise SystemExit("train_stop_policy: modelHash not preserved")
    if export_meta.get("schemaHash") != meta.get("schemaHash"):
        raise SystemExit("train_stop_policy: schemaHash not preserved")
    if int(export_meta.get("weightsCount", -1)) != int(meta["weightsCount"]):
        raise SystemExit("train_stop_policy: weightsCount changed")
    check_meta, check_params = phase_model.load_exported(out_head)
    worst = 0.0
    for obs_i, cand_i, want in zip(reference_rows, ref_logits, ref_logits):
        got = phase_model.numpy_forward(check_params, float(meta.get("clip", CLIP)),
                                        obs_i["observation"].astype(np.float64),
                                        np.asarray(obs_i["menuFeatures"], dtype=np.float64))
        worst = max(worst, float(np.max(np.abs(got - np.asarray(want, dtype=np.float64)))))
    if worst > 1e-4:
        raise SystemExit("train_stop_policy: export forward mismatch %.3g" % worst)
    for name in sorted(os.listdir(args.parent)):
        src = os.path.join(args.parent, name)
        if os.path.isdir(src) and name != "BUILD_CARD":
            # copied directories must be byte-identical; cheap content check via tree hash
            def tree_hash(root):
                h = hashlib.sha256()
                for base, dirs, files in os.walk(root):
                    dirs.sort()
                    for fn in sorted(files):
                        fp = os.path.join(base, fn)
                        h.update(os.path.relpath(fp, root).replace("\\", "/").encode())
                        with open(fp, "rb") as fh:
                            h.update(fh.read())
                return h.hexdigest()
            if tree_hash(src) != tree_hash(os.path.join(out, name)):
                raise SystemExit("train_stop_policy: non-target head %s not byte-identical" % name)
    info_path = os.path.join(args.parent, "MODEL_INFO.json")
    parent_info = {}
    if os.path.exists(info_path):
        with open(info_path, encoding="utf-8") as handle:
            parent_info = json.load(handle)
    model_info = {
        "trainer": "train_stop_policy",
        "target": "candidate cross-entropy",
        "objective": "ce", "type": "BUILD_CARD", "data": args.labels, "base": args.parent,
        "fine_tuned_from": head_dir, "prev": parent_info.get("prev"),
        "chain_note": "within-lap head refinement; prev preserved so laps()/lineage cycle stays 9",
        "decision_type": "BUILD_CARD", "schemaHash": meta["schemaHash"], "modelHash": meta.get("modelHash"),
        "drop_threshold": threshold, "epochs": args.epochs, "best_epoch": best["epoch"],
        "lr": args.lr, "weight_decay": args.weight_decay, "batch": args.batch, "seed": args.seed,
        "split_manifest": manifest, "label_counts": counts_report,
        "parent_val_ce": parent_val, "candidate_val_ce": best["val_ce"],
    }
    metrics = {
        "trainer": "train_stop_policy", "objective": "ce", "type": "BUILD_CARD",
        "labels": args.labels, "parent": args.parent, "out": out,
        "drop_threshold": threshold, "stop_fraction_min": args.stop_fraction_min,
        "stop_fraction_max": args.stop_fraction_max,
        "split_manifest": manifest, "label_counts": counts_report,
        "epochs": args.epochs, "best_epoch": best["epoch"], "history": history,
        "parent_val_ce": parent_val, "candidate_val_ce": best["val_ce"],
        "parent_weightsSha256": meta.get("weightsSha256"), "candidate_weightsSha256": export_meta["weightsSha256"],
        "modelHash": export_meta.get("modelHash"), "schemaHash": export_meta.get("schemaHash"),
        "weightsCount": export_meta.get("weightsCount"),
        "parent_mean_std_preserved": True, "non_target_heads_byte_identical": True,
        "args": {"lr": args.lr, "weight_decay": args.weight_decay, "batch": args.batch, "seed": args.seed},
        "seconds": round(time.time() - started, 1),
    }
    with open(os.path.join(out, "MODEL_INFO.json"), "w", encoding="utf-8") as handle:
        json.dump(model_info, handle, indent=1)
    with open(os.path.join(out, "stopq_metrics.json"), "w", encoding="utf-8") as handle:
        json.dump(metrics, handle, indent=1)
    with open(os.path.join(out, "DONE"), "w", encoding="utf-8") as handle:
        handle.write("stop_label trainer complete\n")
    print("[STOP-TRAIN] out=%s best_epoch=%d val_ce=%.6f parent_val_ce=%.6f weights=%s"
          % (out, best["epoch"], best["val_ce"], parent_val, export_meta["weightsSha256"][:16]), flush=True)
    return 0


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
    parser.add_argument("--drop-threshold", type=float, default=1.0)
    parser.add_argument("--stop-fraction-min", type=float, default=0.10)
    parser.add_argument("--stop-fraction-max", type=float, default=0.60)
    args = parser.parse_args()
    from plan_gate import require_launch_gate
    require_launch_gate(" ".join(sys.argv))
    return train_and_export(args)


if __name__ == "__main__":
    sys.exit(main())
