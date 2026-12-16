"""Held-out screen for policy listwise search-ranking distillation (Review 49/49b).

Loads the joined RANKING data (same split helper and manifest as `ml/distill.py`), evaluates the parent policy head,
the listwise-distilled candidate and the matched CE control on TEST BUILD_CARD menus only, and applies the pre-registered
GO/NO-GO rule. Exit codes: 0 GO, 3 NO_GO or NO_GO_POWER, 1 error/VOID.

Choice rule (Review 49b): `choice_M = argmax over ALL legal candidates` (positions < count, Java first-max tie-break);
`invalid_pick_M` counts picks outside the legal&valid teacher mask (`score > -1e4` and finite). GO requires
`invalid_pick_M == 0` for all arms; any nonzero is an implementation/VOID error. All other screen metrics use the same
choice rule.
"""
import argparse
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import distill  # noqa: E402
from phase_model import load_exported  # noqa: E402

STOP_ID = 65535
FLIP_MIN = 0.02
D_MIN = 1500
PARENT_MISMATCH_MAX = 0.005
BOOTSTRAP_DEFAULT = 4000
BOOTSTRAP_SEED = 27018


def forward_logits(params, clip, obs, cands, counts, chunk=256):
    """Return padded logits [N, W] with -inf outside each row's legal count; finite check on legal entries."""
    n = len(obs)
    width = cands.shape[1]
    out = np.full((n, width), -np.inf, dtype=np.float64)
    mean = np.asarray(params["mean"], dtype=np.float64)
    std = np.asarray(params["std"], dtype=np.float64)
    w_obs, b_obs = params["w_obs"], params["b_obs"]
    w_cand = params["w_cand"]
    w_mid, b_mid = params["w_mid"], params["b_mid"]
    w_out, b_out = params["w_out"], params["b_out"]
    for start in range(0, n, chunk):
        end = min(n, start + chunk)
        cz = np.clip((obs[start:end].astype(np.float64) - mean) / std, -clip, clip)
        a = cz @ w_obs.T + b_obs  # [B,H1]
        bcount = counts[start:end]
        maxc = int(bcount.max())
        cc = cands[start:end, :maxc, :].astype(np.float64)
        h1 = np.maximum(a[:, None, :] + np.einsum("bkc,hc->bkh", cc, w_cand), 0.0)
        h2 = np.maximum(h1 @ w_mid.T + b_mid, 0.0)
        logits = h2 @ w_out + b_out[0]
        for r in range(end - start):
            c = int(bcount[r])
            row_logits = logits[r, :c]
            if not np.isfinite(row_logits).all():
                raise SystemExit("distill_screen: non-finite model logits")
            out[start + r, :c] = row_logits
    return out


def screen_metrics(logits, counts, teacher, mask, stop_positions, binary_stop, flip_ref_stop=None):
    """Per-row metric arrays for one model under the Review 49b all-legal choice rule.

    Returns dict with per-row arrays plus point summaries. `mask = legal & valid`; `teacher` padded scores.
    """
    n = len(counts)
    legal = np.arange(logits.shape[1])[None, :] < counts[:, None]
    weighted = np.where(legal, logits, -np.inf)
    choice = np.argmax(weighted, axis=1).astype(np.int64)
    # teacher argmax over legal & valid, first-max
    teacher_masked = np.where(mask, teacher, -np.inf)
    teacher_arg = np.argmax(teacher_masked, axis=1).astype(np.int64)
    max_valid = np.max(np.where(mask, teacher, -np.inf), axis=1).astype(np.float64)
    rows = np.arange(n)
    choice_valid = mask[rows, choice]
    invalid_pick = int(np.sum(~choice_valid))
    teacher_score_choice = teacher[rows, choice].astype(np.float64)
    regret = np.where(choice_valid, max_valid - teacher_score_choice, np.nan)
    choice_stop = choice == stop_positions
    teacher_stop = teacher_arg == stop_positions
    stop_agree = (choice_stop == teacher_stop).astype(np.float64)
    agree_top1 = (choice == teacher_arg).astype(np.float64)
    # top-3 descending with ties by lowest index (stable sort on -logit)
    order = np.argsort(-weighted, axis=1, kind="stable")
    top3_agree = np.zeros(n, dtype=np.float64)
    for i in range(n):
        top3_agree[i] = 1.0 if teacher_arg[i] in order[i, :3] else 0.0
    regret_valid = ~np.isnan(regret)
    result = {
        "n": int(n),
        "invalid_pick": invalid_pick,
        "stop_agreement_rows": stop_agree,
        "agree_top1_rows": agree_top1,
        "agree_top3_rows": top3_agree,
        "regret_rows": regret,
        "regret_valid_rows": regret_valid,
        "choice_stop_rows": choice_stop.astype(np.int64),
        "choice": choice,
    }
    result["stop_agreement"] = float(np.mean(stop_agree))
    result["agree_top1"] = float(np.mean(agree_top1))
    result["agree_top3"] = float(np.mean(top3_agree))
    result["mean_regret"] = float(np.mean(regret[regret_valid])) if regret_valid.any() else float("nan")
    result["regret_denominator"] = int(regret_valid.sum())
    result["stop_rate"] = float(np.mean(choice_stop))
    return result


