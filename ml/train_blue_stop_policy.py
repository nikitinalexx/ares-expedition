"""Round 29 C.4/C.7: fine-tune ONLY the PERFORM_BLUE_ACTION policy head on corrected matched-milli STOP labels."""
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
import blue_stop_common as common  # noqa: E402
import phase_model  # noqa: E402

SCRIPT = "train_blue_stop_policy"
LOCKED_SEED = 1
LOCKED_EPOCHS = 10
LOCKED_LR = 1e-3
LOCKED_WD = 1e-2
LOCKED_BATCH = 64
METRICS_TYPE = "blue_stop_policy_metrics"
OUTCOME_PATH = "C:/ares/tmp/coplan29/blue_stop_outcome.json"
C4_DISCLOSURE = (
    "Under the fixed search gate a faithful blue head is behaviorally redundant on blue STOP: the live blue "
    "STOP set is the teacher labelStop set; the only live blue change is a policy STOP on teacher-ACT rows "
    "overriding V, plus non-STOP logits inside phasePlayout/MULLIGAN simulations. The 4k cell measures the "
    "total effect of the retrained blue head through the fixed search, not learned STOP supervision alone."
)


def check_c_out(path):
    return common.check_c_path(path, SCRIPT)


class BlueHead(nn.Module):
    def __init__(self, obs_size, cand_features, hidden, mean, std, clip=common.BLUE_CLIP):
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
    head_dir = os.path.join(parent_root, common.TYPE)
    meta, params = phase_model.load_exported(head_dir)
    want = {
        "kind": "phase_mlp", "decisionType": common.TYPE, "schemaHash": common.BLUE_SCHEMA_HASH,
        "modelHash": common.BLUE_MODEL_HASH, "obsSize": common.OBS_SIZE,
        "candFeatures": common.CAND_FEATURES, "hidden": common.BLUE_HIDDEN,
        "weightsCount": common.BLUE_WEIGHTS_COUNT, "weightsSha256": common.BLUE_WEIGHTS_SHA256,
    }
    for key, value in want.items():
        if meta.get(key) != value:
            raise SystemExit("%s: parent blue head %s=%r != %r" % (SCRIPT, key, meta.get(key), value))
    if abs(float(meta.get("clip", -1)) - common.BLUE_CLIP) > 1e-9:
        raise SystemExit("%s: parent blue head clip mismatch" % SCRIPT)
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
        raise SystemExit("%s: non-finite loss" % SCRIPT)
    return loss.mean()


def eval_loss(model, rows, indices):
    indices = np.asarray(indices, dtype=np.int64)
    if len(indices) == 0:
        raise SystemExit("%s: empty split" % SCRIPT)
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


def parent_logits(params, meta, row):
    logits = np.asarray(phase_model.numpy_forward(params, float(meta.get("clip", common.BLUE_CLIP)),
                                                  np.asarray(row["observation"], dtype=np.float64),
                                                  np.asarray(row["menuFeatures"], dtype=np.float64)),
                        dtype=np.float64)
    if not np.isfinite(logits).all():
        raise common.ValidationError("non-finite parent logits")
    return logits


def parent_val_metrics(params, meta, rows, indices):
    total = 0.0
    stop_pred = 0
    for i in indices:
        r = rows[int(i)]
        logits = parent_logits(params, meta, r)
        stop = int(r["stopIndex"])
        best = int(r["bestActIndex"])
        if not (0 <= stop < int(r["count"]) and 0 <= best < int(r["count"])):
            raise common.ValidationError("target index bounds")
        z = float(logits[stop] - logits[best])
        y = 1.0 if r["labelStop"] else 0.0
        total += float(np.logaddexp(0.0, z) - y * z)
        if int(np.argmax(logits)) == stop:
            stop_pred += 1
    return total / max(1, len(indices)), stop_pred


