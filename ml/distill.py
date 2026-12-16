"""Distil the search's ranking into one decision head (policy-improvement target, revised Review 49/49b).

Data: `RANKING.<chunk>.jsonl` from DecisionLogs (self-play with search on). New lines carry `seat`; RANKING lines are
published for every scored menu including policy-STOP choices (OnePlySearch.put is before the rankThis early returns).
Legacy fixtures without `seat` are read on `(game,step,type)` and recorded; new lines use `(game,step,type,seat)`.
Rows with fewer than 2 valid legal teacher scores (sentinel <= -1e4 excluded) or invalid `chosen` are skipped for BOTH
objectives; training uses TRAIN only, best epoch VAL only, TEST is evaluated once and never used for selection.

    py -3 ml/distill.py --data DIR --parent POLICY_ROOT --type BUILD_CARD --objective listwise \
        --temperature auto --epochs 3 --lr 3e-4 --batch 256 --rows-per-game 0 --val-fraction 0.1 --test-fraction 0.2 \
        --seed 1 --out DIR

Output is a full policy directory (non-target 13 heads copied byte-identically, target head warm-started from parent),
with truthful MODEL_INFO.json/DONE/distill_<TYPE>.json, parent `prev` preserved so brick_gate.laps stays 9,
modelHash/schemaHash preserved, and no stale ce_metrics.json.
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

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ares_data  # noqa: E402
from phase_model import export_from_arrays, load_exported, numpy_forward, weight_layout  # noqa: E402

CLIP = 5.0
STOP_IDS = {"BUILD_CARD": 65535, "PERFORM_BLUE_ACTION": 65535, "MULLIGAN": 65535,
            "SELL_CARDS": 65535, "SELL_CARDS_LAST_ROUND": 65535, "STANDARD_ACTION": 0}


class Head(nn.Module):
    """The same function as `phase_model.numpy_forward`: shared observation projection, per-candidate head."""

    def __init__(self, obs_size, cand_features, hidden, mean, std):
        super().__init__()
        self.register_buffer("mean", torch.as_tensor(mean, dtype=torch.float32))
        self.register_buffer("std", torch.as_tensor(std, dtype=torch.float32))
        h1, h2 = hidden
        self.obs_layer = nn.Linear(obs_size, h1)
        self.cand_layer = nn.Linear(cand_features, h1, bias=False)
        self.mid = nn.Linear(h1, h2)
        self.out = nn.Linear(h2, 1)

    def forward(self, obs, cands):
        z = torch.clamp((obs - self.mean) / self.std, -CLIP, CLIP)
        a = self.obs_layer(z)
        h1 = torch.relu(a.unsqueeze(1) + self.cand_layer(cands))
        h2 = torch.relu(self.mid(h1))
        return self.out(h2).squeeze(-1)


def read_rankings(directory):
    """Read RANKING.*.jsonl -> (canonical-key -> entry, stats).

    Headers are per-game breakdown lines `{"game":...,"breakdown":...}` (no step) and are skipped/counted. Scored
    lines require game, step, type, ids, scores; optional seat uses key `(game,step,type,seat)`; legacy missing-seat
    lines use `(game,step,type)` and are counted. Malformed JSON/missing keys/len mismatch/non-finite/duplicate
    canonical keys fail loudly with file and line.
    """
    files = sorted(f for f in os.listdir(directory) if f.startswith("RANKING.") and f.endswith(".jsonl"))
    if not files:
        raise SystemExit("distill: no RANKING.*.jsonl files in %s" % directory)
    rankings = {}
    stats = {"files": len(files), "headers_skipped": 0, "scored_lines": 0, "legacy_missing_seat": 0,
             "stop_chosen": 0, "by_type": {}, "stop_chosen_by_type": {}}
    for fname in files:
        path = os.path.join(directory, fname)
        with open(path, encoding="utf-8") as handle:
            for line_no, line in enumerate(handle, 1):
                text = line.strip()
                if not text:
                    continue
                try:
                    row = json.loads(text)
                except json.JSONDecodeError as error:
                    raise SystemExit("distill: malformed JSON in %s:%d: %s" % (path, line_no, error))
                if not isinstance(row, dict):
                    raise SystemExit("distill: non-object JSON in %s:%d" % (path, line_no))
                if "breakdown" in row and "step" not in row:
                    stats["headers_skipped"] += 1
                    continue
                for key in ("game", "step", "type", "ids", "scores"):
                    if key not in row:
                        raise SystemExit("distill: RANKING %s:%d lacks %r" % (path, line_no, key))
                try:
                    game = int(row["game"]) & 0xFFFFFFFFFFFFFFFF
                    step = int(row["step"])
                    typ = str(row["type"])
                    raw_ids = row["ids"]
                    raw_scores = row["scores"]
                    if not isinstance(raw_ids, list) or not isinstance(raw_scores, list):
                        raise ValueError("ids/scores must be arrays")
                    if len(raw_ids) == 0 or len(raw_ids) != len(raw_scores):
                        raise ValueError("ids/scores length mismatch or empty")
                    if any(isinstance(x, bool) or not isinstance(x, (int, np.integer)) for x in raw_ids):
                        raise ValueError("ids must be integers")
                    ids = np.asarray(raw_ids, dtype=np.int64)
                    scores = np.asarray(raw_scores, dtype=np.float64)
                    if scores.ndim != 1 or not np.isfinite(scores).all():
                        raise ValueError("scores must be finite numbers")
                    seat = None
                    if "seat" in row and row["seat"] is not None:
                        if isinstance(row["seat"], bool) or not isinstance(row["seat"], (int, np.integer)):
                            raise ValueError("seat must be an integer")
                        seat = int(row["seat"])
                        key = (game, step, typ, seat)
                    else:
                        stats["legacy_missing_seat"] += 1
                        key = (game, step, typ)
                except (TypeError, ValueError) as error:
                    raise SystemExit("distill: invalid RANKING %s:%d: %s" % (path, line_no, error))
                if key in rankings:
                    raise SystemExit("distill: duplicate RANKING key %r in %s:%d (first at %s:%d)"
                                     % (key, path, line_no, rankings[key]["file"], rankings[key]["line"]))
                chosen = None
                if "chosen" in row and row["chosen"] is not None:
                    try:
                        chosen = int(row["chosen"])
                    except (TypeError, ValueError):
                        raise SystemExit("distill: invalid chosen in %s:%d" % (path, line_no))
                rankings[key] = {"ids": ids, "scores": scores.astype(np.float32), "type": typ, "seat": seat,
                                 "chosen": chosen, "file": fname, "line": line_no}
                stats["scored_lines"] += 1
                stats["by_type"][typ] = stats["by_type"].get(typ, 0) + 1
                stop_id = STOP_IDS.get(typ)
                if chosen is not None and stop_id is not None and 0 <= chosen < len(ids) and int(ids[chosen]) == stop_id:
                    stats["stop_chosen"] += 1
                    stats["stop_chosen_by_type"][typ] = stats["stop_chosen_by_type"].get(typ, 0) + 1
    return rankings, stats


def read_rows(directory, decision, rankings, rows_per_game=0, seed=1):
    """Load binary rows joined to RANKING (same usable-row predicate for BOTH objectives).

    Returns dict with obs, cands, teacher (padded -1e9), mask (legal & finite score > -1e4), chosen, games, seats,
    ids (padded -1), counts, plus stats (rows_total, rows_with_ranking, unranked_rows, candidate_mismatch_skipped,
    invalid_menu_skipped, chosen_invalid_rows, legacy_used, kept_rows).
    """
    rng = np.random.default_rng(seed)
    obs_parts, cand_parts, target_parts, mask_parts, chosen_parts, game_parts, seat_parts = [], [], [], [], [], [], []
    ids_parts, count_parts = [], []
    stats = {"rows_total": 0, "rows_with_ranking": 0, "unranked_rows": 0, "candidate_mismatch_skipped": 0,
             "invalid_menu_skipped": 0, "chosen_invalid_rows": 0, "legacy_used": 0, "kept_rows": 0}
    for path in ares_data.chunk_paths(directory, decision):
        schema, rows = ares_data.read_decisions(path)
        if not len(rows):
            continue
        stats["rows_total"] += int(len(rows))
        keep = []
        for i in range(len(rows)):
            game = int(rows["game"][i]) & 0xFFFFFFFFFFFFFFFF
            step = int(rows["step"][i])
            seat = int(rows["seat"][i])
            count = int(rows["count"][i])
            chosen = int(rows["chosen"][i])
            entry = rankings.get((game, step, decision, seat))
            if entry is None:
                entry = rankings.get((game, step, decision))
                if entry is not None:
                    stats["legacy_used"] += 1
            if entry is None:
                stats["unranked_rows"] += 1
                continue
            stats["rows_with_ranking"] += 1
            ids = entry["ids"]
            row_ids = np.asarray(rows["ids"][i][:count], dtype=np.int64)
            if len(ids) != count or not np.array_equal(ids, row_ids):
                stats["candidate_mismatch_skipped"] += 1
                continue
            scores = entry["scores"]
            valid = np.isfinite(scores) & (scores > -1e4)
            if int(valid.sum()) < 2:
                stats["invalid_menu_skipped"] += 1
                continue
            if chosen < 0 or chosen >= count or not bool(valid[chosen]):
                stats["chosen_invalid_rows"] += 1
                continue
            keep.append((i, ids, scores, valid))
        if not keep:
            continue
        if rows_per_game:
            # deterministic per-game cap, applied identically for both objectives
            game_col = np.asarray([int(rows["game"][i]) for i, _, _, _ in keep], dtype=np.uint64)
            order = np.lexsort((rng.random(len(game_col)), game_col))
            seen = {}
            chosen_positions = []
            for pos in order:
                g = int(game_col[pos])
                if seen.get(g, 0) < rows_per_game:
                    chosen_positions.append(pos)
                    seen[g] = seen.get(g, 0) + 1
            keep = [keep[pos] for pos in sorted(chosen_positions)]
        max_width = int(rows["feat"].shape[1])
        n = len(keep)
        # width is the chunk maxCandidates; padded slots stay masked out
        xs = rows["obs"][[i for i, _, _, _ in keep]].astype(np.float32)
        cs = rows["feat"][[i for i, _, _, _ in keep]].astype(np.float32)
        target = np.full((n, max_width), -1e9, dtype=np.float32)
        mask = np.zeros((n, max_width), dtype=bool)
        ids_pad = np.full((n, max_width), -1, dtype=np.int64)
        chosen_arr = np.empty(n, dtype=np.int64)
        games = rows["game"][[i for i, _, _, _ in keep]].astype(np.uint64)
        seats = rows["seat"][[i for i, _, _, _ in keep]].astype(np.uint8)
        counts = rows["count"][[i for i, _, _, _ in keep]].astype(np.int64)
        for pos, (i, ids, scores, valid) in enumerate(keep):
            width = len(scores)
            # padded -1e9 on invalid sentinel positions; legal&valid slots carry the score
            target[pos, :width][valid] = scores[valid]
            mask[pos, :width] = valid
            ids_pad[pos, :len(ids)] = ids
            chosen_arr[pos] = int(rows["chosen"][i])
        obs_parts.append(xs)
        cand_parts.append(cs)
        target_parts.append(target)
        mask_parts.append(mask)
        chosen_parts.append(chosen_arr)
        game_parts.append(games)
        seat_parts.append(seats)
        ids_parts.append(ids_pad)
        count_parts.append(counts)
        stats["kept_rows"] += n
    if not obs_parts or sum(len(x) for x in obs_parts) == 0:
        raise SystemExit("distill: no usable %s rows with a valid search ranking in %s" % (decision, directory))
    return {
        "obs": np.concatenate(obs_parts), "cands": np.concatenate(cand_parts),
        "teacher": np.concatenate(target_parts), "mask": np.concatenate(mask_parts),
        "chosen": np.concatenate(chosen_parts), "games": np.concatenate(game_parts),
        "seats": np.concatenate(seat_parts), "ids": np.concatenate(ids_parts),
        "counts": np.concatenate(count_parts), "stats": stats,
    }


def game_split(games, val_fraction, test_fraction):
    """Deterministic game-id hash split: test 0..test_hi-1, val test_hi..val_hi-1, train rest (mod 1000)."""
    if not (0.0 < val_fraction < 1.0) or not (0.0 < test_fraction < 1.0) or val_fraction + test_fraction >= 1.0:
        raise SystemExit("distill: invalid val_fraction/test_fraction (need >0, >0, sum<1)")
    bucket = (np.asarray(games, dtype=np.uint64) * np.uint64(2654435761)) % np.uint64(1000)
    test_hi = int(math.floor(1000 * test_fraction))
    val_hi = int(math.floor(1000 * (test_fraction + val_fraction)))
    test = bucket < test_hi
    val = (bucket >= test_hi) & (bucket < val_hi)
    train = ~(test | val)
    return train, val, test


def game_digest(games):
    uniq = np.unique(np.asarray(games, dtype=np.uint64))
    return hashlib.sha256(np.sort(uniq).astype("<u8").tobytes()).hexdigest()


def split_manifest(games, train, val, test, val_fraction, test_fraction):
    parts = {"train": train, "val": val, "test": test}
    out = {"val_fraction": float(val_fraction), "test_fraction": float(test_fraction),
           "hash": "uint64(game)*2654435761 mod 1000; test<floor(1000*test); test..<floor(1000*(test+val)); rest train"}
    for name, mask in parts.items():
        if not np.any(mask):
            raise SystemExit("distill: split %s is empty" % name)
        out[name] = {"rows": int(np.sum(mask)), "games": int(len(np.unique(games[mask]))),
                     "game_sha256": game_digest(games[mask])}
    return out


def temperature_auto(train_target, train_mask):
    """Median over TRAIN menus of population std of VALID legal scores (STOP included); refuse flat/non-finite."""
    n = len(train_target)
    if n < 50:
        raise SystemExit("distill: temperature auto needs >=50 TRAIN menus, got %d" % n)
    stds = []
    for i in range(n):
        vals = train_target[i][train_mask[i]]
        if len(vals) < 2:
            continue
        s = float(np.std(vals.astype(np.float64), ddof=0))
        if not np.isfinite(s):
            raise SystemExit("distill: non-finite score std in a TRAIN menu")
        stds.append(s)
    if len(stds) < 50:
        raise SystemExit("distill: temperature auto has only %d usable TRAIN menus (<50)" % len(stds))
    median = float(np.median(np.asarray(stds, dtype=np.float64)))
    if not np.isfinite(median) or median <= 0.0:
        raise SystemExit("distill: temperature auto median std is %r (flat scores) - refusing" % median)
    return float(min(1.0, max(0.01, median))), median, len(stds)


def resolve_temperature(args, train_target, train_mask):
    if args.objective == "ce":
        if args.temperature is not None:
            raise SystemExit("distill: --temperature is not allowed with --objective ce (dead flag)")
        return None, None, None
    if args.temperature is None:
        raise SystemExit("distill: --objective listwise requires --temperature auto or a positive number")
    if isinstance(args.temperature, str):
        if args.temperature.strip().lower() == "auto":
            t, median, count = temperature_auto(train_target, train_mask)
            return t, median, count
        try:
            value = float(args.temperature)
        except ValueError:
            raise SystemExit("distill: --temperature must be auto or a positive float, got %r" % args.temperature)
    else:
        value = float(args.temperature)
    if not np.isfinite(value) or value <= 0.0:
        raise SystemExit("distill: --temperature must be a positive finite float, got %r" % args.temperature)
    return value, None, None


def first_argmax(values):
    """Java tie-break: strict >, first max wins."""
    best, best_i = -np.inf, -1
    for i, v in enumerate(values):
        if np.isfinite(v) and v > best:
            best = v
            best_i = i
    return best_i


def first_argmax_batch(logits, mask=None):
    """Vectorised Java first-max (lowest index on ties). Returns -1 when no finite legal value."""
    arr = np.asarray(logits, dtype=np.float32)
    if mask is not None:
        arr = np.where(mask, arr, -np.inf)
    finite = np.isfinite(arr)
    if not finite.any():
        return int(np.argmax(arr, axis=1)[0]) if arr.ndim == 2 else -1
    # np.argmax returns the first occurrence of the maximum (ties -> lowest index)
    return np.argmax(arr, axis=1)


def head_params_from_state(state):
    return {
        "mean": state["mean"].cpu().numpy(), "std": state["std"].cpu().numpy(),
        "w_obs": state["obs_layer.weight"].cpu().numpy(), "b_obs": state["obs_layer.bias"].cpu().numpy(),
        "w_cand": state["cand_layer.weight"].cpu().numpy(),
        "w_mid": state["mid.weight"].cpu().numpy(), "b_mid": state["mid.bias"].cpu().numpy(),
        "w_out": state["out.weight"].cpu().numpy().reshape(-1), "b_out": state["out.bias"].cpu().numpy(),
    }


def parent_root_meta(parent):
    info_path = os.path.join(parent, "MODEL_INFO.json")
    if not os.path.exists(info_path):
        raise SystemExit("distill: parent has no MODEL_INFO.json: %s" % parent)
    with open(info_path, encoding="utf-8") as handle:
        info = json.load(handle)
    if not isinstance(info, dict):
        raise SystemExit("distill: parent MODEL_INFO.json is not an object")
    return info


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", required=True, help="directory with RANKING.*.jsonl and decision chunks")
    parser.add_argument("--parent", required=True, help="policy root directory whose <type> head is refined")
    parser.add_argument("--type", default="BUILD_CARD")
    parser.add_argument("--out", required=True, help="output policy root directory (must not exist)")
    parser.add_argument("--objective", choices=("listwise", "ce"), default="listwise")
    parser.add_argument("--temperature", default=None,
                        help="listwise only: 'auto' or a positive float; refused for ce")
    parser.add_argument("--epochs", type=int, default=3)
    parser.add_argument("--lr", type=float, default=3e-4)
    parser.add_argument("--batch", type=int, default=256)
    parser.add_argument("--rows-per-game", type=int, default=0)
    parser.add_argument("--val-fraction", type=float, default=0.1)
    parser.add_argument("--test-fraction", type=float, default=0.2)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--freeze-trunk", action="store_true",
                        help="keep the parent's observation/candidate projections, train only the upper head")
    args = parser.parse_args()

    if os.path.exists(args.out):
        raise SystemExit("distill: output already exists (refusing overwrite): %s" % args.out)
    if not os.path.isdir(args.parent):
        raise SystemExit("distill: parent policy root does not exist: %s" % args.parent)
    if args.epochs < 1 or args.batch < 2 or args.lr <= 0:
        raise SystemExit("distill: epochs>=1, batch>=2, lr>0 required")
    started = time.time()
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    rankings, rank_stats = read_rankings(args.data)
    data = read_rows(args.data, args.type, rankings, args.rows_per_game, args.seed)
    print("distill: %d RANKING files, %d headers skipped, %d scored lines, %d legacy missing-seat, "
          "%d STOP-chosen lines" % (rank_stats["files"], rank_stats["headers_skipped"], rank_stats["scored_lines"],
                                    rank_stats["legacy_missing_seat"], rank_stats["stop_chosen"]))
    print("distill: %s rows total %d, with ranking %d, kept %d, skipped unranked/candidate/invalid/chosen "
          "= %d/%d/%d/%d" % (args.type, data["stats"]["rows_total"], data["stats"]["rows_with_ranking"],
                             len(data["obs"]), data["stats"]["unranked_rows"],
                             data["stats"]["candidate_mismatch_skipped"], data["stats"]["invalid_menu_skipped"],
                             data["stats"]["chosen_invalid_rows"]))
    train_mask, val_mask, test_mask = game_split(data["games"], args.val_fraction, args.test_fraction)
    if train_mask.sum() < 50 or val_mask.sum() < 50 or test_mask.sum() < 50:
        raise SystemExit("distill: each split needs >=50 rows; got train/val/test = %d/%d/%d"
                         % (int(train_mask.sum()), int(val_mask.sum()), int(test_mask.sum())))
    manifest = split_manifest(data["games"], train_mask, val_mask, test_mask, args.val_fraction, args.test_fraction)
    train_idx, val_idx, test_idx = np.flatnonzero(train_mask), np.flatnonzero(val_mask), np.flatnonzero(test_mask)
    temperature, temp_median, temp_menus = resolve_temperature(args, data["teacher"][train_idx], data["mask"][train_idx])
    print("distill: split train/val/test rows %d/%d/%d, temperature %r%s"
          % (len(train_idx), len(val_idx), len(test_idx), temperature,
             "" if temp_median is None else " (auto median std %.4f over %d TRAIN menus, STOP included)" % (temp_median, temp_menus)))

    parent_head = os.path.join(args.parent, args.type)
    meta, parent_params = load_exported(parent_head)
    if int(meta["obsSize"]) != int(data["obs"].shape[1]) or int(meta["candFeatures"]) != int(data["cands"].shape[2]):
        raise SystemExit("distill: parent head meta obs/cand shape does not match the chunk")
    hidden = list(meta["hidden"])
    model = Head(meta["obsSize"], meta["candFeatures"], hidden, parent_params["mean"], parent_params["std"]).to(device)
    with torch.no_grad():
        model.obs_layer.weight.copy_(torch.as_tensor(parent_params["w_obs"]))
        model.obs_layer.bias.copy_(torch.as_tensor(parent_params["b_obs"]))
        model.cand_layer.weight.copy_(torch.as_tensor(parent_params["w_cand"]))
        model.mid.weight.copy_(torch.as_tensor(parent_params["w_mid"]))
        model.mid.bias.copy_(torch.as_tensor(parent_params["b_mid"]))
        model.out.weight.copy_(torch.as_tensor(parent_params["w_out"]).reshape(1, -1))
        model.out.bias.copy_(torch.as_tensor(parent_params["b_out"]).reshape(-1)[:1])
    if args.freeze_trunk:
        for p in list(model.obs_layer.parameters()) + list(model.cand_layer.parameters()):
            p.requires_grad = False
    optimizer = torch.optim.Adam([p for p in model.parameters() if p.requires_grad], lr=args.lr)
    objective = args.objective
    if objective == "listwise":
        T = float(temperature)
    else:
        T = 1.0  # only for log_softmax stability in CE; no listwise target is used

    def batch(indices):
        return (torch.from_numpy(data["obs"][indices]).to(device),
                torch.from_numpy(data["cands"][indices]).to(device),
                torch.from_numpy(data["teacher"][indices]).to(device),
                torch.from_numpy(data["mask"][indices]).to(device),
                torch.from_numpy(data["chosen"][indices]).to(device))

    def loss_of(logits, teacher, mask, chosen):
        logits = logits.masked_fill(~mask, -1e9)
        log_probs = torch.log_softmax(logits / T, dim=1)
        if objective == "listwise":
            teacher_logits = teacher.masked_fill(~mask, -1e9)
            teacher_probs = torch.softmax(teacher_logits / T, dim=1)
            return -(teacher_probs * log_probs).sum(dim=1).mean()
        return -log_probs.gather(1, chosen.unsqueeze(1)).squeeze(1).mean()

    def evaluate(indices):
        model.eval()
        total_loss, correct1, correct3, total = 0.0, 0, 0, 0
        with torch.no_grad():
            for start in range(0, len(indices), 512):
                chunk = indices[start:start + 512]
                x, c, t, m, ch = batch(chunk)
                logits = model(x, c)
                loss = loss_of(logits, t, m, ch)
                masked_logits = logits.masked_fill(~m, -1e9)
                teacher_masked = t.masked_fill(~m, -1e9)
                best_teacher = teacher_masked.argmax(dim=1)
                ranked = torch.topk(masked_logits, k=min(3, masked_logits.shape[1]), dim=1).indices
                correct1 += int((ranked[:, 0] == best_teacher).sum())
                correct3 += int((ranked == best_teacher.unsqueeze(1)).any(dim=1).sum())
                total_loss += float(loss) * len(chunk)
                total += len(chunk)
        model.train()
        return total_loss / max(total, 1), correct1 / max(total, 1), correct3 / max(total, 1)

    rng = np.random.default_rng(args.seed)
    history, best = [], {"loss": float("inf"), "state": None, "epoch": 0}
    for epoch in range(1, args.epochs + 1):
        model.train()
        order = rng.permutation(train_idx)
        running, seen = 0.0, 0
        for start in range(0, len(order), args.batch):
            chunk = order[start:start + args.batch]
            if len(chunk) < 2:
                continue
            x, c, t, m, ch = batch(chunk)
            logits = model(x, c)
            loss = loss_of(logits, t, m, ch)
            if not torch.isfinite(loss):
                raise SystemExit("distill: loss is %r in epoch %d" % (float(loss), epoch))
            optimizer.zero_grad()
            loss.backward()
            nn.utils.clip_grad_norm_([p for p in model.parameters() if p.requires_grad], 5.0)
            optimizer.step()
            running += float(loss) * len(chunk)
            seen += len(chunk)
        val_loss, val_top1, val_top3 = evaluate(val_idx)
        row = {"epoch": epoch, "train_loss": running / max(seen, 1), "val_loss": val_loss,
               "val_agree_top1": val_top1, "val_agree_top3": val_top3}
        history.append(row)
        print(json.dumps({k: (round(v, 5) if isinstance(v, float) else v) for k, v in row.items()}), flush=True)
        if val_loss < best["loss"]:
            best = {"loss": val_loss, "state": {k: v.detach().clone() for k, v in model.state_dict().items()},
                    "epoch": epoch}
    if best["state"] is None:
        raise SystemExit("distill: no finite validation epoch selected")
    model.load_state_dict(best["state"])
    model.eval()
    test_loss, test_top1, test_top3 = evaluate(test_idx)

    export_params = head_params_from_state(model.state_dict())
    raw_weights = b"".join(np.asarray(export_params[name], dtype="<f4").reshape(-1).tobytes()
                           for name, shape in weight_layout(meta["obsSize"], meta["candFeatures"], hidden))
    new_weights_sha = hashlib.sha256(raw_weights).hexdigest()
    if new_weights_sha == meta.get("weightsSha256"):
        raise SystemExit("distill: target weights are identical to the parent (no-op) - refusing")
    if os.path.exists(args.out):
        raise SystemExit("distill: output appeared before export (refusing overwrite): %s" % args.out)
    os.makedirs(args.out, exist_ok=True)
    # Copy ONLY the non-target head directories byte-identically; no stale parent metadata/ce_metrics.
    for name in sorted(os.listdir(args.parent)):
        source = os.path.join(args.parent, name)
        if not os.path.isdir(source) or name == args.type:
            continue
        shutil.copytree(source, os.path.join(args.out, name))
    sample = np.asarray(val_idx[:min(8, len(val_idx))], dtype=np.int64)
    with torch.no_grad():
        x, c, _, _, _ = batch(sample)
        ref_logits = model(x, c).cpu().numpy()
    reference = {"inputs": data["obs"][sample].tolist(), "candidates": data["cands"][sample].tolist(),
                 "logits": ref_logits.tolist()}
    out_head = os.path.join(args.out, args.type)
    export_meta = export_from_arrays(out_head, meta["schemaHash"], meta["obsSize"], meta["candFeatures"], hidden,
                                     meta.get("clip", CLIP), export_params, reference, decision_type=args.type,
                                     model_hash_value=meta.get("modelHash"))
    if meta.get("modelHash") and export_meta.get("modelHash") != meta["modelHash"]:
        raise SystemExit("distill: modelHash not preserved in target export")
    if int(export_meta["weightsCount"]) != int(meta["weightsCount"]):
        raise SystemExit("distill: weightsCount %s != parent %s" % (export_meta["weightsCount"], meta["weightsCount"]))
    export_meta_check, exported_params = load_exported(out_head)
    worst = 0.0
    for obs_i, cand_i, exp_logit in zip(data["obs"][sample], data["cands"][sample], ref_logits):
        got = numpy_forward(exported_params, meta.get("clip", CLIP), obs_i.astype(np.float64),
                            cand_i.astype(np.float64))
        worst = max(worst, float(np.max(np.abs(got - exp_logit))))
    if worst > 1e-4:
        raise SystemExit("distill: exported forward disagrees with torch by %.3g" % worst)
    info = parent_root_meta(args.parent)
    model_info = {
        "trainer": "distill_search_ranking",
        "target": "listwise search-score softmax" if objective == "listwise" else "candidate cross-entropy",
        "objective": objective, "type": args.type, "data": args.data, "base": args.parent,
        "fine_tuned_from": parent_head, "prev": info.get("prev"),
        "chain_note": "within-lap head refinement; prev preserved so laps()/lineage cycle stays 9",
        "temperature": temperature, "temperature_includes_stop": bool(objective == "listwise" and temp_median is not None),
        "temperature_median_std": temp_median, "temperature_train_menus": temp_menus,
        "epochs": args.epochs, "lr": args.lr, "batch": args.batch, "seed": args.seed,
        "val_fraction": args.val_fraction, "test_fraction": args.test_fraction,
        "rows_train": int(len(train_idx)), "rows_val": int(len(val_idx)), "rows_test": int(len(test_idx)),
        "split_manifest": manifest, "val_loss": round(best["loss"], 6), "best_epoch": best["epoch"],
    }
    with open(os.path.join(args.out, "MODEL_INFO.json"), "w", encoding="utf-8") as handle:
        json.dump(model_info, handle, indent=1)
    with open(os.path.join(args.out, "DONE"), "w", encoding="utf-8") as handle:
        handle.write("distill complete\n")
    metrics = {
        "objective": objective, "type": args.type, "data": args.data, "parent": args.parent,
        "temperature": temperature, "temperature_includes_stop": bool(objective == "listwise" and temp_median is not None),
        "temperature_median_std": temp_median, "temperature_train_menus": temp_menus,
        "epochs": args.epochs, "lr": args.lr, "batch": args.batch, "rows_per_game": args.rows_per_game,
        "seed": args.seed, "freeze_trunk": args.freeze_trunk,
        "rows_train": int(len(train_idx)), "rows_val": int(len(val_idx)), "rows_test": int(len(test_idx)),
        "rows_usable": int(len(data["obs"])), "ranking_stats": rank_stats, "row_stats": data["stats"],
        "split_manifest": manifest, "best_epoch": best["epoch"], "val_loss": round(best["loss"], 6),
        "test_loss": round(test_loss, 6), "test_agree_top1": test_top1, "test_agree_top3": test_top3,
        "history": history, "weightsSha256": export_meta["weightsSha256"],
        "modelHash": export_meta.get("modelHash"), "seconds": round(time.time() - started, 1), "out": args.out,
    }
    with open(os.path.join(args.out, "distill_%s.json" % args.type), "w", encoding="utf-8") as handle:
        json.dump(metrics, handle, indent=1)
    print(json.dumps({k: v for k, v in metrics.items() if k not in ("history", "split_manifest")}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
