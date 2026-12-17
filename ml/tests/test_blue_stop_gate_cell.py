"""Round 31 blue_stop_gate_cell tests.

Writes only under C:/ares/tmp/coplan31/tests/blue_stop_gate_cell and cleans up.
Never writes frozen bundles or coplan21-30.
"""
import json
import os
import shutil
import sys
import unittest
from types import SimpleNamespace
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import blue_stop_gate_cell as mod  # noqa: E402

BASE = "C:/ares/tmp/coplan31/tests/blue_stop_gate_cell"


def fake_snapshot():
    flags = {
        "ares.agent.search": "oneply", "ares.agent.search.symmetric": "true",
        "ares.agent.search.pairs": "true", "ares.agent.search.phasePlayout": "true",
        "ares.agent.search.playout": "MULLIGAN", "ares.agent.search.junkGate": "MULLIGAN",
        "ares.agent.search.junkMargin": "117", "ares.agent.search.determinize": "true",
        "ares.agent.search.determinizeSamples": "1",
        "ares.agent.search.types": "BUILD_CARD,DRAFT_CARDS,PICK_PHASE,STANDARD_ACTION,PERFORM_BLUE_ACTION,"
                                   "DISCARD_CARDS,SELL_CARDS,SELL_CARDS_LAST_ROUND,BUILD_PAYMENT,"
                                   "PICK_CORPORATION,BLUE_INPUT,BUILD_INPUT,MULLIGAN",
        "ares.obs.layout": "2026-12a", "ares.agent.sell": "false",
        "ares.agent.models": mod.ZERO_WORLD_MODELS + "/policy",
        "ares.agent.valueModel": mod.ZERO_WORLD_MODELS + "/value_1,"
                                 + mod.ZERO_WORLD_MODELS + "/value_2,"
                                 + mod.ZERO_WORLD_MODELS + "/value_3",
        "ares.agent.valueModel.phase": mod.ZERO_WORLD_MODELS + "/phase",
        "ares.agent.valueModel.mulligan": mod.ZERO_WORLD_MODELS + "/mulligan",
    }
    treat_models = mod.ZERO_WORLD_TREAT_MODELS
    models = {
        "zero_world": {"policy": mod.ZERO_WORLD_MODELS + "/policy",
                       "value": mod.ZERO_WORLD_MODELS + "/value_1,"
                                + mod.ZERO_WORLD_MODELS + "/value_2,"
                                + mod.ZERO_WORLD_MODELS + "/value_3"},
        "zero_world_treat": {"policy": treat_models + "/policy",
                             "value": treat_models + "/value_1,"
                                      + treat_models + "/value_2,"
                                      + treat_models + "/value_3"},
    }
    return {
        "bundles": {
            "zero_world": {"tree_sha256": "a" * 64, "flags_sha256": "b" * 64},
            "zero_world_treat": {"tree_sha256": "c" * 64, "flags_sha256": "d" * 64},
        },
        "hidden_critics": {
            "phase": {"path": "C:/ares/runs/zero_world/phase", "sha256": "e" * 64},
            "mulligan": {"path": "C:/ares/runs/zero_cycle1/mulligan_nomask", "sha256": "f" * 64},
        },
        "models": models,
        "flags": flags,
        "zero_root": mod.ZERO_WORLD,
        "treat_root": mod.ZERO_WORLD_TREAT,
    }