def predict_parent_stop(params, meta, rows, indices):
    count = 0
    for i in indices:
        r = rows[int(i)]
        logits = parent_logits(params, meta, r)
        if int(np.argmax(logits)) == int(r["stopIndex"]):
            count += 1
    return count


def load_probe(args, labels_sha):
    if not os.path.exists(args.probe):
        raise SystemExit("%s: probe report not found: %s" % (SCRIPT, args.probe))
    try:
        with open(args.probe, encoding="utf-8") as handle:
            probe = json.load(handle)
    except (OSError, ValueError) as error:
        raise SystemExit("%s: invalid probe JSON: %s" % (SCRIPT, error))
    if not isinstance(probe, dict) or probe.get("type") != "blue_stop_probe" \
            or probe.get("schema") != "blue_stop_probe_v1":
        raise SystemExit("%s: probe schema invalid" % SCRIPT)
    if probe.get("verdict") != "GO" or probe.get("code") != 0:
        raise SystemExit("%s: probe verdict/code not GO/0" % SCRIPT)
    if probe.get("labels_path") != args.labels:
        raise SystemExit("%s: probe labels_path mismatch" % SCRIPT)
    if probe.get("file_sha256") != labels_sha:
        raise SystemExit("%s: probe file_sha256 != sha256(labels)" % SCRIPT)
    if not isinstance(probe.get("liveness_checks"), dict) or not all(probe["liveness_checks"].values()):
        raise SystemExit("%s: probe liveness checks not all true" % SCRIPT)
    if not isinstance(probe.get("contrast_checks"), dict) or not all(probe["contrast_checks"].values()):
        raise SystemExit("%s: probe contrast checks not all true" % SCRIPT)
    return probe


def load_outcome_report(args, labels_sha):
    if not os.path.exists(args.outcome_report):
        raise SystemExit("%s: outcome report not found: %s" % (SCRIPT, args.outcome_report))
    try:
        with open(args.outcome_report, encoding="utf-8") as handle:
            report = json.load(handle)
    except (OSError, ValueError) as error:
        raise SystemExit("%s: invalid outcome report JSON: %s" % (SCRIPT, error))
    if not isinstance(report, dict) or report.get("type") != "blue_stop_outcome_validate" \
            or report.get("schema") != "blue_stop_outcome_validate_v1":
        raise SystemExit("%s: outcome report schema invalid" % SCRIPT)
    if report.get("verdict") != "TEACHER_GO" or report.get("code") != 0:
        raise SystemExit("%s: outcome report verdict/code not TEACHER_GO/0" % SCRIPT)
    config = report.get("config")
    want = {"positions": 240, "worlds": 16, "seed0": 4910000, "minTurn": 1, "maxTurn": 20, "threads": 14}
    if config != want:
        raise SystemExit("%s: outcome report config mismatch" % SCRIPT)
    if not os.path.exists(OUTCOME_PATH):
        raise SystemExit("%s: locked outcome file missing: %s" % (SCRIPT, OUTCOME_PATH))
    outcome_sha = common.file_sha256(OUTCOME_PATH)
    if report.get("outcome_sha256") != outcome_sha:
        raise SystemExit("%s: outcome report outcome_sha256 != sha256(%s)" % (SCRIPT, OUTCOME_PATH))
    if not isinstance(report.get("bars"), dict) or not all(report["bars"].values()):
        raise SystemExit("%s: outcome report bars not all true" % SCRIPT)
    return report, outcome_sha


def load_preflight_scoped(path):
    if not os.path.exists(path):
        raise SystemExit("%s: preflight not found: %s" % (SCRIPT, path))
    try:
        with open(path, encoding="utf-8") as handle:
            doc = json.load(handle)
        common.validate_prevalence(doc)
    except (OSError, ValueError, common.ValidationError) as error:
        raise SystemExit("%s: invalid preflight: %s" % (SCRIPT, error))
    c = doc["counters"]
    if int(c["countGe2Menus"]) <= 0 or int(c["countGe2StopPresentMenus"]) <= 0:
        raise SystemExit("%s: preflight count>=2 floor failed" % SCRIPT)
    if int(c["parentStopArgmaxGe2Menus"]) != 0 or int(c["policyStopGe2Menus"]) != 0:
        raise SystemExit("%s: preflight parentStopArgmaxGe2Menus != 0" % SCRIPT)
    if int(c["deployedStopGe2Menus"]) <= 0:
        raise SystemExit("%s: preflight deployedStopGe2Menus <= 0" % SCRIPT)
    return doc