def bootstrap_paired(rows_a, rows_b, games, n_boot, seed):
    """Paired game-clustered bootstrap of mean(a) - mean(b), resampling TEST games with replacement."""
    unique = np.unique(games)
    _, row_game = np.unique(games, return_inverse=True)
    g_count = len(unique)
    a = np.asarray(rows_a, dtype=np.float64)
    b = np.asarray(rows_b, dtype=np.float64)
    oka = ~np.isnan(a)
    okb = ~np.isnan(b)
    rng = np.random.RandomState(seed)
    vals = np.empty(n_boot, dtype=np.float64)
    for it in range(n_boot):
        counts = np.bincount(rng.choice(g_count, size=g_count, replace=True), minlength=g_count)
        w = counts[row_game].astype(np.float64)
        wa = w * oka
        wb = w * okb
        sa, sb = wa.sum(), wb.sum()
        if sa <= 0 or sb <= 0:
            vals[it] = np.nan
            continue
        vals[it] = float(np.sum(wa * np.where(oka, a, 0.0)) / sa - np.sum(wb * np.where(okb, b, 0.0)) / sb)
    finite = vals[np.isfinite(vals)]
    if len(finite) < 20:
        raise SystemExit("distill_screen: bootstrap has too few finite resamples")
    return {
        "n_boot": int(len(finite)),
        "mean": float(np.mean(finite)),
        "ci95_low": float(np.percentile(finite, 2.5)),
        "ci95_high": float(np.percentile(finite, 97.5)),
    }


def compare(cand, ref, games, n_boot, seed):
    out = {}
    for key, ck, rk in (
            ("stop_agreement", "stop_agreement_rows", "stop_agreement_rows"),
            ("mean_regret", "regret_rows", "regret_rows"),
            ("agree_top1", "agree_top1_rows", "agree_top1_rows")):
        boot = bootstrap_paired(cand[ck], ref[rk], games, n_boot, seed)
        ca = np.asarray(cand[ck], dtype=np.float64)
        ra = np.asarray(ref[rk], dtype=np.float64)
        ca = ca[~np.isnan(ca)]
        ra = ra[~np.isnan(ra)]
        point = float(np.mean(ca) - np.mean(ra))
        out[key] = {"point_diff": point, "ci95_low": boot["ci95_low"], "ci95_high": boot["ci95_high"],
                    "bootstrap": boot}
    return out