def write_prevalence_output(cmd, flag_true):
    out = cmd[cmd.index("--out") + 1]
    flags = {}
    for token in cmd:
        if token.startswith("-D"):
            key, value = token[2:].split("=", 1)
            if key in mod.EXPECTED_FLAG_KEYS:
                flags[key] = value
    configs = dict(flags)
    configs["ares.haltOnOutOfMemory"] = "true"
    if flag_true:
        configs[mod.FLAG] = "true"
    counters = {
        "countGe2Menus": 100, "countGe2StopPresentMenus": 100,
        "policyStopGe2Menus": 0,
        "deployedStopGe2Menus": 7 if flag_true else 0,
        "malformedStopMenus": 0, "policyArgmaxMismatch": 0,
        "invalidChoiceErrors": 0, "missingAfterChoiceErrors": 0,
        "parentStopArgmaxGe2Menus": 0,
    }
    doc = {
        "type": "bluestopprevalence", "schema": "bluestopprevalence_v1",
        "games": 20, "seed": 49348, "threads": 4,
        "counters": counters,
        "byType": {"PERFORM_BLUE_ACTION": dict(counters)},
    }
    with open(out, "w", encoding="utf-8") as handle:
        json.dump(doc, handle)
    lines = ["[CONFIG] %s=%s" % (k, configs[k]) for k in sorted(configs)]
    lines += [
        "[CONFIG] args=--mode bluestopprevalence --out x --games 20 --threads 4 --seed 49348",
        "[SEARCH] one-ply on [STANDARD_ACTION, PERFORM_BLUE_ACTION]",
        "[BLUE-STOP-PREVALENCE] mode=bluestopprevalence games=20 seed=49348 menus=200 countGe2Menus=100",
    ]
    return SimpleNamespace(returncode=0, stdout="\n".join(lines) + "\n")


def fake_java_runner(cmd, **kwargs):
    flag_true = ("-D" + mod.FLAG + "=true") in cmd
    return write_prevalence_output(cmd, flag_true)


def write_cell_direction(out, a, b, snapshot, seed, games, a_score, ci_low, ci_high):
    direction = "forward" if (a == "zero_world_treat" and b == "zero_world") else "reverse"
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "design.json"), "w", encoding="utf-8") as handle:
        json.dump(mod.DESIGN, handle)
    with open(os.path.join(out, "design-%s-vs-%s.json" % (a, b)), "w", encoding="utf-8") as handle:
        json.dump(mod.DESIGN, handle)
    lineup = mod._expected_cell_lineup(snapshot)[direction]
    members = {
        a: dict(lineup[a]),
        b: dict(lineup[b]),
        "seed": seed,
        "properties": [
            "-D" + mod.FLAG + "=true",
            "-Dares.agent.search.treatPolicy=" + mod.TREAT_POLICY,
            "-Dares.agent.models=" + lineup[a]["models"],
            "-Dares.agent.models2=" + lineup[b]["models"],
        ],
    }
    with open(os.path.join(out, "members-%s-vs-%s.json" % (a, b)), "w", encoding="utf-8") as handle:
        json.dump(members, handle)
    # integer counts consistent with a_score and games
    total_units = int(round(a_score * games))
    if abs(total_units - a_score * games) > 1e-9:
        raise AssertionError("test score must be integral in half games")
    draws = 0
    if total_units % 1 == 0:
        # score = (aWins + 0.5*draws)/games; choose draws parity
        a_wins = total_units
        b_wins = games - total_units
    cell = {
        "games": games, "failedGames": 0, "aWins": a_wins, "bWins": b_wins, "draws": draws,
        "aScore": a_score, "aScoreCi95Low": ci_low, "aScoreCi95High": ci_high,
    }
    path = os.path.join(out, "%s-vs-%s.json" % (a, b))
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(cell, handle)
    configs = dict(snapshot["flags"])
    configs.update({
        "ares.agent.models": lineup[a]["models"],
        "ares.agent.models2": lineup[b]["models"],
        "ares.agent.valueModel": lineup[a]["value"],
        "ares.agent.valueModel2": lineup[b]["value"],
        "ares.agent.valueModel.phase": lineup[a]["phase"],
        "ares.agent.valueModel.phase2": lineup[b]["phase"],
        "ares.agent.valueModel.mulligan": lineup[a]["mulligan"],
        "ares.agent.valueModel.mulligan2": lineup[b]["mulligan"],
        "ares.compare.seed": str(seed),
        "ares.haltOnOutOfMemory": "true",
        mod.FLAG: "true",
        "ares.agent.search.treatPolicy": mod.TREAT_POLICY,
    })
    lines = ["[CONFIG] %s=%s" % (k, configs[k]) for k in sorted(configs)]
    lines += [
        "[CONFIG] args=--mode compare --a AGENT --b AGENT_V2",
        "[SEARCH] one-ply on [STANDARD_ACTION, PERFORM_BLUE_ACTION]",
        "[BLUE-STOP-GATE] onMenus=12 onStops=4 offMenus=19 offWouldStops=5",
    ]
    with open(path + ".log", "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")