def train_and_export(args):
    out = check_c_out(args.out)
    if os.path.exists(out):
        raise SystemExit("%s: output exists (refusing overwrite): %s" % (SCRIPT, out))
    if int(args.seed) != LOCKED_SEED or int(args.epochs) != LOCKED_EPOCHS \
            or abs(float(args.lr) - LOCKED_LR) > 1e-12 or abs(float(args.weight_decay) - LOCKED_WD) > 1e-12 \
            or int(args.batch) != LOCKED_BATCH:
        raise SystemExit("%s: hyperparameters are locked to seed=1 epochs=10 lr=1e-3 weight_decay=1e-2 batch=64"
                         % SCRIPT)
    if not os.path.isdir(args.parent_policy):
        raise SystemExit("%s: parent policy root not found: %s" % (SCRIPT, args.parent_policy))
    if not os.path.exists(args.labels):
        raise SystemExit("%s: labels not found: %s" % (SCRIPT, args.labels))
    try:
        with open(args.labels, encoding="utf-8") as handle:
            doc = json.load(handle)
        common.validate_blue_labels(doc)
    except (ValueError, KeyError, TypeError, common.ValidationError) as error:
        print("%s: VOID invalid labels: %s" % (SCRIPT, error), flush=True)
        return 1
    labels_sha = common.file_sha256(args.labels)
    probe = load_probe(args, labels_sha)
    outcome_report, outcome_sha = load_outcome_report(args, labels_sha)
    preflight_doc = load_preflight_scoped(args.preflight)
    rows = doc["rows"]
    manifest = common.split_manifest(rows)
    splits = common.split_indices(rows)
    train_idx, val_idx, test_idx = splits["train"], splits["val"], splits["test"]
    if len(train_idx) == 0 or len(val_idx) == 0 or len(test_idx) == 0:
        print("%s: VOID empty split" % SCRIPT, flush=True)
        return 1
    meta, parent_params, head_dir = load_parent_head(args.parent_policy)
    parent_val_stop_count = predict_parent_stop(parent_params, meta, rows, val_idx)
    parent_test_stop_count = predict_parent_stop(parent_params, meta, rows, test_idx)
    if parent_val_stop_count != 0 or parent_test_stop_count != 0:
        print("%s: VOID parent blue STOP count on VAL/TEST not 0 (VAL=%d TEST=%d)"
              % (SCRIPT, parent_val_stop_count, parent_test_stop_count), flush=True)
        return 1
    parent_val = parent_val_metrics(parent_params, meta, rows, val_idx)[0]
    parent_heads_hash = heads_tree_hash(args.parent_policy)
    other_dirs = sorted(d for d in os.listdir(args.parent_policy)
                        if os.path.isdir(os.path.join(args.parent_policy, d)) and d != common.TYPE)
    if len(other_dirs) != 13:
        raise SystemExit("%s: parent must carry exactly 13 non-target head dirs, found %d"
                         % (SCRIPT, len(other_dirs)))
    torch.manual_seed(int(args.seed))
    np.random.seed(int(args.seed))
    try:
        torch.use_deterministic_algorithms(True)
    except Exception:
        pass
    torch.set_num_threads(max(1, min(4, os.cpu_count() or 1)))
    mean32 = np.asarray(parent_params["mean"], dtype=np.float32)
    std32 = np.asarray(parent_params["std"], dtype=np.float32)
    model = BlueHead(int(meta["obsSize"]), int(meta["candFeatures"]), meta["hidden"], mean32, std32,
                     float(meta.get("clip", common.BLUE_CLIP))).cpu()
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
            raise SystemExit("%s: non-finite epoch loss" % SCRIPT)
        history.append({"epoch": epoch, "train_loss": float(train_loss), "val_loss": float(val_loss)})
        print(json.dumps({"epoch": epoch, "train_loss": round(train_loss, 6),
                          "val_loss": round(val_loss, 6)}), flush=True)
        if val_loss < best["val_loss"]:
            best = {"val_loss": float(val_loss), "epoch": epoch,
                    "state": {k: v.detach().clone() for k, v in model.state_dict().items()}}
    if best["state"] is None:
        raise SystemExit("%s: no finite validation epoch" % SCRIPT)
    model.load_state_dict(best["state"])
    if not (np.array_equal(model.mean.numpy(), mean32) and np.array_equal(model.std.numpy(), std32)):
        raise SystemExit("%s: frozen parent mean/std changed" % SCRIPT)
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
        raise SystemExit("%s: target weights identical to parent (no-op)" % SCRIPT)
    ref_idx = val_idx[:min(4, len(val_idx))]
    reference_rows = [rows[int(i)] for i in ref_idx]
    reference = {
        "inputs": [np.asarray(r["observation"], dtype=np.float64).tolist() for r in reference_rows],
        "candidates": [np.asarray(r["menuFeatures"], dtype=np.float64).tolist() for r in reference_rows],
        "logits": [phase_model.numpy_forward(export_params, float(meta.get("clip", common.BLUE_CLIP)),
                                            np.asarray(r["observation"], dtype=np.float64),
                                            np.asarray(r["menuFeatures"], dtype=np.float64)).tolist()
                   for r in reference_rows],
    }
    parent_dir = os.path.dirname(out)
    if not os.path.isdir(parent_dir):
        os.makedirs(parent_dir, exist_ok=True)
    staging = out + ".tmp"
    if os.path.exists(staging):
        raise SystemExit("%s: staging exists (refusing overwrite): %s" % (SCRIPT, staging))
    os.makedirs(staging, exist_ok=False)
    moved = False
    try:
        for name in other_dirs:
            shutil.copytree(os.path.join(args.parent_policy, name), os.path.join(staging, name))
            for base, dirs, files in os.walk(os.path.join(args.parent_policy, name)):
                dirs.sort()
                for fn in sorted(files):
                    src = os.path.join(base, fn)
                    rel = os.path.relpath(src, args.parent_policy)
                    dst = os.path.join(staging, rel)
                    with open(src, "rb") as f1, open(dst, "rb") as f2:
                        if f1.read() != f2.read():
                            raise SystemExit("%s: non-target head %s not byte-identical" % (SCRIPT, name))
        head_out = os.path.join(staging, common.TYPE)
        export_meta = phase_model.export_from_arrays(
            head_out, meta["schemaHash"], int(meta["obsSize"]), int(meta["candFeatures"]), list(meta["hidden"]),
            float(meta.get("clip", common.BLUE_CLIP)), export_params, reference,
            decision_type=common.TYPE, model_hash_value=meta["modelHash"])
        if export_meta.get("modelHash") != common.BLUE_MODEL_HASH \
                or export_meta.get("schemaHash") != common.BLUE_SCHEMA_HASH:
            raise SystemExit("%s: export modelHash/schemaHash mismatch" % SCRIPT)
        if int(export_meta.get("weightsCount", -1)) != common.BLUE_WEIGHTS_COUNT:
            raise SystemExit("%s: export weightsCount mismatch" % SCRIPT)
        if export_meta.get("weightsSha256") == meta.get("weightsSha256"):
            raise SystemExit("%s: exported weights identical to parent" % SCRIPT)
        loaded_meta, loaded_params = phase_model.load_exported(head_out)
        worst = 0.0
        with torch.no_grad():
            model.eval()
            for k, r in enumerate(reference_rows):
                obs_t = torch.as_tensor(np.asarray(r["observation"], dtype=np.float32))[None, :]
                cand_t = torch.as_tensor(np.asarray(r["menuFeatures"], dtype=np.float32))[None, :, :]
                torch_logits = model(obs_t, cand_t)[0].numpy().astype(np.float64)
                numpy_logits = phase_model.numpy_forward(loaded_params, float(meta.get("clip", common.BLUE_CLIP)),
                                                          np.asarray(r["observation"], dtype=np.float64),
                                                          np.asarray(r["menuFeatures"], dtype=np.float64))
                worst = max(worst, float(np.max(np.abs(torch_logits - numpy_logits))))
                worst = max(worst, float(np.max(np.abs(numpy_logits - np.asarray(reference["logits"][k])))))
        if worst > 1e-4:
            raise SystemExit("%s: export forward mismatch %.3g" % (SCRIPT, worst))
        candidate_heads_hash = heads_tree_hash(staging)
        if candidate_heads_hash == parent_heads_hash:
            raise SystemExit("%s: candidate heads tree identical to parent" % SCRIPT)
        parent_info = {}
        info_path = os.path.join(args.parent_policy, "MODEL_INFO.json")
        if os.path.exists(info_path):
            with open(info_path, encoding="utf-8") as handle:
                parent_info = json.load(handle)
        split_stats = {name: common.label_metrics(rows, splits[name]) for name in ("train", "val", "test")}
        overall = common.label_metrics(rows)
        hyper = {"seed": int(args.seed), "epochs": int(args.epochs), "lr": float(args.lr),
                 "weight_decay": float(args.weight_decay), "batch": int(args.batch)}
        model_info = {
            "trainer": SCRIPT, "target": "binary blue STOP vs best ACT logistic",
            "objective": "binary_blue_stop_vs_best_act_logistic", "type": common.TYPE,
            "decision_type": common.TYPE, "data": args.labels, "base": args.parent_policy,
            "fine_tuned_from": head_dir, "prev": parent_info.get("prev"),
            "chain_note": "within-lap PERFORM_BLUE_ACTION head refinement; prev preserved so laps()/lineage cycle stays 9",
            "schemaHash": meta["schemaHash"], "modelHash": meta["modelHash"],
            "gap_kind": "matched_symmetric_stop", "gap_threshold": 0.0,
            "hyperparams": hyper, "split_manifest": manifest, "best_epoch": best["epoch"],
            "epochs": int(args.epochs), "lr": float(args.lr), "weight_decay": float(args.weight_decay),
            "batch": int(args.batch), "seed": int(args.seed),
            "parent_val_loss": float(parent_val), "candidate_val_loss": float(best["val_loss"]),
            "teacher_stop_share": overall["stop_share"],
            "probe_path": args.probe, "probe_sha256": common.file_sha256(args.probe),
            "outcome_report_path": args.outcome_report,
            "outcome_report_sha256": common.file_sha256(args.outcome_report),
            "outcome_sha256": outcome_sha, "preflight_path": args.preflight,
            "c4_disclosure": C4_DISCLOSURE,
        }
        metrics = {
            "type": METRICS_TYPE, "schema": 1, "trainer": SCRIPT,
            "objective": "binary_blue_stop_vs_best_act_logistic", "labels_path": args.labels,
            "label_sha256": labels_sha,
            "probe_path": args.probe, "probe_sha256": common.file_sha256(args.probe),
            "probe_verdict": probe["verdict"], "probe_code": probe["code"],
            "outcome_report_path": args.outcome_report,
            "outcome_report_sha256": common.file_sha256(args.outcome_report),
            "outcome_path": OUTCOME_PATH, "outcome_sha256": outcome_sha,
            "outcome_verdict": outcome_report["verdict"], "outcome_code": outcome_report["code"],
            "preflight_path": args.preflight, "preflight_counters": preflight_doc["counters"],
            "gap_kind": "matched_symmetric_stop", "gap_threshold": 0.0, "hyperparams": hyper,
            "split_manifest": manifest, "model": {
                "decisionType": common.TYPE, "modelHash": export_meta.get("modelHash"),
                "schemaHash": export_meta.get("schemaHash"), "obsSize": export_meta.get("obsSize"),
                "candFeatures": export_meta.get("candFeatures"), "hidden": export_meta.get("hidden"),
                "clip": export_meta.get("clip"), "weightsCount": export_meta.get("weightsCount"),
                "weightsSha256": export_meta.get("weightsSha256"),
            },
            "parent_weightsSha256": meta.get("weightsSha256"),
            "candidate_weightsSha256": export_meta["weightsSha256"],
            "parent_heads_tree_sha256": parent_heads_hash,
            "candidate_heads_tree_sha256": candidate_heads_hash,
            "non_target_heads_byte_equal": True, "frozen_mean_std_equal": True,
            "parent_val_loss": float(parent_val), "candidate_val_loss": float(best["val_loss"]),
            "history": history, "best_epoch": best["epoch"],
            "teacher": {"stop_share_overall": overall["stop_share"],
                        "stop_share_test": split_stats["test"]["stop_share"],
                        "stop_share_val": split_stats["val"]["stop_share"],
                        "stop_share_train": split_stats["train"]["stop_share"],
                        "matched_gap": overall["matched_gap"], "raw_gap": overall["raw_gap"],
                        "splits": split_stats},
            "parent_val_stop_count": int(parent_val_stop_count),
            "parent_test_stop_count": int(parent_test_stop_count),
            "forward_equivalence_max_abs_diff": float(worst),
            "parent_heads_tree_sha256_before": parent_heads_hash,
            "c4_disclosure": C4_DISCLOSURE,
            "seconds": round(time.time() - started, 1),
        }
        with open(os.path.join(staging, "MODEL_INFO.json"), "w", encoding="utf-8") as handle:
            json.dump(model_info, handle, indent=1)
        with open(os.path.join(staging, "blue_stop_metrics.json"), "w", encoding="utf-8") as handle:
            json.dump(metrics, handle, indent=1)
        with open(os.path.join(staging, "DONE"), "w", encoding="utf-8") as handle:
            handle.write("train_blue_stop_policy complete\n")
        if os.path.exists(os.path.join(staging, "ce_metrics.json")):
            raise SystemExit("%s: stale ce_metrics.json in output" % SCRIPT)
        if os.path.exists(out):
            raise SystemExit("%s: output appeared during training: %s" % (SCRIPT, out))
        os.rename(staging, out)
        moved = True
        print("[TRAIN-BLUE-STOP] out=%s best_epoch=%d val_loss=%.6f parent_val_loss=%.6f weights=%s"
              % (out, best["epoch"], best["val_loss"], parent_val, export_meta["weightsSha256"][:16]),
              flush=True)
        return 0
    finally:
        if not moved and os.path.isdir(staging):
            shutil.rmtree(staging, ignore_errors=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--labels", required=True)
    parser.add_argument("--probe", required=True)
    parser.add_argument("--outcome-report", required=True)
    parser.add_argument("--parent-policy", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--preflight", required=True)
    parser.add_argument("--seed", type=int, default=LOCKED_SEED)
    parser.add_argument("--epochs", type=int, default=LOCKED_EPOCHS)
    parser.add_argument("--lr", type=float, default=LOCKED_LR)
    parser.add_argument("--weight-decay", type=float, default=LOCKED_WD)
    parser.add_argument("--batch", type=int, default=LOCKED_BATCH)
    args = parser.parse_args()
    from plan_gate import require_launch_gate
    require_launch_gate(" ".join(sys.argv))
    return train_and_export(args)


if __name__ == "__main__":
    sys.exit(main())