def load_manifest(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def verdict_from(criteria, mandatory):
    """Pure verdict truth table: VOID (exit 1) if any mandatory check fails, GO (0) iff all criteria, else NO_GO (3)."""
    if not all(mandatory.values()):
        return "VOID", 1
    if all(criteria.values()):
        return "GO", 0
    return "NO_GO", 3


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", required=True)
    parser.add_argument("--type", default="BUILD_CARD")
    parser.add_argument("--parent", required=True, help="parent policy root")
    parser.add_argument("--candidate", required=True, help="candidate policy root (listwise)")
    parser.add_argument("--ce", required=True, help="CE control policy root")
    parser.add_argument("--rows-per-game", type=int, default=0)
    parser.add_argument("--val-fraction", type=float, default=0.1)
    parser.add_argument("--test-fraction", type=float, default=0.2)
    parser.add_argument("--bootstrap", type=int, default=BOOTSTRAP_DEFAULT)
    parser.add_argument("--seed", type=int, default=BOOTSTRAP_SEED)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    if os.path.exists(args.out):
        raise SystemExit("distill_screen: output exists (refusing overwrite): %s" % args.out)
    if args.type != "BUILD_CARD":
        raise SystemExit("distill_screen: this locked screen is BUILD_CARD-only (STOP id 65535)")

    rankings, rank_stats = distill.read_rankings(args.data)
    data = distill.read_rows(args.data, args.type, rankings, args.rows_per_game, seed=1)
    games_all = data["games"]
    train_mask, val_mask, test_mask = distill.game_split(games_all, args.val_fraction, args.test_fraction)
    manifest = distill.split_manifest(games_all, train_mask, val_mask, test_mask, args.val_fraction, args.test_fraction)
    test_idx = np.flatnonzero(test_mask)

    # Exact split manifest check against both trained arms + explicit no-leakage check.
    arm_metrics = {}
    for arm, path in (("candidate", args.candidate), ("ce", args.ce)):
        mpath = os.path.join(path, "distill_%s.json" % args.type)
        if not os.path.exists(mpath):
            raise SystemExit("distill_screen: missing %s" % mpath)
        recorded = load_manifest(mpath)
        if recorded.get("split_manifest") != manifest:
            raise SystemExit("distill_screen: %s split manifest does not match the recomputed split (VOID)" % arm)
        arm_metrics[arm] = recorded
    train_games = set(np.unique(games_all[train_mask]).tolist())
    val_games = set(np.unique(games_all[val_mask]).tolist())
    test_games = set(np.unique(games_all[test_mask]).tolist())
    if (test_games & train_games) or (test_games & val_games) or (train_games & val_games):
        raise SystemExit("distill_screen: split game sets overlap (VOID)")

    # D: TEST BUILD_CARD menus with count>=2, valid_count>=2 and STOP candidate present+valid.
    counts = np.asarray(data["counts"], dtype=np.int64)
    ids = np.asarray(data["ids"], dtype=np.int64)
    mask = np.asarray(data["mask"], dtype=bool)
    teacher = np.asarray(data["teacher"], dtype=np.float32)
    chosen = np.asarray(data["chosen"], dtype=np.int64)
    obs = np.asarray(data["obs"])
    cands = np.asarray(data["cands"])
    stop_positions = np.full(len(test_idx), -1, dtype=np.int64)
    stop_invalid = 0
    invalid_reason = None
    for pos, row_index in enumerate(test_idx):
        c = int(counts[row_index])
        if c < 2:
            invalid_reason = "TEST row with count<2 at row %d" % int(row_index)
            break
        matches = np.flatnonzero(ids[row_index, :c] == STOP_ID)
        if len(matches) == 0:
            invalid_reason = "TEST BUILD_CARD menu lacks STOP id 65535 at row %d" % int(row_index)
            break
        sp = int(matches[0])
        if not bool(mask[row_index, sp]):
            stop_invalid += 1
        stop_positions[pos] = sp
    if invalid_reason is not None:
        raise SystemExit("distill_screen: " + invalid_reason)
    if stop_invalid > 0:
        raise SystemExit("distill_screen: %d TEST menus have invalid STOP score (VOID)" % stop_invalid)

    D = len(test_idx)
    if D < D_MIN:
        report = {"verdict": "NO_GO_POWER", "reason": "denominator D=%d < %d" % (D, D_MIN), "D": D,
                  "split_manifest": manifest, "ranking_stats": rank_stats}
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as handle:
            json.dump(report, handle, indent=1)
        print("[SCREEN] NO_GO_POWER D=%d < %d" % (D, D_MIN), flush=True)
        return 3

    test_counts = counts[test_idx]
    test_teacher = teacher[test_idx]
    test_mask = mask[test_idx]
    test_ids = ids[test_idx]
    test_chosen = chosen[test_idx]
    test_obs = obs[test_idx]
    test_cands = cands[test_idx]
    test_stop_positions = stop_positions
    test_binary_stop = (test_chosen == test_stop_positions)
    test_games = games_all[test_idx]
    max_c = int(test_counts.max())
    # restrict arrays to legal width for speed/memory
    logits_obs = test_obs
    logits_cands = test_cands[:, :max_c, :]
    logits_teacher = test_teacher[:, :max_c]
    logits_mask = test_mask[:, :max_c]

    models = {"parent": args.parent, "candidate": args.candidate, "ce": args.ce}
    per_model = {}
    choices = {}
    for name, root in models.items():
        head = os.path.join(root, args.type)
        meta, params = load_exported(head)
        logits = forward_logits(params, float(meta.get("clip", 5.0)), logits_obs, logits_cands, test_counts)
        m = screen_metrics(logits, test_counts, logits_teacher, logits_mask, test_stop_positions, test_binary_stop)
        per_model[name] = m
        choices[name] = m["choice"]

    parent_chosen_mismatch = float(np.mean((choices["parent"] == test_stop_positions) != test_binary_stop))
    invalid_total = sum(per_model[name]["invalid_pick"] for name in models)
    finite_ok = True
    for name in models:
        for key in ("stop_agreement", "agree_top1", "agree_top3", "mean_regret", "stop_rate"):
            if not np.isfinite(per_model[name][key]):
                finite_ok = False

    comparisons = {
        "candidate_vs_parent": compare(per_model["candidate"], per_model["parent"], test_games,
                                       args.bootstrap, args.seed),
        "candidate_vs_ce": compare(per_model["candidate"], per_model["ce"], test_games, args.bootstrap, args.seed),
    }
    flip_rate = float(np.mean((choices["candidate"] == test_stop_positions) !=
                              (choices["parent"] == test_stop_positions)))
    teacher_stop_rate = float(np.mean(np.argmax(np.where(logits_mask, logits_teacher, -np.inf), axis=1) ==
                                      test_stop_positions))

    criteria = {
        "stop_agreement_beats_parent": bool(per_model["candidate"]["stop_agreement"] >
                                            per_model["parent"]["stop_agreement"] and
                                            comparisons["candidate_vs_parent"]["stop_agreement"]["ci95_low"] > 0),
        "stop_agreement_beats_ce": bool(per_model["candidate"]["stop_agreement"] >
                                        per_model["ce"]["stop_agreement"] and
                                        comparisons["candidate_vs_ce"]["stop_agreement"]["ci95_low"] > 0),
        "regret_better_parent": bool(per_model["candidate"]["mean_regret"] <
                                     per_model["parent"]["mean_regret"] and
                                     comparisons["candidate_vs_parent"]["mean_regret"]["ci95_high"] < 0),
        "regret_better_ce": bool(per_model["candidate"]["mean_regret"] < per_model["ce"]["mean_regret"] and
                                 comparisons["candidate_vs_ce"]["mean_regret"]["ci95_high"] < 0),
        "flip_rate_ge_0.02": bool(flip_rate >= FLIP_MIN),
        "top1_ge_parent": bool(per_model["candidate"]["agree_top1"] >= per_model["parent"]["agree_top1"]),
        "top1_ge_ce": bool(per_model["candidate"]["agree_top1"] >= per_model["ce"]["agree_top1"]),
    }
    mandatory = {
        "D_ge_1500": bool(D >= D_MIN),
        "invalid_pick_zero": bool(invalid_total == 0),
        "parent_chosen_mismatch_le_0.005": bool(parent_chosen_mismatch <= PARENT_MISMATCH_MAX),
        "metrics_finite": bool(finite_ok),
        "split_manifest_exact": True,
        "stop_present_valid": True,
    }
    verdict, code = verdict_from(criteria, mandatory)

    def summary(name):
        m = per_model[name]
        return {
            "invalid_pick": m["invalid_pick"],
            "stop_agreement": m["stop_agreement"],
            "agree_top1": m["agree_top1"],
            "agree_top3": m["agree_top3"],
            "mean_regret": m["mean_regret"],
            "regret_denominator": m["regret_denominator"],
            "stop_rate": m["stop_rate"],
        }

    report = {
        "verdict": verdict, "criteria": criteria, "mandatory": mandatory,
        "D": int(D), "flip_rate": flip_rate, "teacher_stop_rate": teacher_stop_rate,
        "parent_chosen_mismatch": parent_chosen_mismatch,
        "choice_rule": "argmax over ALL legal candidates (positions < count, first-max); invalid_pick = picks outside "
                       "legal&valid teacher mask (finite score > -1e4)",
        "metrics": {name: summary(name) for name in models},
        "comparisons": comparisons,
        "rules": {"flip_min": FLIP_MIN, "D_min": D_MIN, "parent_mismatch_max": PARENT_MISMATCH_MAX,
                  "bootstrap": int(args.bootstrap), "seed": int(args.seed), "stop_id": STOP_ID},
        "split_manifest": manifest, "ranking_stats": rank_stats, "row_stats": data["stats"],
        "type": args.type, "data": args.data, "parent": args.parent, "candidate": args.candidate, "ce": args.ce,
        "scale_caveat": "bestOfStop is raw logit(stopObs) on the full own observation while BUILD_CARD candidates use "
                        "symmetricScore=(logit(mine)-logit(opponent_public))/2 (symmetric=true); MULLIGAN uses a playout "
                        "score. The search argmax teacher for BUILD_CARD is therefore a mixed-scale ranking, not an "
                        "exact stop margin; the pilot measures alignment with the recorded search ranking.",
    }
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=1)
    print("[SCREEN] verdict %s D=%d flip=%.4f parent_mismatch=%.4f" % (verdict, D, flip_rate, parent_chosen_mismatch),
          flush=True)
    for name in ("parent", "candidate", "ce"):
        m = per_model[name]
        print("[SCREEN] %-9s stop_agree %.4f regret %.5f top1 %.4f invalid_pick %d" %
              (name, m["stop_agreement"], m["mean_regret"], m["agree_top1"], m["invalid_pick"]), flush=True)
    for key in ("stop_agreement", "mean_regret", "agree_top1"):
        cp = comparisons["candidate_vs_parent"][key]
        cc = comparisons["candidate_vs_ce"][key]
        print("[SCREEN] diff %-14s vs parent %+.5f [%+.5f,%+.5f] | vs ce %+.5f [%+.5f,%+.5f]" %
              (key, cp["point_diff"], cp["ci95_low"], cp["ci95_high"],
               cc["point_diff"], cc["ci95_low"], cc["ci95_high"]), flush=True)
    print("[SCREEN] criteria %s" % json.dumps(criteria), flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
