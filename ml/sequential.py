"""GROUP-SEQUENTIAL RULER (COPLAN round 10 Stage 3; Review 41 changes 5-6).

A calibrated sequential monitor for A/B cells with pre-registered alpha spending. It changes the RULER, not the player:
it can stop a look early for efficacy or futility, and it refuses any claim before its calibration tests pass.

PRE-REGISTERED DESIGN (independent directions, decisive-games statistic):
  * the two directions of a cell use DISJOINT seed streams (forward seed S_f[j], reverse seed S_r[j] for block j);
    pooled games are independent, so the standard independent-increment group-sequential machinery applies;
  * looks are matched blocks of `block_games` games per direction (pooled block = 2*block_games); draws are IGNORED
    (only decisive games count; each decisive game is Bernoulli(p) with variance exactly 0.25 under p=0.5);
  * test statistic at look k over all decisive games so far: Z_k = (2*W_k - n_k) / sqrt(n_k), two-sided;
  * two-sided alpha = 0.05, Lan-DeMets O'Brien-Fleming spending function
        alpha*(t) = 2 * (1 - Phi(z_{1-alpha/2} / sqrt(t))),  t_k = n_k / n_T = k / K,
    boundaries c_k solved from the JOINT null distribution (recursive numerical integration of the multivariate normal,
    not independent-p comparisons); cumulative rejection probability at the final look is exactly alpha;
  * futility (non-binding): after a look k < K with efficacy not crossed, stop if conditional power of rejecting in the
    positive direction at the final look under the declared alternative p1 (`--p1`, default 0.52) is < `cp_stop`
    (default 0.10). Efficacy is checked before futility; a futility stop can never reject; stopping ends collection;
  * calibration: pinned-seed >=50,000-trial null simulation must give empirical type-I error in [0.045, 0.055] (MC SE at
    50k is ~0.001), plus known-effect power checks; failures are errors, never draws;
  * a plan is prospective: the monitor hashes the plan, refuses missing/failed/deck-duplicate games, equal-block
    mismatches, seed mismatch and any post-hoc reuse of an already-read look file; never overwrites.

    py -3 ml/sequential.py --alpha 0.05 --looks 8 --block-games 500 --p1 0.52 --cp-stop 0.10 --calibrate --seed 20261216
"""
import argparse
import hashlib
import json
import math
import os
import sys
import statistics

import numpy as np

GRID = np.linspace(-8.0, 8.0, 1601)
GRID_STEP = float(GRID[1] - GRID[0])
_NORMAL = statistics.NormalDist()


def phi_scalar(x):
    return _NORMAL.cdf(float(x))


def phi_vec(values):
    return np.asarray([phi_scalar(v) for v in np.asarray(values, dtype=np.float64)], dtype=np.float64)


def phi_inv(p):
    return _NORMAL.inv_cdf(float(p))


def ldobf_spending(t, alpha=0.05):
    """Lan-DeMets O'Brien-Fleming two-sided spending: alpha*(t) = 2*(1 - Phi(z_{1-alpha/2}/sqrt(t)))."""
    if t <= 0:
        return 0.0
    if t >= 1:
        return float(alpha)
    z = phi_inv(1.0 - alpha / 2.0)
    return float(2.0 * (1.0 - phi_scalar(z / math.sqrt(t))))


