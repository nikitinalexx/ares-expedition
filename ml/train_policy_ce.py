"""Train the policy the way it is USED: pick one of the offered candidates (softmax over the candidate set).

Why this file exists. The old trainer (`train_all.py`) feeds the model the features of the **taken** candidate only and
trains a binary classifier "will I win this game if I take it" against the game outcome. The other candidates of the same
decision are never scored, although at play time the agent compares their logits. That objective has no term that can
distinguish the better of two offered cards, and its only "signal" is a game-level outcome attached to one action - which
is exactly the drift this project kept measuring (every retrain worse than its parent, three nights in a row).

Here the label is the CHOSEN INDEX inside the candidate set and the loss is cross-entropy over the candidates, which is
the same function the engine computes when it picks argmax. Optional outcome weighting is available but OFF by default.

    py -3 ml/train_policy_ce.py --data DIR --out BUNDLE [--prev BUNDLE] [--epochs 3] [--rows-per-game 8]
                               [--max-chunks-per-type 10] [--outcome-weight 0.0]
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
import ares_data  # noqa: E402
from phase_model import export_from_arrays, load_exported, model_hash  # noqa: E402

CLIP = 5.0
# Per-type metrics of the last PG update (KL, clip fraction, advantage SNR, entropy), see the --ppo-clip argument.
PG_PULSE = {}
CATEGORICAL = ["BLUE_INPUT", "BUILD_CARD", "BUILD_INPUT", "BUILD_PAYMENT", "DISCARD_CARDS", "DRAFT_CARDS",
               "MULLIGAN", "PERFORM_BLUE_ACTION", "PICK_CORPORATION", "PICK_PHASE", "SELL_CARDS",
               "SELL_CARDS_LAST_ROUND", "STANDARD_ACTION", "UNMI_RT"]


def pg_uniform_loss(logits, chosen, behaviour, weight, max_ratio=20.0):
    """Behavior-corrected REINFORCE surrogate for the known uniform-mixture behavior b.

    The off-policy objective is -E_b[(pi/b) * A]: its gradient is -E_b[A (pi/b) grad log pi].
    Multiplying by log pi (the old implementation) adds a spurious (1 + log pi) factor and
    flips/explodes gradients when a chosen action is unlikely; L923 showed entropy collapse.
    `behaviour` is the exact probability b(chosen|s) under the generator mixture.
    """
    log_pi = torch.log_softmax(logits, dim=1)
    taken = log_pi.gather(1, chosen.unsqueeze(1)).squeeze(1)
    ratio = (torch.exp(taken) / behaviour).clamp(max=max_ratio)
    return -(weight * ratio).mean()


def validate_pg_adv_clip(objective, low, high):
    """Policy-gradient advantages must keep their sign (L925 post-mortem)."""
    if objective in ("pg", "pg-uniform") and low >= 0.0:
        raise SystemExit(
            "--objective %s needs a signed --adv-weight-clip with low < 0 (got %s,%s): "
            "clamping negative outcome advantages to a positive floor turns REINFORCE into "
            "positive reweighting of every taken action and destroys the policy gradient sign"
            % (objective, low, high))


def parse_explore_spec(spec):
    """`TYPE:q,TYPE:q` -> {TYPE: float}; malformed entries are ignored only if not shaped like a pair."""
    out = {}
    for part in str(spec or "").split(","):
        if ":" in part:
            name, value = part.split(":", 1)
            try:
                out[name.strip().upper()] = float(value)
            except ValueError:
                continue
    return out


def generation_recipes(manifest, data_spec="", packed_spec=""):
    """Recipe dicts carried by a pack manifest and/or recipe.json next to raw chunks."""
    recipes = []
    if isinstance(manifest, dict):
        recorded = manifest.get("recipe")
        if isinstance(recorded, list):
            recipes.extend(r for r in recorded if isinstance(r, dict))
        elif isinstance(recorded, dict):
            recipes.append(recorded)
    for part in (str(data_spec or "").split(",") + str(packed_spec or "").split(",")):
        directory = part.strip()
        if not directory:
            continue
        path = os.path.join(directory, "recipe.json")
        if os.path.isfile(path):
            try:
                with open(path, encoding="utf-8-sig") as handle:
                    loaded = json.load(handle)
                if isinstance(loaded, dict):
                    recipes.append(loaded)
            except (OSError, ValueError):
                continue
    return recipes


def recipe_generation_flags(recipe):
    """Effective generator flags: bundle RUN.json, then recorded flags, then --set overrides."""
    flags = {}
    generator = recipe.get("generator")
    if generator and generator != "zero" and os.path.isdir(str(generator)):
        run_json = os.path.join(str(generator), "RUN.json")
        if os.path.isfile(run_json):
            try:
                with open(run_json, encoding="utf-8-sig") as handle:
                    flags.update(json.load(handle).get("flags") or {})
            except (OSError, ValueError):
                pass
    flags.update(recipe.get("flags") or {})
    for entry in recipe.get("set") or []:
        if isinstance(entry, str) and "=" in entry:
            key, value = entry.split("=", 1)
            flags[key.strip()] = value.strip()
    return flags


def validate_pg_behaviour(args, manifest, decisions):
    """Refuse pg/pg-uniform when the behaviour formula is not what generated this corpus (audit L903/L913).

    The formula b(a|s) = (1-q)*1[a=argmax pi_prev] + q/K is true only for a type that the generator handled with the
    policy (search off for that type) and with uniform exploration probability q matching --behaviour. A search-ranked
    type records the search's choice (different from policy argmax ~45% of rows), and a zero-seed corpus was uniform
    random. Without a recipe proving the mixture, fail loud instead of applying a wrong importance ratio.
    """
    if args.objective not in ("pg", "pg-uniform"):
        return
    recipes = generation_recipes(manifest, args.data, args.packed)
    if not recipes:
        raise SystemExit("--objective %s needs corpus recipe metadata (manifest recipe or recipe.json) proving the "
                         "generator's search/explore behaviour" % args.objective)
    for recipe in recipes:
        if recipe.get("zero") or recipe.get("generator") == "zero":
            raise SystemExit("--objective %s cannot train on a --zero corpus: its behaviour is uniform random, not "
                             "the policy mixture" % args.objective)
        flags = recipe_generation_flags(recipe)
        search = str(flags.get("ares.agent.search", "")).strip().lower()
        search_on = search not in ("", "off", "false", "none")
        search_types = {part.strip().upper() for part in str(flags.get("ares.agent.search.types", "")).split(",")
                        if part.strip()}
        explore = parse_explore_spec(recipe.get("explore", ""))
        for decision in decisions:
            if search_on and (not search_types or decision.upper() in search_types):
                raise SystemExit("--objective %s is invalid for %s: the corpus recipe shows search=%s handled this "
                                 "type, so the taken action is the search's choice, not (1-q)*argmax(policy)+q/K"
                                 % (args.objective, decision, search))
            q = explore.get(decision.upper(), 0.0)
            if abs(q - args.behaviour) > 1e-9:
                raise SystemExit("--objective %s: --behaviour %s does not match the recipe's explore probability "
                                 "%s for %s" % (args.objective, args.behaviour, q, decision))


class Head(nn.Module):
    """Linear(feat)->h1 over every candidate, shared observation projection, then the same per-candidate tail."""

    def __init__(self, obs_size, cand_features, hidden, mean=None, std=None):
        super().__init__()
        h1, h2 = hidden
        self.obs_layer = nn.Linear(obs_size, h1)
        self.cand_layer = nn.Linear(cand_features, h1, bias=False)
        self.mid = nn.Linear(h1, h2)
        self.out = nn.Linear(h2, 1)
        self.register_buffer("mean", torch.zeros(obs_size) if mean is None else torch.as_tensor(mean, dtype=torch.float32))
        self.register_buffer("std", torch.ones(obs_size) if std is None else torch.as_tensor(std, dtype=torch.float32))

    def forward(self, obs, cands):
        z = torch.clamp((obs - self.mean) / self.std, -CLIP, CLIP)
        a = self.obs_layer(z).unsqueeze(1)
        h1 = torch.relu(a + self.cand_layer(cands))
        h2 = torch.relu(self.mid(h1))
        return self.out(h2).squeeze(-1)


def cap_per_game(games, k, rng):
    order = np.lexsort((rng.random(len(games)), games))
    g = games[order]
    first = np.r_[True, g[1:] != g[:-1]]
    group_start = np.maximum.accumulate(np.where(first, np.arange(len(g)), 0))
    return np.sort(order[(np.arange(len(g)) - group_start) < k])


def load_type(directory, decision, rows_per_game, max_chunks, seed, drop_seat=-1):
    """obs [N,obs], cands [N,maxCand,feat], chosen [N], count [N], outcome [N], game [N] for one decision type."""
    rng = np.random.default_rng(seed)
    files = ares_data.chunk_paths(directory, decision)
    if max_chunks and len(files) > max_chunks:
        # Sample the chunks instead of taking the first N: with a wide iteration (tens of thousands of games) the first N
        # thousand games are one part of the run, not a sample of it.
        picked = np.random.default_rng(seed).choice(len(files), max_chunks, replace=False)
        files = [files[i] for i in sorted(picked)]
    obs, cands, chosen, ids, count, outcome, game, margin, seat, step = [], [], [], [], [], [], [], [], [], []
    for path in files:
        schema, rows = ares_data.read_decisions(path)
        if not len(rows):
            continue
        if rows_per_game:
            keep = cap_per_game(rows["game"].astype(np.uint64), rows_per_game, rng)
            rows = rows[keep]
            if not len(rows):
                continue
        obs.append(rows["obs"].astype(np.float32))
        cands.append(rows["feat"].astype(np.float32))
        chosen.append(rows["chosen"].astype(np.int64))
        ids.append(rows["ids"].astype(np.int64))
        count.append(rows["count"].astype(np.int64))
        outcome.append(rows["outcome"].astype(np.float32))
        margin.append(rows["margin"].astype(np.float32))
        game.append(rows["game"].astype(np.uint64))
        seat.append(rows["seat"].astype(np.int64))
        step.append(rows["step"].astype(np.int64))
    if not obs:
        return None
    data = {"obs": np.concatenate(obs), "cands": np.concatenate(cands), "chosen": np.concatenate(chosen),
            "ids": np.concatenate(ids),
            "count": np.concatenate(count), "outcome": np.concatenate(outcome), "game": np.concatenate(game),
            "margin": np.concatenate(margin), "seat": np.concatenate(seat), "step": np.concatenate(step),
            "obsSize": schema["obsSize"], "candFeatures": schema["candidateFeatures"], "schemaHash": schema["hash"]}
    # rows with a single candidate teach nothing about ranking
    keep = data["count"] >= 2
    if drop_seat >= 0:
        # seat 3 is a LEAGUE MEMBER (`DecisionLogs.seatOf`): a policy we are not training. Keeping its rows would pull the
        # new policy toward the old checkpoint, and positions cannot mark the seat because they swap every game.
        keep = keep & (data["seat"] != drop_seat)
    for key in ("obs", "cands", "chosen", "ids", "count", "outcome", "game", "margin", "seat", "step"):
        data[key] = data[key][keep]
    return data


def load_packed_type(directory, decision, manifest, rows_per_game=0, max_chunks=0, seed=1, seat=-1, drop_seat=-1):
    """The same dict as load_type, from a pack: real candidates only, no padding to the menu maximum.

    The raw loader allocates [rows, maxCand, features] (for BUILD_INPUT that is 12 x 269 for a row that usually has 7),
    which is why it needed a chunk subset to fit in RAM. The packed view gathers [batch, kmax, features] for the batch
    being trained on, so a full corpus costs the real candidate bytes and nothing else.

    The cross-type de-duplication mask is NOT used here: the same state recorded for two different decision types is a
    legitimate row for each of those heads, and dropping it would silently shrink a policy corpus. The mask exists for the
    value pool, where one state must count once.
    """
    data = ares_data.open_packed_type(directory, decision, manifest) if decision in manifest.get("types", {}) else None
    if data is None or "cands" not in data:
        return None
    keep = np.asarray(data["count"]) >= 2
    if rows_per_game:
        # Same meaning as in the raw loader: a memory guard on how many states of one game are kept. cap_per_game
        # returns POSITIONS, so it has to be turned into a row mask before the two filters are combined.
        rng = np.random.default_rng(seed)
        picked = cap_per_game(np.asarray(data["game"]).astype(np.uint64), rows_per_game, rng)
        row_keep = np.zeros(len(keep), dtype=bool)
        row_keep[picked] = True
        keep = keep & row_keep
    if max_chunks:
        print(f"  {decision:22s} note: --max-chunks-per-type is applied when packing (ml/pack_dataset.py), not here")
    if not keep.any():
        return None
    if seat >= 0:
        # The interaction corpus is generated with ONE policy per seat and two different ones. Training the policy on both
        # seats' rows teaches the average of the two policies, and the average of two strong players is worse than either
        # (measured 19/11: val loss 1.11 -> 1.97, 31% against SMART). Training only on OUR seat keeps the opponent's
        # different play in the states (which is the point) while the action target stays our own policy.
        keep = keep & (np.asarray(data["seat"]) == seat)
        if not keep.any():
            return None
    if drop_seat >= 0:
        keep = keep & (np.asarray(data["seat"]) != drop_seat)
        if not keep.any():
            return None
    # seat and step MUST be filtered with the rest: gae_lookup joins on both, and a row array that kept its original
    # length while the others shrank crashed the join with a broadcast error (measured 27/11).
    for key in ("obs", "cands", "ids", "chosen", "count", "outcome", "game", "margin", "seat", "step"):
        data[key] = data[key][keep]
    return data


def warm_start(model, bundle, decision):
    """The parent bundle's head for this type, with the observation projection padded if the encoder grew."""
    path = os.path.join(bundle, decision)
    if not os.path.isdir(path):
        return False
    meta, params = load_exported(path)
    if params["w_cand"].shape != model.cand_layer.weight.shape or params["w_mid"].shape != model.mid.weight.shape:
        return False
    old = params["mean"].shape[0]
    new = model.obs_layer.in_features
    if old > new:
        return False
    with torch.no_grad():
        model.obs_layer.weight.zero_()
        model.obs_layer.weight[:, :old].copy_(torch.as_tensor(params["w_obs"]))
        model.obs_layer.bias.copy_(torch.as_tensor(params["b_obs"]))
        model.mean.zero_()
        model.mean[:old].copy_(torch.as_tensor(params["mean"]))
        model.std.fill_(1.0)
        model.std[:old].copy_(torch.as_tensor(params["std"]))
        model.cand_layer.weight.copy_(torch.as_tensor(params["w_cand"]))
        model.mid.weight.copy_(torch.as_tensor(params["w_mid"]))
        model.mid.bias.copy_(torch.as_tensor(params["b_mid"]))
        model.out.weight.copy_(torch.as_tensor(params["w_out"]).reshape(1, -1))
        model.out.bias.copy_(torch.as_tensor(params["b_out"]).reshape(-1)[:1])
    return True