def make_fake_cell_runner(snapshot, forward_score=0.5, reverse_score=0.5, games=20, calls=None):
    def runner(**kwargs):
        out = kwargs["out"]
        a, b = kwargs["a"], kwargs["b"]
        seed = kwargs["seed"]
        if kwargs.get("swap"):
            write_cell_direction(out, a, b, snapshot, seed, games, forward_score,
                                 forward_score - 0.1, forward_score + 0.1)
            write_cell_direction(out, b, a, snapshot, seed, games, reverse_score,
                                 reverse_score - 0.1, reverse_score + 0.1)
        else:
            score = forward_score if a == "zero_world_treat" else reverse_score
            write_cell_direction(out, a, b, snapshot, seed, games, score, score - 0.1, score + 0.1)
        if calls is not None:
            calls.append(dict(kwargs))
        return None
    return runner


class GateCellTest(unittest.TestCase):
    def setUp(self):
        if os.path.exists(BASE):
            shutil.rmtree(BASE)
        os.makedirs(BASE, exist_ok=True)

    def tearDown(self):
        shutil.rmtree(BASE, ignore_errors=True)
        parent = os.path.dirname(BASE)
        try:
            if os.path.isdir(parent) and not os.listdir(parent):
                os.rmdir(parent)
        except OSError:
            pass

    def out_path(self, name, basename):
        return BASE + "/" + name + "/" + basename

    # ---- path guards -------------------------------------------------------------------------------------------

    def test_path_validation_accepts_nested_tests_and_refuses_bad_prefixes(self):
        good = BASE + "/p1/cell_preflight"
        self.assertEqual(mod._norm(good), mod.validate_out_path(good, "preflight"))
        good2 = BASE + "/p2/cell_vstop_ablation"
        self.assertEqual(mod._norm(good2), mod.validate_out_path(good2, "full"))
        bads = [
            ("D:/ares/tmp/coplan31/cell_preflight", "preflight"),
            ("C:/ares/tmp/coplan30/cell_preflight", "preflight"),
            ("C:/ares/tmp/coplan21/cell_preflight", "preflight"),
            ("C:/ares/tmp/coplan31/../coplan31/cell_preflight", "preflight"),
            ("C:/ares/tmp/coplan31/other", "preflight"),
            ("C:/ares/tmp/coplan31/" + "cell_vstop_ablation", "preflight"),
            ("C:/ares/tmp/coplan31/" + "cell_preflight", "full"),
            ("relative/cell_preflight", "preflight"),
            ("", "preflight"),
            ("C:/ares/bundles/zero_world/cell_preflight", "preflight"),
        ]
        for path, mode in bads:
            with self.assertRaises(mod.RunnerError, msg=path):
                mod.validate_out_path(path, mode)

    def test_existing_out_or_tmp_is_refused(self):
        out = self.out_path("exists", "cell_preflight")
        os.makedirs(out)
        with self.assertRaises(mod.RunnerError):
            mod.check_out_absent(out, "preflight")
        out2 = self.out_path("tmp", "cell_preflight")
        os.makedirs(os.path.dirname(out2), exist_ok=True)
        with open(out2 + ".tmp", "w", encoding="utf-8") as handle:
            handle.write("stale")
        with self.assertRaises(mod.RunnerError):
            mod.check_out_absent(out2, "preflight")
        # explicit own file path also refuses
        out3 = self.out_path("file", "cell_vstop_ablation")
        os.makedirs(out3)
        with open(out3 + "/verdict.json.tmp", "w", encoding="utf-8") as handle:
            handle.write("stale")
        with self.assertRaises(mod.RunnerError):
            mod.check_out_absent(out3, "full")

    # ---- read-only bundle verification -------------------------------------------------------------------------

    def test_real_bundles_verified_read_only(self):
        before_trees = {
            p: mod.tree_sha256(p)
            for p in (mod.ZERO_WORLD, mod.ZERO_WORLD_TREAT,
                      "C:/ares/tmp/coplan21", "C:/ares/tmp/coplan29", "C:/ares/tmp/coplan30")
        }
        snap = mod.verify_bundles()
        self.assertEqual("1e200c569c54cc2ea03c7551a4fb16a3febf49cefaf93c56d3ad199cd7a3b6d2",
                         snap["bundles"]["zero_world"]["tree_sha256"])
        self.assertEqual("0da6e3ad0ec128791aeeb9111571ab511e231a042671f96b51c939ad2b429c75",
                         snap["bundles"]["zero_world"]["flags_sha256"])
        self.assertEqual(snap["bundles"]["zero_world"]["flags_sha256"],
                         snap["bundles"]["zero_world_treat"]["flags_sha256"])
        self.assertNotEqual(snap["bundles"]["zero_world"]["tree_sha256"],
                            snap["bundles"]["zero_world_treat"]["tree_sha256"])
        self.assertTrue(snap["models"]["zero_world_treat"]["policy"].replace("\\", "/")
                        .startswith(mod.ZERO_WORLD_TREAT_MODELS))
        self.assertIn("zero_world_treat/models/value_1",
                      snap["models"]["zero_world_treat"]["value"].replace("\\", "/"))
        self.assertEqual("C:/ares/runs/zero_world/phase", snap["hidden_critics"]["phase"]["path"])
        self.assertEqual("C:/ares/runs/zero_cycle1/mulligan_nomask", snap["hidden_critics"]["mulligan"]["path"])
        after_trees = {p: mod.tree_sha256(p) for p in before_trees}
        self.assertEqual(before_trees, after_trees, "verification must not modify bundles or frozen trees")

    def _make_fake_bundle_pair(self):
        zero = BASE + "/fake_zero"
        treat = BASE + "/fake_zero_treat"
        os.makedirs(zero)
        flags = {
            "ares.agent.search": "oneply", "ares.agent.search.symmetric": "true",
            "ares.agent.search.pairs": "true", "ares.agent.search.phasePlayout": "true",
            "ares.agent.search.playout": "MULLIGAN", "ares.agent.search.junkGate": "MULLIGAN",
            "ares.agent.search.junkMargin": "117", "ares.agent.search.determinize": "true",
            "ares.agent.search.determinizeSamples": "1",
            "ares.agent.search.types": "BUILD_CARD,PERFORM_BLUE_ACTION",
            "ares.obs.layout": "2026-12a", "ares.agent.sell": "false",
            "ares.agent.models": zero + "/models/policy",
            "ares.agent.valueModel": zero + "/models/value_1," + zero + "/models/value_2," + zero + "/models/value_3",
            "ares.agent.valueModel.phase": zero + "/models/phase",
            "ares.agent.valueModel.mulligan": zero + "/models/mulligan",
        }
        run = {"flags": flags, "built_from": {"phase": zero + "/models/phase",
                                              "mulligan": zero + "/models/mulligan"}}
        os.makedirs(zero + "/models/policy", exist_ok=True)
        for i in range(70):
            self._write(zero + "/models/policy/f%02d.txt" % i, "card-%02d" % i)
        self._write(zero + "/models/phase/model.json", "phase")
        self._write(zero + "/models/phase/weights.bin", "phase-w")
        self._write(zero + "/models/mulligan/model.json", "mull")
        self._write(zero + "/models/mulligan/weights.bin", "mull-w")
        self._write(zero + "/models/value_1/model.json", "v1")
        for v in ("value_1", "value_2", "value_3"):
            os.makedirs(zero + "/models/" + v, exist_ok=True)
        self._write(zero + "/RUN.json", json.dumps(run))
        shutil.copytree(zero, treat)
        self._write(treat + "/models/RUN.json", json.dumps(run))
        self._write(treat + "/NOTES.md", "copy")
        return zero, treat

    @staticmethod
    def _write(path, text):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)

    def test_fake_bundle_pair_byte_identity_rejects_differences_and_extras(self):
        zero, treat = self._make_fake_bundle_pair()
        snap = mod.verify_bundle_pair(zero, treat)
        self.assertIn("zero_world", snap["bundles"])
        # differing shared file
        self._write(treat + "/models/policy/f00.txt", "changed")
        with self.assertRaises(mod.RunnerError):
            mod.verify_bundle_pair(zero, treat)
        self._write(treat + "/models/policy/f00.txt", "card-00")
        # unknown extra file
        self._write(treat + "/models/extra.txt", "extra")
        with self.assertRaises(mod.RunnerError):
            mod.verify_bundle_pair(zero, treat)
        os.remove(treat + "/models/extra.txt")
        # hidden critic differs
        self._write(treat + "/models/phase/weights.bin", "other")
        with self.assertRaises(mod.RunnerError):
            mod.verify_bundle_pair(zero, treat)
        self._write(treat + "/models/phase/weights.bin", "phase-w")
        # flags differ
        with open(treat + "/RUN.json", encoding="utf-8") as handle:
            data = json.load(handle)
        data["flags"]["ares.agent.search.junkMargin"] = "50"
        self._write(treat + "/RUN.json", json.dumps(data))
        with self.assertRaises(mod.RunnerError):
            mod.verify_bundle_pair(zero, treat)

    # ---- validators --------------------------------------------------------------------------------------------

    def test_cell_log_validator_pins_config_gate_line_and_rejects_missing_pieces(self):
        snapshot = fake_snapshot()
        out = BASE + "/validate"
        os.makedirs(out)
        write_cell_direction(out, "zero_world_treat", "zero_world", snapshot, 49349, 20, 0.5, 0.4, 0.6)
        log_path = out + "/zero_world_treat-vs-zero_world.json.log"
        with open(log_path, encoding="utf-8") as handle:
            text = handle.read()
        counters = mod.validate_cell_log(text, snapshot, 49349, "forward")
        self.assertEqual({"onMenus": 12, "onStops": 4, "offMenus": 19, "offWouldStops": 5}, counters)
        # missing gate line
        bad = "\n".join(line for line in text.splitlines() if not line.startswith("[BLUE-STOP-GATE]"))
        with self.assertRaises(mod.RunnerError):
            mod.validate_cell_log(bad, snapshot, 49349, "forward")
        # missing onStops/offMenus (zeros/renamed)
        for replacement in ("onMenus=12 onStops=0 offMenus=19 offWouldStops=5",
                            "onMenus=12 onStops=4 offWouldStops=5",
                            "onMenus=12 onStops=4 offMenus=0 offWouldStops=5"):
            bad = "\n".join("[BLUE-STOP-GATE] " + replacement if line.startswith("[BLUE-STOP-GATE]") else line
                            for line in text.splitlines())
            with self.assertRaises(mod.RunnerError, msg=replacement):
                mod.validate_cell_log(bad, snapshot, 49349, "forward")
        # missing config line
        bad = "\n".join(line for line in text.splitlines()
                        if not line.startswith("[CONFIG] ares.agent.search="))
        with self.assertRaises(mod.RunnerError):
            mod.validate_cell_log(bad, snapshot, 49349, "forward")
        # unexpected config key / rank=false
        bad = text + "[CONFIG] ares.agent.search.rank=false\n"
        with self.assertRaises(mod.RunnerError):
            mod.validate_cell_log(bad, snapshot, 49349, "forward")
        # failedGames / games mismatch / count sum mismatch
        path = out + "/zero_world_treat-vs-zero_world.json"
        cell = json.load(open(path, encoding="utf-8"))
        cell["failedGames"] = 1
        json.dump(cell, open(path, "w", encoding="utf-8"))
        with self.assertRaises(mod.RunnerError):
            mod.validate_cell_result(path, 20)

    def test_verdict_branch_boundaries_and_composition(self):
        self.assertEqual("HARM_CONFIRMED", mod.verdict_branch(0.49, 0.30, 0.499999))
        self.assertEqual("INCONCLUSIVE", mod.verdict_branch(0.49, 0.30, 0.50))
        self.assertEqual("INCONCLUSIVE", mod.verdict_branch(0.50, 0.40, 0.60))
        self.assertEqual("OPPOSITE_SIGNAL", mod.verdict_branch(0.51, 0.500001, 0.70))
        self.assertEqual("INCONCLUSIVE", mod.verdict_branch(0.51, 0.50, 0.70))
        self.assertEqual("INCONCLUSIVE", mod.verdict_branch(0.50, 0.4, 0.6))

    # ---- preflight and full flow with mocked runners -----------------------------------------------------------

    def test_preflight_pass_ticks_all_liveness_checks_and_writes_verdict(self):
        snapshot = fake_snapshot()
        out = self.out_path("preflight_pass", "cell_preflight")
        calls = []
        with mock.patch.object(mod, "verify_bundles", return_value=snapshot):
            code, doc = mod.run_preflight(
                out, java_runner=fake_java_runner,
                cell_runner=make_fake_cell_runner(snapshot, calls=calls))
        self.assertEqual(0, code)
        self.assertEqual("PREFLIGHT_PASS", doc["verdict"])
        self.assertEqual(set(mod.TOP_KEYS), set(doc.keys()))
        self.assertEqual(set(mod.PREFLIGHT_PREFLIGHT_KEYS), set(doc["preflight"].keys()))
        self.assertEqual(False, doc["config"]["swap"])
        self.assertEqual(2, len(calls))
        self.assertEqual(["zero_world_treat", "zero_world"], [c["a"] for c in calls])
        self.assertEqual(["zero_world", "zero_world_treat"], [c["b"] for c in calls])
        for call in calls:
            self.assertFalse(call["swap"])
            self.assertEqual(20, call["games"])
            self.assertEqual(4, call["concurrency"])
            self.assertEqual(49349, call["seed"])
            self.assertEqual(list(mod.EXTRA), call["extra"])
            self.assertEqual(dict(mod.DESIGN), call["design"])
        pre = doc["preflight"]
        self.assertEqual(100, pre["rollback_default_false"]["counters"]["countGe2Menus"])
        self.assertEqual(0, pre["rollback_default_false"]["counters"]["deployedStopGe2Menus"])
        self.assertEqual(7, pre["flag_true_global"]["counters"]["deployedStopGe2Menus"])
        self.assertEqual(pre["timing"]["per_game_seconds"] * 4000,
                         pre["timing"]["projected_full_seconds"])
        self.assertTrue(os.path.exists(out + "/verdict.json"))
        self.assertFalse(os.path.exists(out + "/verdict.json.tmp"))
        saved = json.load(open(out + "/verdict.json", encoding="utf-8"))
        self.assertEqual(doc, saved)
        self.assertEqual({"forward": {"onMenus": 12, "onStops": 4, "offMenus": 19, "offWouldStops": 5},
                          "reverse": {"onMenus": 12, "onStops": 4, "offMenus": 19, "offWouldStops": 5}},
                         doc["cell"]["gate_counters"])
        # second run at same out refuses
        with mock.patch.object(mod, "verify_bundles", return_value=snapshot):
            with self.assertRaises(mod.RunnerError):
                mod.run_preflight(out, java_runner=fake_java_runner,
                                  cell_runner=make_fake_cell_runner(snapshot))

    def test_preflight_void_writes_void_verdict_and_no_cell_run(self):
        snapshot = fake_snapshot()
        out = self.out_path("preflight_void", "cell_preflight")

        def bad_java(cmd, **kwargs):
            doc_runner = fake_java_runner(cmd, **kwargs)
            out_json = cmd[cmd.index("--out") + 1]
            doc = json.load(open(out_json, encoding="utf-8"))
            if "-D" + mod.FLAG + "=true" not in cmd:
                doc["counters"]["malformedStopMenus"] = 1
                json.dump(doc, open(out_json, "w", encoding="utf-8"))
            return doc_runner

        calls = []
        with mock.patch.object(mod, "verify_bundles", return_value=snapshot):
            code, doc = mod.run_preflight(
                out, java_runner=bad_java,
                cell_runner=make_fake_cell_runner(snapshot, calls=calls))
        self.assertEqual(2, code)
        self.assertEqual("VOID_PREFLIGHT_FAIL", doc["verdict"])
        self.assertEqual(0, len(calls))
        self.assertTrue(os.path.exists(out + "/verdict.json"))
        saved = json.load(open(out + "/verdict.json", encoding="utf-8"))
        self.assertEqual("VOID_PREFLIGHT_FAIL", saved["verdict"])
        self.assertEqual(set(mod.TOP_KEYS), set(saved.keys()))

    def test_preflight_rejects_direction_gate_counter_zero_via_validator(self):
        snapshot = fake_snapshot()
        out = self.out_path("preflight_cellbad", "cell_preflight")

        def bad_cell(**kwargs):
            fake = make_fake_cell_runner(snapshot)
            fake(**kwargs)
            path = kwargs["out"] + "/%s-vs-%s.json.log" % (kwargs["a"], kwargs["b"])
            text = open(path, encoding="utf-8").read().replace(
                "[BLUE-STOP-GATE] onMenus=12 onStops=4 offMenus=19 offWouldStops=5",
                "[BLUE-STOP-GATE] onMenus=12 onStops=0 offMenus=19 offWouldStops=5")
            open(path, "w", encoding="utf-8").write(text)

        with mock.patch.object(mod, "verify_bundles", return_value=snapshot):
            code, doc = mod.run_preflight(out, java_runner=fake_java_runner, cell_runner=bad_cell)
        self.assertEqual(2, code)
        self.assertEqual("VOID_PREFLIGHT_FAIL", doc["verdict"])

    def test_full_flow_verdict_branches_and_cell_args(self):
        snapshot = fake_snapshot()
        pre_out = self.out_path("full_base/preflight", "cell_preflight")
        with mock.patch.object(mod, "verify_bundles", return_value=snapshot):
            code, pre_doc = mod.run_preflight(
                pre_out, java_runner=fake_java_runner,
                cell_runner=make_fake_cell_runner(snapshot))
        self.assertEqual(0, code)
        pre_path = pre_out + "/verdict.json"
        pre_sha = mod.file_sha256(pre_path)

        for forward, reverse, verdict in (
                (0.40, 0.60, "HARM_CONFIRMED"),   # as_a .40, as_b .40 -> score .40, CI high < .5, gap 0
                (0.52, 0.48, "INCONCLUSIVE"),      # score .52, CI includes .5
                (0.60, 0.40, "OPPOSITE_SIGNAL")):  # as_a .60, as_b .60 -> score .60, CI low > .5, gap 0
            out = self.out_path("full_%s" % verdict, "cell_vstop_ablation")
            calls = []
            runner = make_fake_cell_runner(snapshot, forward_score=forward, reverse_score=reverse,
                                           games=2000, calls=calls)
            with mock.patch.object(mod, "verify_bundles", return_value=snapshot):
                code, doc = mod.run_full(out, cell_runner=runner, preflight_path=pre_path)
            self.assertEqual(0, code, verdict)
            self.assertEqual(verdict, doc["verdict"])
            self.assertEqual(1, len(calls))
            call = calls[0]
            self.assertEqual(dict(axis="bundle", a="zero_world_treat", b="zero_world",
                                  out=out, games=2000, concurrency=14, swap=True, force=False,
                                  extra=list(mod.EXTRA), design=dict(mod.DESIGN), seed=49350), call)
            self.assertEqual(set(mod.TOP_KEYS), set(doc.keys()))
            self.assertEqual(set(mod.FULL_PREFLIGHT_KEYS), set(doc["preflight"].keys()))
            self.assertEqual(pre_sha, doc["preflight"]["verdict_sha256"])
            self.assertEqual(4000, doc["cell"]["pooled_games"])
            self.assertEqual(True, doc["config"]["swap"])
            self.assertTrue(os.path.exists(out + "/verdict.json"))
            self.assertFalse(os.path.exists(out + "/verdict.json.tmp"))

    def test_full_void_no_verdict_on_gap_exception_or_bundle_change(self):
        snapshot = fake_snapshot()
        pre_out = self.out_path("void_base/preflight", "cell_preflight")
        with mock.patch.object(mod, "verify_bundles", return_value=snapshot):
            code, _ = mod.run_preflight(
                pre_out, java_runner=fake_java_runner,
                cell_runner=make_fake_cell_runner(snapshot))
        self.assertEqual(0, code)
        pre_path = pre_out + "/verdict.json"

        # direction gap > 5 points -> run_full returns VOID, no verdict
        out = self.out_path("full_gap", "cell_vstop_ablation")
        runner = make_fake_cell_runner(snapshot, forward_score=0.60, reverse_score=0.30, games=2000)
        with mock.patch.object(mod, "verify_bundles", return_value=snapshot):
            code, doc = mod.run_full(out, cell_runner=runner, preflight_path=pre_path)
        self.assertEqual(2, code)
        self.assertIsNone(doc)
        self.assertFalse(os.path.exists(out + "/verdict.json"))

        # run_cell SystemExit maps to VOID exit2 no verdict
        out2 = self.out_path("full_exc", "cell_vstop_ablation")

        def boom(**kwargs):
            os.makedirs(kwargs["out"], exist_ok=True)
            open(kwargs["out"] + "/partial.log", "w", encoding="utf-8").write("partial")
            raise SystemExit("swap guard fired")

        with mock.patch.object(mod, "verify_bundles", return_value=snapshot):
            code, doc = mod.run_full(out2, cell_runner=boom, preflight_path=pre_path)
        self.assertEqual(2, code)
        self.assertIsNone(doc)
        self.assertFalse(os.path.exists(out2 + "/verdict.json"))
        self.assertTrue(os.path.exists(out2 + "/partial.log"))

        # bundle snapshot changes during full cell -> VOID no verdict
        out3 = self.out_path("full_change", "cell_vstop_ablation")
        state = {"n": 0}
        changed = fake_snapshot()
        changed["bundles"]["zero_world"]["tree_sha256"] = "x" * 64

        def verify_then_change():
            state["n"] += 1
            return snapshot if state["n"] == 1 else changed

        with mock.patch.object(mod, "verify_bundles", side_effect=verify_then_change):
            code, doc = mod.run_full(
                out3, cell_runner=make_fake_cell_runner(snapshot, games=2000),
                preflight_path=pre_path)
        self.assertEqual(2, code)
        self.assertIsNone(doc)
        self.assertFalse(os.path.exists(out3 + "/verdict.json"))

    def test_full_requires_existing_pass_preflight_bundle_match(self):
        snapshot = fake_snapshot()
        out = self.out_path("full_no_pre", "cell_vstop_ablation")
        with self.assertRaises(mod.RunnerError):
            mod.run_full(out, preflight_path=BASE + "/missing/verdict.json")
        self.assertFalse(os.path.exists(out))
        pre_out = self.out_path("full_mismatch/preflight", "cell_preflight")
        with mock.patch.object(mod, "verify_bundles", return_value=snapshot):
            code, _ = mod.run_preflight(
                pre_out, java_runner=fake_java_runner,
                cell_runner=make_fake_cell_runner(snapshot))
        self.assertEqual(0, code)
        changed = fake_snapshot()
        changed["bundles"]["zero_world"]["flags_sha256"] = "z" * 64
        with mock.patch.object(mod, "verify_bundles", return_value=changed):
            with self.assertRaises(mod.RunnerError):
                mod.run_full(out, preflight_path=pre_out + "/verdict.json")
        self.assertFalse(os.path.exists(out))

    def test_atomic_verdict_no_replace_and_tmp_cleanup(self):
        out = BASE + "/atomic"
        os.makedirs(out)
        doc = {"ok": 1}
        final = out + "/verdict.json"
        mod.write_verdict_atomic(out, doc)
        self.assertEqual(doc, json.load(open(final, encoding="utf-8")))
        self.assertFalse(os.path.exists(final + ".tmp"))
        with self.assertRaises(mod.RunnerError):
            mod.write_verdict_atomic(out, {"ok": 2})
        self.assertEqual(doc, json.load(open(final, encoding="utf-8")))
        out2 = BASE + "/atomic_fail"
        os.makedirs(out2)
        with mock.patch.object(mod.os, "replace", side_effect=OSError("boom")):
            with self.assertRaises(OSError):
                mod.write_verdict_atomic(out2, {"ok": 3})
        self.assertFalse(os.path.exists(out2 + "/verdict.json"))
        self.assertFalse(os.path.exists(out2 + "/verdict.json.tmp"))


if __name__ == "__main__":
    unittest.main()