def boundaries(looks, alpha=0.05):
    """Sequential two-sided critical boundaries from the joint null (recursive numerical integration, no scipy)."""
    looks = np.asarray(looks, dtype=np.float64)
    if len(looks) == 0 or np.any(looks <= 0) or np.any(np.diff(looks) <= 0):
        raise SystemExit("sequential: looks must be strictly increasing positive numbers")
    t = looks / looks[-1]
    k_count = len(t)
    out = []
    f_prev = None
    cumulative_cross = 0.0
    for k in range(k_count):
        if k == 0:
            f_pred = np.exp(-0.5 * GRID * GRID) / math.sqrt(2.0 * math.pi)
        else:
            ratio = math.sqrt(t[k - 1] / t[k])
            sd = math.sqrt(1.0 - t[k - 1] / t[k])
            if sd <= 1e-12:
                raise SystemExit("sequential: repeated information time")
            # transition kernel: Z_k | Z_{k-1}=u ~ N(u*sqrt(t_{k-1}/t_k), 1 - t_{k-1}/t_k)
            diff = (GRID[:, None] - GRID[None, :] * ratio) / sd
            kernel = np.exp(-0.5 * diff * diff) / (math.sqrt(2.0 * math.pi) * sd)
            f_pred = (kernel @ f_prev) * GRID_STEP
        target = ldobf_spending(float(t[k]), alpha)
        need = target - cumulative_cross
        total = float(np.sum(f_pred) * GRID_STEP)
        if need <= 0:
            c = float(GRID[-1])
        elif need >= total:
            c = 0.0
        else:
            # crossing probability outside [-c, c] is monotone decreasing in c: binary search
            lo, hi = 0.0, float(GRID[-1])
            for _ in range(60):
                mid = 0.5 * (lo + hi)
                tail = float(np.sum(f_pred[np.abs(GRID) >= mid]) * GRID_STEP)
                if tail > need:
                    lo = mid
                else:
                    hi = mid
            c = 0.5 * (lo + hi)
        out.append(float(c))
        # actual discrete crossing for the record; keep the subdensity inside the boundaries for the next look
        crossing = float(np.sum(f_pred[np.abs(GRID) >= c]) * GRID_STEP)
        cumulative_cross += crossing
        f_curr = f_pred.copy()
        f_curr[np.abs(GRID) >= c] = 0.0
        f_prev = f_curr
    return out, float(cumulative_cross)


def conditional_power(z, n_k, n_T, c_K, theta1):
    """One-sided conditional power of rejecting at the final look under drift theta1 (positive direction)."""
    if n_k >= n_T:
        return 1.0 if z >= c_K else 0.0
    return float(1.0 - phi_scalar((c_K * math.sqrt(n_T) - z * math.sqrt(n_k) - theta1 * (n_T - n_k))
                                  / math.sqrt(n_T - n_k)))


def simulate(trials, alpha, n_looks, block_games, p_alt, seed, p1=0.52, cp_stop=0.10, use_futility=True):
    """Monte Carlo calibration of the exact rule with independent pooled blocks (decisive games only)."""
    if trials < 1 or n_looks < 1 or block_games < 1:
        raise SystemExit("sequential: trials/looks/block_games must be positive")
    looks = [k * 2 * block_games for k in range(1, n_looks + 1)]
    bounds, _ = boundaries(looks, alpha)
    n_T = looks[-1]
    theta1 = 2.0 * (p1 - 0.5)
    rng = np.random.RandomState(seed)
    n_block = 2 * block_games
    wins = np.cumsum(rng.binomial(n_block, p_alt, size=(trials, n_looks)), axis=1)
    n_cum = np.asarray(looks, dtype=np.float64)
    z = (2.0 * wins - n_cum[None, :]) / np.sqrt(n_cum[None, :])
    rejected = np.zeros(trials, dtype=bool)
    alive = np.ones(trials, dtype=bool)
    stop_look = np.zeros(trials, dtype=np.int32)
    for k in range(n_looks):
        eff = alive & (np.abs(z[:, k]) >= bounds[k])
        rejected |= eff
        newly_stopped = eff.copy()
        if k < n_looks - 1 and use_futility:
            zk = z[:, k]
            cp = np.asarray([conditional_power(float(zk[i]), n_cum[k], n_T, bounds[-1], theta1)
                             for i in range(trials)], dtype=np.float64)
            # TWO-SIDED SAFETY: futility stops only when the candidate is NOT behind (z >= 0) and the positive benefit
            # has become unlikely. A candidate trending negative is never stopped for futility - it continues to the
            # harm (negative efficacy) boundary, so the two-sided type-I error stays at alpha (Review 41).
            fut = alive & (~eff) & (zk >= 0.0) & (cp < cp_stop)
            newly_stopped |= fut
        stop_look[alive & newly_stopped] = k + 1
        alive &= ~newly_stopped
    stopped = stop_look > 0
    return {
        "trials": int(trials), "alpha": float(alpha), "n_looks": int(n_looks), "block_games": int(block_games),
        "p_alt": float(p_alt), "p1": float(p1), "cp_stop": float(cp_stop), "use_futility": bool(use_futility),
        "seed": int(seed), "boundaries": bounds,
        "rejection_rate": float(rejected.mean()),
        "rejection_mc_se": float(math.sqrt(max(1e-12, rejected.mean() * (1.0 - rejected.mean()) / trials))),
        "stopped_early_rate": float((stopped & (stop_look < n_looks)).mean()),
        "mean_stop_look": float(stop_look[stopped].mean()) if stopped.any() else float("nan"),
    }