def load_value_params(directory):
    """The exported value model (mean, std, w1, b1, w2, b2, w3, b3) as numpy arrays, for the advantage baseline.

    Residual models validate their exact metadata and zero-score-weight/mean/std contract; value_of adds the exact
    score-difference term so no caller can score a residual model raw.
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
        params["kind"] = rc.KIND
        params["residual"] = dict(meta["residual"])
    else:
        params["kind"] = rc.LEGACY_KIND
    params["meta"] = meta
    return params

def value_of(obs, value, raw=False):
    """V(s) of a batch of observations, torch tensors, same numerics as the Java inference.

    `raw=True` returns the output before the sigmoid: for a margin-trained critic that number IS the predicted margin/20,
    which is the scale a "how many points is this worth" advantage has to be compared on. For a residual model the
    raw output is the absolute margin/20 (`raw_network_logit + (own - opp) / 20`), exact as in Java.
    """
    z = torch.clamp((obs - value["mean"]) / value["std"], -value["clip"], value["clip"])
    h1 = torch.relu(z @ value["w1"].T + value["b1"])
    h2 = torch.relu(h1 @ value["w2"].T + value["b2"])
    logit = h2 @ value["w3"] + value["b3"]
    if value.get("kind") == "value_mlp_residual":
        import residual_common as rc
        meta = value.get("meta")
        if not isinstance(meta, dict):
            raise SystemExit("residual model requires validated metadata; refusing raw scoring")
        rc.validate_residual_metadata(meta, require_kind=True)
        r = meta["residual"]
        obs_t = obs if isinstance(obs, torch.Tensor) else torch.as_tensor(obs, dtype=logit.dtype)
        own = obs_t[..., int(r["ownColumn"])].to(dtype=logit.dtype, device=logit.device)
        opp = obs_t[..., int(r["oppColumn"])].to(dtype=logit.dtype, device=logit.device)
        logit = logit + (own - opp) / float(r["marginScale"])
    return logit if raw else torch.sigmoid(logit)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", default="")
    parser.add_argument("--out", required=True)
    parser.add_argument("--prev", default="")
    parser.add_argument("--epochs", type=int, default=3)
    parser.add_argument("--rows-per-game", type=int, default=8)
    parser.add_argument("--max-chunks-per-type", type=int, default=10,
                        help="a subset of the chunks keeps the candidate tensors (N x K x features) in RAM")
    parser.add_argument("--lr-per-type", default="",
                        help="TYPE:lr,... overrides --lr for those decision types. The phase head moves far more per step "
                             "than BUILD_CARD at the same lr (measured 25/11: KL 0.375 vs 0.006 at 1e-5), so the step "
                             "must be per type")
    parser.add_argument("--anchor", default="",
                        help="bundle to hold the model close to (the parent). With --anchor-weight > 0 the loss adds a "
                             "distillation term to the anchor's distribution, so a latent-plan run cannot drift the base "
                             "style it was supposed to keep: measured, imitating nudged games without it cost 7 points "
                             "against SMART while the same budget without nudges cost nothing")
    parser.add_argument("--anchor-weight", type=float, default=0.0,
                        help="weight of the anchor term (0 = off). It only binds where the anchor is confident, so a "
                             "small value lets the code-conditioned rows deviate while the rest of the state space stays")
    parser.add_argument("--anchor-code", type=int, default=-1,
                        help="apply the anchor only to rows whose plan code equals this value (-1 = all rows): the "
                             "deployed style is usually code 0")
    parser.add_argument("--outcome-weight", type=float, default=0.0,
                        help="0 = pure candidate cross-entropy; >0 also weights each row by the game outcome")
    parser.add_argument("--objective", default="ce", choices=["ce", "pg-uniform", "pg", "ppo"],
                        help="ce: imitate the chosen candidate. pg: the rows were generated by the policy of --prev with "
                             "probability (1-q) and by a uniformly random pick with probability q (the exploration "
                             "generator), so the behaviour probability is b(a|s) = (1-q)*1[a=argmax pi_prev] + q/K and the "
                             "importance ratio pi_new/b is exact; the loss is -E[(pi/b) A grad log pi], A = outcome - V(s). "
                             "Needs --adv-value-model and --prev")
    parser.add_argument("--behaviour", type=float, default=1.0,
                        help="q of the pg objective: probability that the generator picked a candidate uniformly at random "
                             "(1.0 = the whole type was explored, 0.35 = a bounded share so the games stay coherent)")
    parser.add_argument("--card-weights", default="",
                        help="JSON of per-card advantages (ml/card_weights.py). For BUILD_CARD rows the loss weight is "
                             "scaled by (1 + alpha * advantage): the card-level estimate is stable across halves of the "
                             "data, where the row-level advantage is noise")
    parser.add_argument("--card-weight-alpha", type=float, default=0.15)
    parser.add_argument("--relabel", default="",
                        help="`card-advantage`: for BUILD_CARD rows replace the label with the best candidate by its "
                             "per-card advantage (ml/card_weights.py). This is offline policy improvement on the states we "
                             "actually visited: the head learns to prefer cards that went better than the critic expected, "
                             "instead of imitating the card the old policy happened to take")
    parser.add_argument("--adv-target", default="outcome", choices=["outcome", "margin"],
                        help="what the advantage is measured in: the win (win - P(win)) or the score (margin/20 - V's "
                             "prediction), which is the scale the printed card points live on")
    parser.add_argument("--adv-normalize", action="store_true",
                        help="normalise the advantage per batch (mean 0, std 1): the pg step")
    parser.add_argument("--entropy", type=float, default=0.0,
                        help="coefficient of an entropy bonus on the policy's own distribution (0 = off). The loop trains on "
                             "its own argmax, which sharpens the choice every iteration until one option takes everything "
                             "(phase 5 went 20%% -> 2.2%%). The bonus keeps mass on the alternatives inside the legal menu, "
                             "so a mismatch of the argmax for one context can be corrected by the next update instead of "
                             "being amplified")
    parser.add_argument("--adv-weight-clip", default="0.2,3.0",
                        help="clip of the advantage weight that scales the cross-entropy (for pg/pg-uniform it must be "
                             "signed with low < 0; a positive floor destroys the advantage sign, L925). Signed, unbounded weights make "
                             "the objective unbounded below (measured 2026-11-16: PICK_PHASE val loss 860, train loss -20), "
                             "because driving a taken action's probability to zero lowers the loss without limit. A strictly "
                             "positive clipped weight turns the step into reweighting: rows whose game went better than the "
                             "critic promised count more, rows that went worse count less, and the loss stays a bounded "
                             "cross-entropy. `0,0` restores the old unbounded behaviour (not recommended)")
    parser.add_argument("--max-ratio", type=float, default=20.0,
                        help="cap of the importance ratio, so one confident wrong row cannot dominate a batch")
    parser.add_argument("--ppo-clip", type=float, default=0.2,
                        help="drift threshold for the pulse, and the PPO clip epsilon for --objective ppo: the fraction of "
                             "rows where pi_new/pi_old is outside [1-e, 1+e]")
    parser.add_argument("--gae-weight", type=float, default=0.0,
                        help="CE weighting by the per-decision GAE advantage (with --gae): weight = clip(1 + a*A, 0.2, 3.0). "
                             "Unlike PPO on self-generated decisions, this keeps the SEARCH as the teacher and uses the "
                             "advantage only to up-weight the decisions that beat the critic, so it trains on the "
                             "deployment distribution")
    parser.add_argument("--gae", default="",
                        help="advantage sidecar from ml/gae.py (npz with game/seat/step/advantage): the per-DECISION "
                             "advantage for --objective ppo; when set, the training pools are joined to it by (game,seat,step)")
    parser.add_argument("--behaviour-temperature", type=float, default=1.0,
                        help="the temperature of the policy that GENERATED the ppo corpus (ares.agent.temperature): the "
                             "behaviour b(a|s) = softmax(old_logits / T) at the taken action")
    parser.add_argument("--min-outcome", type=float, default=0.0,
                        help="train only on rows of games with at least this outcome (0.5 = wins only): behaviour cloning "
                             "from successes instead of from the average of all games")
    parser.add_argument("--adv-constant", type=float, default=-1.0,
                        help="use a CONSTANT baseline instead of the value model: A = outcome - c (margin - c for "
                             "--adv-target margin), c >= 0. The learned baseline is only useful when it is calibrated on "
                             "the CURRENT policy's states; a foreign value can anti-correlate with the outcome and push "
                             "the policy the wrong way (measured 25/11: two updates on v_pop4k_s1 lost 7.5 points)")
    parser.add_argument("--adv-value-model", default="",
                        help="value model folder: weight every row by (outcome - V(s)), i.e. a policy-gradient step on "
                             "the real objective instead of pure imitation")
    parser.add_argument("--drop-seat", type=int, default=-1,
                        help="drop rows of this seat: 3 = a league member, i.e. a policy we are not training (DecisionLogs.seatOf)")
    parser.add_argument("--seat", type=int, default=-1,
                        help="train on one seat's rows only (-1 = all). The loop's corpora are AGENT vs AGENT with the same "
                             "policy, so both seats are the same teacher and all rows are useful; a corpus of two DIFFERENT "
                             "policies must be filtered, or the policy learns their average")
    parser.add_argument("--hidden", default="256,128")
    parser.add_argument("--lr", type=float, default=3e-4)
    parser.add_argument("--batch", type=int, default=512)
    parser.add_argument("--val-fraction", type=float, default=0.1)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--types", default="")
    parser.add_argument("--packed", default="",
                        help="a directory made by ml/pack_dataset.py --candidates: read the packed candidate "
                             "block (real candidates only) instead of the padded raw chunks")
    parser.add_argument("--device", default="auto")
    args = parser.parse_args()
    if args.objective != "ce":
        if args.outcome_weight > 0:
            raise SystemExit("--outcome-weight only applies to the CE objective; with --objective %s it would be "
                             "silently ignored" % args.objective)
        if args.card_weights.strip():
            raise SystemExit("--card-weights only apply to the CE objective; with --objective %s they would be "
                             "silently ignored" % args.objective)
    if args.gae_weight > 0 and not args.gae:
        raise SystemExit("--gae-weight needs --gae (the per-decision advantage sidecar); without it the weight "
                         "would be silently ignored")
    if (args.anchor or args.anchor_code >= 0) and args.anchor_weight <= 0:
        raise SystemExit("--anchor/--anchor-code need --anchor-weight > 0; otherwise the anchor is loaded/read "
                         "nowhere and would be silently ignored")
    if not args.card_weights and args.card_weight_alpha != 0.15:
        raise SystemExit("--card-weight-alpha needs --card-weights; otherwise the alpha would be silently ignored")
    if args.device not in ("auto", "cpu", "cuda"):
        raise SystemExit("--device must be auto, cpu or cuda, got %r" % args.device)
    from plan_gate import require_launch_gate
    require_launch_gate(" ".join(sys.argv))

    started = time.time()
    torch.manual_seed(args.seed)
    device = (torch.device("cuda" if torch.cuda.is_available() else "cpu")
              if args.device == "auto" else torch.device(args.device))
    decisions = [t for t in (args.types.split(",") if args.types else CATEGORICAL) if t]
    hidden = [int(x) for x in args.hidden.split(",")]
    low_weight, high_weight = (float(x) for x in args.adv_weight_clip.split(","))
    if low_weight > 0 and high_weight <= low_weight:
        raise SystemExit(f"--adv-weight-clip needs low < high, got {args.adv_weight_clip}")
    validate_pg_adv_clip(args.objective, low_weight, high_weight)

    pools, val_pools = {}, {}
    card_weights = {}
    if args.card_weights:
        payload = json.load(open(args.card_weights, encoding="utf-8"))
        card_weights = {int(card): float(value) for card, value in payload.get("cards", {}).items()}
        print(f"card weights: {len(card_weights)} cards from {args.card_weights}, alpha {args.card_weight_alpha}")

    # `--packed` may be a comma-separated list of packs: REPLAY. Training only on the newest corpus is how a self-play loop
    # loses the styles it abandoned (owner, 2026-11-18), so the last few iterations are mixed into every epoch.
    pack_dirs = [part.strip() for part in (args.packed or "").split(",") if part.strip()]
    if len(pack_dirs) > 1:
        # A pack keeps `cands` and `ids` as LAZY row views (PackedCandidates / PackedIdView). Concatenating two packs by
        # numpy would keep the first pack's view while the row arrays carry rows of both, i.e. every label would point at
        # the wrong candidates - a silent misalignment that CUDA then reports as an out-of-bounds gather (measured
        # 18/11). The honest fix is a merged pack on disk (ml/pack_merge.py), so this refuses instead of guessing.
        raise SystemExit("policy replay needs a merged pack: pass one pack, or build it with ml/pack_merge.py")
    manifest = ares_data.open_pack(pack_dirs[0]) if pack_dirs else None
    validate_pg_behaviour(args, manifest, decisions)
    gae_keys = gae_adv = None
    if args.gae:
        g = np.load(args.gae)
        gae_keys = ((g["game"].astype(np.uint64) << np.uint64(18))
                    | (g["seat"].astype(np.uint64) << np.uint64(16))
                    | g["step"].astype(np.uint64))
        order = np.argsort(gae_keys)
        gae_keys = gae_keys[order]
        gae_adv = g["advantage"].astype(np.float32)[order]
        print(f"GAE: {len(gae_keys)} decisions from {args.gae}")

    def gae_lookup(pool):
        k = ((np.asarray(pool["game"]).astype(np.uint64) << np.uint64(18))
             | (np.asarray(pool["seat"]).astype(np.uint64) << np.uint64(16))
             | np.asarray(pool["step"]).astype(np.uint64))
        pos = np.clip(np.searchsorted(gae_keys, k), 0, len(gae_keys) - 1)
        found = gae_keys[pos] == k
        missing = int((~found).sum())
        if missing:
            print(f"  GAE join: {missing} rows without an advantage (weight 0)")
        return np.where(found, gae_adv[pos], 0.0).astype(np.float32)

    for decision in decisions:
        if pack_dirs:
            data = load_packed_type(pack_dirs[0], decision, manifest, args.rows_per_game,
                                    args.max_chunks_per_type, args.seed, args.seat, args.drop_seat)
        else:
            data = load_type(args.data, decision, args.rows_per_game, args.max_chunks_per_type, args.seed, args.drop_seat)
        if data is None or len(data["obs"]) < 100:
            print(f"  {decision:22s} skipped (no usable rows)")
            continue
        if args.min_outcome > 0:
            keep = data["outcome"] >= args.min_outcome
            for key in ("obs", "cands", "chosen", "ids", "count", "outcome", "game", "margin", "seat", "step"):
                data[key] = data[key][keep]
            if len(data["obs"]) < 100:
                print(f"  {decision:22s} skipped ({int(keep.sum())} rows above outcome {args.min_outcome})")
                continue
            print(f"  {decision:22s} filtered to {int(keep.sum())} rows of games with outcome >= {args.min_outcome}")
        if args.relabel == "card-advantage" and decision == "BUILD_CARD" and card_weights:
            relabelled = 0
            for row in range(len(data["chosen"])):
                count = int(data["count"][row])
                ids = data["ids"][row][:count]
                best, best_value = -1, -1e9
                for index in range(count):
                    card = int(ids[index])
                    if card == 0xFFFF or card not in card_weights:
                        continue
                    if card_weights[card] > best_value:
                        best_value = card_weights[card]
                        best = index
                if best >= 0:
                    data["chosen"][row] = best
                    relabelled += 1
            print(f"  {decision:22s} relabelled {relabelled} rows by the per-card advantage")

        split_key = (data["game"] * np.uint64(2654435761)) % np.uint64(1000)
        val = split_key < int(1000 * args.val_fraction)

        def take(value, mask):
            # Row-aligned values are split; anything else (widths, schema hashes, lazy views) is passed through. A packed
            # view is not an ndarray, but it has a shape and supports a boolean mask, so a full corpus can be split
            # without materialising the padded candidate tensor.
            aligned = getattr(value, "shape", None) is not None and len(value) == len(mask)
            return value[mask] if aligned else value

        pools[decision] = {k: take(v, ~val) for k, v in data.items()}
        val_pools[decision] = {k: take(v, val) for k, v in data.items()}
        if gae_keys is not None:
            pools[decision]["adv"] = gae_lookup(pools[decision])
            val_pools[decision]["adv"] = gae_lookup(val_pools[decision])
        print(f"  {decision:22s} train {len(pools[decision]['obs']):7d}  val {len(val_pools[decision]['obs']):6d}  "
              f"candidates {data['cands'].shape[1]}")
    if not pools:
        raise SystemExit("no usable decision types")

    obs_size = next(iter(pools.values()))["obsSize"]
    models = {}
    parents = {}
    warm_started = []
    warm_skipped = []
    for decision, data in pools.items():
        model = Head(obs_size, data["candFeatures"], hidden).to(device)
        if args.prev and warm_start(model, args.prev, decision):
            print(f"  {decision:22s} warm start from the parent")
            warm_started.append(decision)
        else:
            warm_skipped.append(decision)
        models[decision] = model
        if args.objective in ("pg", "pg-uniform", "ppo"):
            parent = Head(obs_size, data["candFeatures"], hidden).to(device)
            if not (args.prev and warm_start(parent, args.prev, decision)):
                raise SystemExit(f"{decision}: the pg objective needs the generating model in --prev")
            parent.eval()
            for parameter in parent.parameters():
                parameter.requires_grad = False
            parents[decision] = parent
    if args.prev:
        # A flag that does nothing must not be accepted in silence (L410/L412/L416): the metrics record `prev` whether or
        # not a single head was warm-started, so a "fine-tune" could be a from-scratch model with the parent's name on it.
        print(f"warm start: {len(warm_started)} of {len(pools)} heads from {args.prev}"
              + (f", NOT from the parent: {sorted(warm_skipped)}" if warm_skipped else ""), flush=True)
        if not warm_started:
            raise SystemExit(f"--prev {args.prev} warm-started NOTHING (no matching <type>/model.json, or the candidate "
                             f"shape differs). Training from scratch while the log says --prev is the defect this check "
                             f"removes; fix the path or drop the flag.")

    anchors = {}
    if args.anchor_weight > 0:
        if not args.anchor:
            raise SystemExit("--anchor-weight needs --anchor <bundle>")
        for decision, data in pools.items():
            anchor = Head(obs_size, data["candFeatures"], hidden).to(device)
            if not warm_start(anchor, args.anchor, decision):
                raise SystemExit(f"{decision}: the anchor bundle has no usable head")
            anchor.eval()
            for parameter in anchor.parameters():
                parameter.requires_grad = False
            anchors[decision] = anchor
        where = "all rows" if args.anchor_code < 0 else f"plan code {args.anchor_code} only"
        print(f"  anchor {args.anchor} with weight {args.anchor_weight} on {where}")

    def layout_of(decision):
        """The observation part of the layout: what the model hash identifies (the menu text after '; candidate=' is not)."""
        if manifest is not None:
            return manifest["types"][decision]["layout"]
        files = ares_data.chunk_paths(args.data, decision)
        schema, _ = ares_data.open_memmap(files[0])
        return schema["observationLayout"].split("; candidate=")[0]

    optimizers = {d: torch.optim.Adam(models[d].parameters(), lr=args.lr) for d in models}
    per_type_lr = {}
    for item in (args.lr_per_type or "").split(","):
        if ":" in item:
            t, v = item.split(":", 1)
            per_type_lr[t.strip().upper()] = float(v)
    for d in list(optimizers):
        if d in per_type_lr:
            optimizers[d] = torch.optim.Adam(models[d].parameters(), lr=per_type_lr[d])
            print(f"{d}: lr {per_type_lr[d]} (per type)")
    rng = np.random.default_rng(args.seed)

    advantage = None
    if args.adv_value_model:
        params = load_value_params(args.adv_value_model)
        meta = params.get("meta") or {}
        critic_target = meta.get("target", "margin")
        if critic_target not in ("margin", "outcome"):
            raise SystemExit(f"--adv-value-model target {critic_target!r} is not usable for policy advantages")
        if args.adv_constant < 0 and args.adv_target != critic_target:
            raise SystemExit(f"--adv-target {args.adv_target} needs a {args.adv_target}-trained critic; "
                             f"{args.adv_value_model} is {critic_target}-trained (sigmoid(margin/20) is not a "
                             f"calibrated win probability, audit L903)")
        advantage = {k: torch.as_tensor(v, dtype=torch.float32, device=device)
                     for k, v in params.items() if k in ("mean", "std", "w1", "b1", "w2", "b2", "w3", "b3")}
        advantage["clip"] = float(params["clip"])
        advantage["kind"] = params.get("kind", "value_mlp")
        advantage["meta"] = params.get("meta")
        print(f"advantage weighting: rows weighted by outcome - V(s) of {args.adv_value_model} ({critic_target})")

    def batches(data, indices, batch):
        for start in range(0, len(indices), batch):
            idx = indices[start:start + batch]
            if len(idx) < 2:
                continue
            chosen = torch.from_numpy(data["chosen"][idx]).to(device)
            ids = torch.from_numpy(data["ids"][idx]).to(device)
            yield (torch.from_numpy(data["obs"][idx]).to(device),
                   torch.from_numpy(data["cands"][idx]).to(device),
                   chosen,
                   torch.from_numpy(data["count"][idx]).to(device),
                   torch.from_numpy(data["outcome"][idx]).to(device),
                   torch.from_numpy(data["margin"][idx]).to(device),
                   ids.gather(1, chosen.unsqueeze(1)).squeeze(1),
                   (torch.from_numpy(data["adv"][idx]).to(device) if "adv" in data
                    else torch.zeros(len(idx), device=device)))

    def advantage_of(obs, outcome, margin):
        """A(s,a): how much better this game went than the critic promised.

        `outcome`: win minus P(win) - the classic baseline. `margin`: (final margin/20) minus the critic's raw output,
        which is on the same scale as the margin model's prediction, so the advantage is in POINTS. Points are what the
        printed card values are, and a win/loss baseline cannot see a 3-point card at all (measured: dV 0.008 for three
        points against 0.19 for ten milestone points).
        """
        if args.adv_constant >= 0:
            # A constant baseline is unbiased: it does not move the ranking, it only centres the return. Use it when the
            # learned critic is not calibrated on the current policy's states.
            if args.adv_target == "margin":
                return margin / 20.0 - args.adv_constant
            return outcome - args.adv_constant
        if args.adv_target == "margin":
            return margin / 20.0 - value_of(obs, advantage, raw=True)
        return outcome - value_of(obs, advantage)

    def anchor_term(anchor, model, obs, cands, mask, logits):
        """Distillation to the anchor: -sum_a p_anchor(a|s) log p_model(a|s) on the rows the anchor guards.

        It is a KL up to a constant, and it is the trust region of this loop: the code has to explain a *change* in
        behaviour, and every change it does not explain is paid for here. Without it the shared trunk follows the nudged
        games and the baseline style drifts (measured: 37.8% -> 30.8% against SMART).
        """
        with torch.no_grad():
            anchor_logits = anchor(obs, cands).masked_fill(~mask, -1e9)
            p = torch.softmax(anchor_logits, dim=1)
        guard = torch.ones(obs.shape[0], dtype=torch.bool, device=device)
        if args.anchor_code >= 0:
            bits = torch.clamp((obs[:, -4:] > 0.5).to(torch.int64), 0, 1)
            code = (bits * torch.tensor([1, 2, 4, 8], dtype=torch.int64, device=device)).sum(dim=1)
            guard = code == args.anchor_code
        if not bool(guard.any()):
            return None
        log_p = torch.log_softmax(logits, dim=1)
        return -(p * log_p).sum(dim=1)[guard].mean()

    def loss_of(model, old, obs, cands, chosen, count, outcome, margin, decision, chosen_ids, adv=None):
        logits = model(obs, cands)                                     # [B, K]
        mask = torch.arange(cands.shape[1], device=device)[None, :] < count[:, None]
        logits = logits.masked_fill(~mask, -1e9)
        if args.objective == "ppo":
            # PPO with GAE: the data was generated by the behaviour policy pi_old at temperature T, so b(a|s) is exactly
            # softmax(old_logits / T) at the taken action (no exploration mixture). The ratio pi_new/b is clipped, and the
            # advantage per DECISION comes from ml/gae.py, not from the game outcome.
            if adv is None:
                raise SystemExit("--objective ppo needs --gae (the advantage sidecar from ml/gae.py)")
            if old is None:
                raise SystemExit("--objective ppo needs --prev (the behaviour policy)")
            log_pi = torch.log_softmax(logits, dim=1)
            taken = log_pi.gather(1, chosen.unsqueeze(1)).squeeze(1)
            with torch.no_grad():
                old_logits = old(obs, cands).masked_fill(~mask, -1e9)
                t = max(1e-6, args.behaviour_temperature)
                old_log_pi = torch.log_softmax(old_logits / t, dim=1)
                old_taken = old_log_pi.gather(1, chosen.unsqueeze(1)).squeeze(1)
                behaviour = torch.exp(old_taken).clamp(min=1e-9)
                a = adv
                if args.adv_normalize:
                    a = (a - a.mean()) / (a.std() + 1e-6)
                p_new = torch.softmax(logits, dim=1)
                p_old = torch.softmax(old_logits, dim=1)
                kl = (p_new * (torch.log(p_new + 1e-9) - torch.log(p_old + 1e-9))).sum(dim=1).mean()
                ent = -(p_new * torch.log(p_new + 1e-9)).sum(dim=1).mean()
                ratio_dbg = torch.exp(taken - old_taken)
                drift = ((ratio_dbg < 1 - args.ppo_clip) | (ratio_dbg > 1 + args.ppo_clip)).float().mean()
                PG_PULSE[decision] = {"kl": float(kl), "drift_frac": float(drift),
                                      "adv_mean": float(a.mean()), "adv_std": float(a.std()),
                                      "adv_snr": float(a.mean().abs() / (a.std() + 1e-6)), "entropy": float(ent)}
            ratio = torch.exp(taken) / behaviour
            eps = args.ppo_clip
            surrogate = torch.minimum(ratio * a, torch.clamp(ratio, 1 - eps, 1 + eps) * a)
            if args.entropy > 0:
                p_grad = torch.softmax(logits.masked_fill(~mask, -1e9), dim=1)
                entropy_grad = -(p_grad * log_pi).sum(dim=1).mean()
                return -surrogate.mean() - args.entropy * entropy_grad
            return -surrogate.mean()
        if args.objective in ("pg-uniform", "pg"):
            # The generator drew the taken candidate from b(a|s) = (1-q) * 1[a = argmax pi_prev] + q / K: with probability
            # q it picked uniformly at random (-Dares.agent.explore), otherwise the parent's deterministic choice. Both
            # parts are known, so pi(a|s)/b(a|s) is exact and this is REINFORCE with a baseline, not an approximation:
            #     loss = -E[ (pi/b) * A * log pi ],  A = outcome - V(s)
            if advantage is None and args.adv_constant < 0:
                raise SystemExit("--objective pg needs --adv-value-model (the baseline) or --adv-constant")
            if old is None:
                raise SystemExit("--objective pg needs --prev (the model that generated the data)")
            log_pi = torch.log_softmax(logits, dim=1)
            taken = log_pi.gather(1, chosen.unsqueeze(1)).squeeze(1)
            with torch.no_grad():
                old_logits = old(obs, cands).masked_fill(~mask, -1e9)
                greedy = old_logits.argmax(dim=1)
                q = args.behaviour
                k = count.float()
                behaviour = torch.where(chosen == greedy, (1.0 - q) + q / k, torch.full_like(k, q) / k)
                weight = advantage_of(obs, outcome, margin)
                raw_weight = weight.detach()
                if args.adv_normalize:
                    weight = (weight - weight.mean()) / (weight.std() + 1e-6)
                weight = weight.clamp(low_weight, high_weight)
            ratio = (torch.exp(taken) / behaviour).clamp(max=args.max_ratio)
            # The pulse of the update (owner, 25/11): is the batch sized right? KL(old||new), how many ratios the PPO
            # clip would touch, the advantage signal-to-noise, and the policy's entropy on the legal menu.
            with torch.no_grad():
                p_new = torch.softmax(logits.masked_fill(~mask, -1e9), dim=1)
                p_old = torch.softmax(old_logits, dim=1)
                pulse_kl = (p_new * (torch.log(p_new + 1e-9) - torch.log(p_old + 1e-9))).sum(dim=1).mean()
                pulse_ent = -(p_new * torch.log(p_new + 1e-9)).sum(dim=1).mean()
                pulse_adv_std = raw_weight.std()
                pulse_adv_mean = raw_weight.mean()
                pulse_neg_raw = (raw_weight < 0).float().mean()
                pulse_neg_weight = (weight < 0).float().mean()
                top2 = torch.topk(p_new, k=2, dim=1).values
                pulse_margin = (top2[:, 0] - top2[:, 1]).mean()
                # Drift is measured on pi_new/pi_old, NOT on pi/b: the behaviour ratio carries the 35% uniform
                # exploration offset (a greedy action has b = 0.65 + 0.35/K), so a symmetric +-eps clip on it would flag
                # most rows even when the policy barely moved (measured 25/11: clip_frac 0.66 at KL 0.002).
                old_log_pi = torch.log_softmax(old_logits, dim=1)
                old_taken = old_log_pi.gather(1, chosen.unsqueeze(1)).squeeze(1)
                drift = torch.exp(taken - old_taken)
                pulse_clip_frac = ((drift < 1 - args.ppo_clip) | (drift > 1 + args.ppo_clip)).float().mean()
                PG_PULSE[decision] = {
                    "kl": float(pulse_kl), "drift_frac": float(pulse_clip_frac),
                    "adv_mean": float(pulse_adv_mean), "adv_std": float(pulse_adv_std),
                    "adv_snr": float(pulse_adv_mean.abs() / (pulse_adv_std + 1e-6)),
                    "adv_neg_frac_raw": float(pulse_neg_raw),
                    "adv_neg_frac_weight": float(pulse_neg_weight),
                    "entropy": float(pulse_ent), "margin": float(pulse_margin),
                }
            # The policy-gradient step stays the behaviour-corrected REINFORCE (pi/b), with the KL and the drift fraction
            # printed as the batch-size pulse. A PPO clip is not applied to pi/b - the exploration mixture makes that ratio
            # asymmetric around 1 - it belongs on pi_new/pi_old, which is what the drift column reports.
            loss = pg_uniform_loss(logits, chosen, behaviour, weight, args.max_ratio)
            if args.entropy > 0:
                p_grad = torch.softmax(logits.masked_fill(~mask, -1e9), dim=1)
                entropy_grad = -(p_grad * log_pi).sum(dim=1).mean()
                loss = loss - args.entropy * entropy_grad
            return loss
        ce = nn.functional.cross_entropy(logits, chosen.clamp(max=cands.shape[1] - 1), reduction="none")
        if adv is not None and args.gae_weight > 0:
            # Advantage-weighted distillation: the label stays the SEARCH's choice (competent teacher), the weight says
            # which decisions beat the critic. Positive and clipped, so the loss stays a bounded cross-entropy (the same
            # reason the pg weight is clipped, measured 2026-11-16).
            ce = ce * (1.0 + args.gae_weight * adv).clamp(0.2, 3.0)
        if args.entropy > 0:
            # Entropy of the policy over the legal candidates only (padding is -1e9, so its probability is ~0 and it does not
            # contribute). Maximising it keeps the alternatives alive; the cross-entropy still decides which one is best.
            log_probs = torch.log_softmax(logits, dim=1)
            probabilities = log_probs.exp()
            entropy = -(probabilities * log_probs).sum(dim=1).mean()
            ce = ce - args.entropy * entropy
        if advantage is not None:
            # Policy gradient with the value as the baseline: rows where the game went better than V promised count more,
            # rows that went worse count less. The weight is CLIPPED to stay positive: a signed, unbounded weight makes the
            # objective unbounded below (measured 2026-11-16: PICK_PHASE val loss 860, train loss -20), because driving a
            # taken action's probability to zero lowers the loss without limit.
            weight = advantage_of(obs, outcome, margin)
            if args.adv_normalize:
                weight = (weight - weight.mean()) / (weight.std() + 1e-6)
            weight = weight.clamp(low_weight, high_weight)
            return (ce * weight).mean()
        if card_weights:
            table = torch.tensor([card_weights.get(int(card), 0.0) for card in chosen_ids.tolist()],
                                 dtype=torch.float32, device=device)
            ce = ce * (1.0 + args.card_weight_alpha * table).clamp(0.2, 3.0)
        if args.outcome_weight > 0:
            weight = 1.0 + args.outcome_weight * (2.0 * outcome - 1.0)   # win 1+w, loss 1-w
            ce = ce * weight
        return ce.mean()

    history = []
    for epoch in range(1, args.epochs + 1):
        for decision, model in models.items():
            model.train()
            data = pools[decision]
            order = rng.permutation(len(data["obs"]))
            running, seen = 0.0, 0
            for obs, cands, chosen, count, outcome, margin, chosen_ids, adv in batches(data, order, args.batch):
                loss = loss_of(model, parents.get(decision), obs, cands, chosen, count, outcome, margin, decision,
                               chosen_ids, adv)
                anchor = anchors.get(decision)
                if anchor is not None:
                    with torch.no_grad():
                        pass
                    mask = torch.arange(cands.shape[1], device=device)[None, :] < count[:, None]
                    logits = model(obs, cands).masked_fill(~mask, -1e9)
                    term = anchor_term(anchor, model, obs, cands, mask, logits)
                    if term is not None:
                        loss = loss + args.anchor_weight * term
                if not torch.isfinite(loss):
                    raise SystemExit(f"{decision}: the loss is {float(loss)} in epoch {epoch}")
                optimizers[decision].zero_grad()
                loss.backward()
                nn.utils.clip_grad_norm_(model.parameters(), 5.0)
                optimizers[decision].step()
                running += float(loss) * len(obs)
                seen += len(obs)
            model.eval()
            with torch.no_grad():
                correct, total, val_loss, top3 = 0, 0, 0.0, 0
                val = val_pools[decision]
                for obs, cands, chosen, count, outcome, margin, _, _ in batches(val, np.arange(len(val["obs"])), 1024):
                    logits = model(obs, cands)
                    mask = torch.arange(cands.shape[1], device=device)[None, :] < count[:, None]
                    logits = logits.masked_fill(~mask, -1e9)
                    val_loss += float(nn.functional.cross_entropy(logits, chosen.clamp(max=cands.shape[1] - 1))) * len(obs)
                    ranked = torch.topk(logits, k=min(3, logits.shape[1]), dim=1).indices
                    correct += int((ranked[:, 0] == chosen).sum())
                    top3 += int((ranked == chosen.unsqueeze(1)).any(dim=1).sum())
                    total += len(obs)
            history.append({"epoch": epoch, "type": decision, "train_loss": running / max(seen, 1),
                            "val_loss": val_loss / max(total, 1), "top1": correct / max(total, 1),
                            "top3": top3 / max(total, 1), "pulse": PG_PULSE.get(decision)})
            print(json.dumps({k: (round(v, 4) if isinstance(v, float) else v) for k, v in history[-1].items()}),
                  flush=True)

    # export: one bundle, a folder per decision type (plus the parent's untouched types)
    os.makedirs(args.out, exist_ok=True)
    if args.prev:
        import shutil
        for name in sorted(os.listdir(args.prev)):
            source = os.path.join(args.prev, name)
            if os.path.isdir(source) and name not in models:
                target = os.path.join(args.out, name)
                if not os.path.exists(target):
                    shutil.copytree(source, target)
            elif name in ("DONE", "MODEL_INFO.json"):
                shutil.copy2(source, os.path.join(args.out, name))
    for decision, model in models.items():
        state = model.state_dict()
        params = {"mean": state["mean"].cpu().numpy(), "std": state["std"].cpu().numpy(),
                  "w_obs": state["obs_layer.weight"].cpu().numpy(), "b_obs": state["obs_layer.bias"].cpu().numpy(),
                  "w_cand": state["cand_layer.weight"].cpu().numpy(),
                  "w_mid": state["mid.weight"].cpu().numpy(), "b_mid": state["mid.bias"].cpu().numpy(),
                  "w_out": state["out.weight"].cpu().numpy().reshape(-1), "b_out": state["out.bias"].cpu().numpy()}
        data = pools[decision]
        with torch.no_grad():
            val = val_pools[decision]
            sample = np.arange(min(8, len(val["obs"])))
            logits = model(torch.from_numpy(val["obs"][sample]).to(device),
                           torch.from_numpy(val["cands"][sample]).to(device)).cpu().numpy()
        reference = {"inputs": val["obs"][sample].tolist(), "candidates": val["cands"][sample].tolist(),
                     "logits": logits.tolist()}
        export_from_arrays(os.path.join(args.out, decision), data["schemaHash"], obs_size, data["candFeatures"],
                           hidden, CLIP, params, reference, decision_type=decision,
                           model_hash_value=model_hash(decision, obs_size, data["candFeatures"],
                                                       layout_of(decision)))
    metrics = {"data": args.packed or args.data, "prev": args.prev, "types": list(models), "epochs": args.epochs,
               "rows_per_game": args.rows_per_game, "max_chunks_per_type": args.max_chunks_per_type,
               "outcome_weight": args.outcome_weight, "history": history,
               "adv_value_model": args.adv_value_model,
               "seconds": round(time.time() - started, 1)}
    json.dump(metrics, open(os.path.join(args.out, "ce_metrics.json"), "w", encoding="utf-8"), indent=1)
    # The nightly pipeline accepts a model folder only when the trainer says it is complete.
    with open(os.path.join(args.out, "DONE"), "w", encoding="utf-8") as f:
        f.write(json.dumps({"time": time.strftime("%Y-%m-%dT%H:%M:%S"), "trainer": "train_policy_ce"}))
    json.dump({"trainer": "train_policy_ce", "target": "candidate cross-entropy", "outcome_weight": args.outcome_weight,
               "epochs": args.epochs, "rows_per_game": args.rows_per_game, "data": args.packed or args.data, "prev": args.prev},
              open(os.path.join(args.out, "MODEL_INFO.json"), "w", encoding="utf-8"), indent=1)
    print(json.dumps({k: v for k, v in metrics.items() if k != "history"}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())