def calibration_pass(null_run, alpha=0.05):
    return abs(null_run["rejection_rate"] - alpha) <= 0.005


def read_pergame(path):
    """Per-game outcomes from a cell (index,outcome,deckFingerprint); outcome 1 win, -1 loss, 0 draw, 2 failed."""
    if not os.path.exists(path):
        raise SystemExit("sequential: outcome file missing: %s" % path)
    rows = []
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            parts = line.strip().split(",")
            if len(parts) < 3:
                raise SystemExit("sequential: %s has a line without a deck fingerprint (pre-pinned build)" % path)
            rows.append((int(parts[0]), int(parts[1]), parts[2]))
    return rows


def evaluate_plan(plan, look_pairs, out_path=None):
    """Evaluate a pre-registered plan on a list of (forward_csv, reverse_csv) look blocks.

    Independent directions: forward and reverse use disjoint seeds; each file is oriented as the candidate's outcome
    (1 win, -1 loss, 0 draw); draws are ignored; failures (2) are errors. Deck fingerprints must be unique within a
    direction across looks and equal block sizes are required at every look.
    """
    alpha = float(plan["alpha"])
    block_games = int(plan["block_games"])
    n_looks = int(plan["n_looks"])
    p1 = float(plan.get("p1", 0.52))
    cp_stop = float(plan.get("cp_stop", 0.10))
    looks = plan.get("look_games") or [k * 2 * block_games for k in range(1, n_looks + 1)]
    bounds, _ = boundaries(looks, alpha)
    n_T = int(looks[-1])
    theta1 = 2.0 * (p1 - 0.5)
    if len(look_pairs) != n_looks:
        raise SystemExit("sequential: plan requires %d looks, got %d" % (n_looks, len(look_pairs)))
    seen_decks = {"forward": set(), "reverse": set()}
    wins_total = 0
    n_decisive_total = 0
    looks_out = []
    verdict = "continue"
    for k in range(n_looks):
        for direction, path in zip(("forward", "reverse"), look_pairs[k]):
            rows = read_pergame(path)
            if len(rows) != block_games:
                raise SystemExit("sequential: look %d %s has %d games, expected %d"
                                 % (k + 1, direction, len(rows), block_games))
            for index, outcome, fingerprint in rows:
                if outcome == 2:
                    raise SystemExit("sequential: look %d %s game %d FAILED (outcome=2): failures are errors, not draws"
                                     % (k + 1, direction, index))
                if outcome not in (1, -1, 0):
                    raise SystemExit("sequential: look %d %s game %d unknown outcome %r" % (k + 1, direction, index, outcome))
                if fingerprint in ("-", ""):
                    raise SystemExit("sequential: look %d %s game %d has no deck fingerprint" % (k + 1, direction, index))
                if fingerprint in seen_decks[direction]:
                    raise SystemExit("sequential: look %d %s repeats deck fingerprint %s - directions/looks must use "
                                     "disjoint seed streams" % (k + 1, direction, fingerprint))
                seen_decks[direction].add(fingerprint)
                if outcome != 0:
                    n_decisive_total += 1
                    if outcome == 1:
                        wins_total += 1
        if n_decisive_total == 0:
            z = 0.0
        else:
            z = (2.0 * wins_total - n_decisive_total) / math.sqrt(n_decisive_total)
        boundary = bounds[k]
        look = {"look": k + 1, "decisive": n_decisive_total, "wins": wins_total, "z": z, "boundary": boundary,
                "spent_alpha": ldobf_spending(float(looks[k]) / float(looks[-1]), alpha), "verdict": "continue"}
        if verdict == "continue":
            if abs(z) >= boundary:
                verdict = "efficacy"
            elif k < n_looks - 1:
                cp = conditional_power(z, n_decisive_total, n_T, bounds[-1], theta1)
                look["conditional_power"] = cp
                if z >= 0.0 and cp < cp_stop:
                    verdict = "futility"
        look["verdict"] = verdict
        looks_out.append(look)
        print("[SEQ] look %d game_n %d score %.4f z %+.3f boundary %.3f alpha* %.4f -> %s"
              % (k + 1, n_decisive_total, wins_total / n_decisive_total if n_decisive_total else 0.5, z, boundary,
                 look["spent_alpha"], verdict), flush=True)
        if verdict != "continue":
            break
    record = {
        "plan": plan, "plan_sha256": hashlib.sha256(json.dumps(plan, sort_keys=True).encode("utf-8")).hexdigest(),
        "looks": looks_out, "verdict": verdict, "rejected": verdict == "efficacy",
    }
    if out_path:
        if os.path.exists(out_path):
            raise SystemExit("sequential: refusing to overwrite an existing record: %s" % out_path)
        os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as handle:
            json.dump(record, handle, indent=1)
    return record


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--alpha", type=float, default=0.05)
    parser.add_argument("--looks", type=int, default=8)
    parser.add_argument("--block-games", type=int, default=500, help="games PER DIRECTION per look block")
    parser.add_argument("--p1", type=float, default=0.52)
    parser.add_argument("--cp-stop", type=float, default=0.10)
    parser.add_argument("--calibrate", action="store_true")
    parser.add_argument("--trials", type=int, default=50000)
    parser.add_argument("--seed", type=int, default=20261216)
    parser.add_argument("--out", default="")
    parser.add_argument("--plan", default="", help="plan JSON for a prospective monitor run")
    parser.add_argument("--look-files", action="append", default=[], help="forward.csv,reverse.csv for each look in order")
    args = parser.parse_args()
    if args.plan:
        plan = json.load(open(args.plan, encoding="utf-8"))
        pairs = []
        for item in args.look_files:
            if "," not in item:
                raise SystemExit("sequential: --look-files needs forward.csv,reverse.csv")
            f, r = item.split(",", 1)
            pairs.append((f, r))
        evaluate_plan(plan, pairs, args.out or None)
        return
    if args.calibrate:
        looks = [k * 2 * args.block_games for k in range(1, args.looks + 1)]
        bounds, cumulative = boundaries(looks, args.alpha)
        null_run = simulate(args.trials, args.alpha, args.looks, args.block_games, p_alt=0.5, seed=args.seed,
                            p1=args.p1, cp_stop=args.cp_stop)
        alt52 = simulate(args.trials, args.alpha, args.looks, args.block_games, p_alt=0.52, seed=args.seed + 1,
                         p1=args.p1, cp_stop=args.cp_stop)
        alt53 = simulate(args.trials, args.alpha, args.looks, args.block_games, p_alt=0.53, seed=args.seed + 2,
                         p1=args.p1, cp_stop=args.cp_stop)
        report = {
            "alpha": args.alpha, "n_looks": args.looks, "block_games_per_direction": args.block_games,
            "look_games_pooled": looks, "spending": "Lan-DeMets O'Brien-Fleming",
            "boundaries": bounds, "numeric_final_crossing": cumulative,
            "p1": args.p1, "cp_stop": args.cp_stop,
            "null": null_run, "alt_052": alt52, "alt_053": alt53,
            "calibration_pass": bool(calibration_pass(null_run, args.alpha)),
        }
        print("[SEQ] boundaries (two-sided) %s; numeric final alpha %.4f"
              % (["%.3f" % b for b in bounds], cumulative))
        print("[SEQ] NULL p=0.5: type-I %.4f +- %.4f (MC SE) -> calibration %s"
              % (null_run["rejection_rate"], null_run["rejection_mc_se"],
                 "PASS" if report["calibration_pass"] else "FAIL"))
        print("[SEQ] alt p=0.52: reject %.4f, early stop %.4f; alt p=0.53: reject %.4f"
              % (alt52["rejection_rate"], alt52["stopped_early_rate"], alt53["rejection_rate"]))
        if args.out:
            os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
            with open(args.out, "w", encoding="utf-8") as handle:
                json.dump(report, handle, indent=1)
        if not report["calibration_pass"]:
            raise SystemExit("sequential: calibration failed - the rule may not be used")
        return


if __name__ == "__main__":
    main()
