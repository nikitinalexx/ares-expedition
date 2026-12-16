"""Round 27 cue_preserve_screen tests: no-torch, new A2 insufficient VOID rule, 0.50 boundary, CLI/atomic."""
import copy
import json
import os
import shutil
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ML = os.path.dirname(HERE)
sys.path.insert(0, ML)
sys.path.insert(0, HERE)
import cue_preserve_common as common  # noqa: E402
import cue_preserve_screen as screen  # noqa: E402
from test_cue_preserve_common import _valid_report  # noqa: E402

ACTIVE_TMP = "C:/ares/tmp/coplan27"


def _parts(max_delta=0.10, member_fires=None):
    cues = common.cue_table()
    cue_res = {"cues": {}}
    for cue in cues:
        cue_res["cues"][cue["id"]] = {}
        for pn in common.PACK_NAMES:
            series = {}
            for name in screen.SERIES_NAMES:
                series[name] = {"mean": 0.0, "ci_low": -0.01, "ci_high": 0.01}
            cue_res["cues"][cue["id"]][pn] = {"n_rows": 4000, "n_games": 100, "clusters_G": 100,
                                              "status": "ok", "series": series}
    for pn in common.PACK_NAMES:
        own = cue_res["cues"]["score_my_points"][pn]["series"]
        op = cue_res["cues"]["score_op_points"][pn]["series"]
        own["candidate_value_3"] = {"mean": 1.0, "ci_low": 0.8, "ci_high": 1.2}
        own["candidate_trio"] = {"mean": 0.2, "ci_low": 0.1, "ci_high": 0.3}
        own["parent_trio"] = {"mean": 0.0, "ci_low": -0.1, "ci_high": 0.1}
        op["candidate_value_3"] = {"mean": -1.0, "ci_low": -1.2, "ci_high": -0.8}
        op["candidate_trio"] = {"mean": -0.2, "ci_low": -0.3, "ci_high": -0.1}
        op["parent_trio"] = {"mean": 0.0, "ci_low": -0.1, "ci_high": 0.1}
        for cid in [c["id"] for c in common.A2_CUES]:
            cue_res["cues"][cid][pn]["series"]["parent_value_3"] = {
                "mean": 0.0, "ci_low": -0.01, "ci_high": 0.01}
            cue_res["cues"][cid][pn]["series"]["candidate_value_3"] = {
                "mean": max_delta, "ci_low": max_delta - 0.01, "ci_high": max_delta + 0.01}
    fit = {}
    for pn in ("cycle8", "world_ps0"):
        fit[pn] = {"delta_member": {"dR2": 0.0, "dAUC": 0.0},
                   "delta_trio": {"dR2": 0.0, "dAUC": 0.0}}
    fit["pooled"] = {"delta_member": {"dR2": 0.0, "dAUC": 0.0},
                     "delta_trio": {"dR2": 0.0, "dAUC": 0.0},
                     "bootstrap_delta_member_r2_ci": [-0.005, 0.005],
                     "bootstrap_delta_trio_r2_ci": [-0.005, 0.005]}
    mdp = screen.member_delta_vs_parent(cue_res)
    a2 = {"parent_member_fires": member_fires or [], "candidate_member_fires": member_fires or [],
          "parent_trio_fires": [], "candidate_trio_fires": [],
          "series_means_cis": {}, "member_delta_vs_parent": mdp}
    return cue_res, fit, a2


class CuePreserveScreenTests(unittest.TestCase):

    def test_no_torch_or_trainer_imports(self):
        self.assertNotIn("torch", sys.modules)
        self.assertNotIn("train_value", sys.modules)
        self.assertNotIn("train_phase", sys.modules)
        self.assertNotIn("critic_probe", sys.modules)

    def test_all_cues_ok_void_rule_including_a2_insufficient(self):
        cue_res, fit, a2 = _parts()
        self.assertTrue(screen.enforce_all_cues_ok(cue_res))
        for cue in common.A2_CUES[:2] + ({"id": "score_my_points"},):
            cr = copy.deepcopy(cue_res)
            cr["cues"][cue["id"]]["cycle8"]["status"] = "insufficient_rows"
            cr["cues"][cue["id"]]["cycle8"]["series"] = None
            with self.assertRaises(screen.ScreenVoid) as ctx:
                screen.enforce_all_cues_ok(cr)
            self.assertEqual(ctx.exception.condition, "V_internal_bootstrap")
            # even if substantive bars would fail, VOID takes precedence because enforce runs before conditions
            with self.assertRaises(screen.ScreenVoid):
                screen.enforce_all_cues_ok(cr)
                screen.build_conditions(0.0, cr, fit, a2)

    def test_member_delta_table_and_preserve_0_50_boundary(self):
        cue_res, fit, a2 = _parts(max_delta=0.50)
        mdp = a2["member_delta_vs_parent"]
        self.assertEqual(set(mdp.keys()), set(common.PACK_NAMES))
        for pn in common.PACK_NAMES:
            self.assertEqual(list(mdp[pn]["per_cue"].keys()), [c["id"] for c in common.A2_CUES])
            self.assertEqual(mdp[pn]["max_abs_delta"], 0.50)
            self.assertEqual(mdp[pn]["argmax"], common.A2_CUES[0]["id"])
            row = mdp[pn]["per_cue"][common.A2_CUES[0]["id"]]
            self.assertEqual(row["delta"], 0.50)
            self.assertEqual(row["abs_delta"], 0.50)
            self.assertEqual(row["parent_ci"], [-0.01, 0.01])
        conds = screen.build_conditions(0.1, cue_res, fit, a2)
        self.assertEqual([c["id"] for c in conds], list(common.CONDITION_IDS))
        by_id = {c["id"]: c for c in conds}
        self.assertTrue(all(c["passed"] for c in conds), [c for c in conds if not c["passed"]])
        self.assertTrue(by_id["S_preserve_A2_member_delta_cycle8"]["passed"])
        self.assertEqual(by_id["S_preserve_A2_member_delta_cycle8"]["value"],
                         {"max_abs_delta": 0.50, "argmax": common.A2_CUES[0]["id"]})
        # exactly 0.50 passes, >0.50 fails per pack
        for pn in common.PACK_NAMES:
            for val, want in ((0.50, True), (0.500001, False), (-0.10, True)):
                cr, f, aa = _parts(max_delta=0.50)
                aa["member_delta_vs_parent"][pn]["per_cue"][common.A2_CUES[0]["id"]]["delta"] = val
                aa["member_delta_vs_parent"][pn]["per_cue"][common.A2_CUES[0]["id"]]["candidate_mean"] = val
                aa["member_delta_vs_parent"][pn]["per_cue"][common.A2_CUES[0]["id"]]["parent_mean"] = 0.0
                aa["member_delta_vs_parent"][pn]["per_cue"][common.A2_CUES[0]["id"]]["abs_delta"] = abs(val)
                aa["member_delta_vs_parent"][pn]["max_abs_delta"] = max(abs(val), 0.50)
                if abs(val) < 0.50:
                    # all others are 0.50 from _parts; max remains 0.50
                    aa["member_delta_vs_parent"][pn]["max_abs_delta"] = 0.50
                    aa["member_delta_vs_parent"][pn]["argmax"] = common.A2_CUES[1]["id"]
                c = {x["id"]: x for x in screen.build_conditions(0.1, cr, f, aa)}
                key = "S_preserve_A2_member_delta_%s" % pn
                if val == 0.50:
                    self.assertTrue(c[key]["passed"])
                elif val == 0.500001:
                    self.assertFalse(c[key]["passed"])
                else:
                    self.assertTrue(c[key]["passed"])
        # A2 fire gate remains conjunctive: candidate new fire fails even when preserve delta <=0.50
        cr, f, aa = _parts(max_delta=0.10)
        aa["parent_member_fires"] = []
        aa["candidate_member_fires"] = ["mc_own"]
        c = {x["id"]: x for x in screen.build_conditions(0.1, cr, f, aa)}
        self.assertTrue(c["S_preserve_A2_member_delta_cycle8"]["passed"])
        self.assertFalse(c["S_collateral_A2_member"]["passed"])
        # and a >0.50 safe-direction move fails preserve bar even with no new fires
        cr, f, aa = _parts(max_delta=0.60)
        c = {x["id"]: x for x in screen.build_conditions(0.1, cr, f, aa)}
        self.assertTrue(c["S_collateral_A2_member"]["passed"])
        self.assertFalse(c["S_preserve_A2_member_delta_cycle8"]["passed"])
        self.assertFalse(c["S_preserve_A2_member_delta_world_ps0"]["passed"])

    def test_member_delta_negative_and_abs_and_argmax(self):
        cue_res, fit, a2 = _parts(max_delta=0.10)
        cr = copy.deepcopy(cue_res)
        # put a -0.75 shift on mc_op in cycle8, +0.2 on mc_own
        for cid, means in (("mc_own", (0.0, 0.2)), ("mc_op", (0.0, -0.75))):
            for j, which in enumerate(("parent_value_3", "candidate_value_3")):
                cr["cues"][cid]["cycle8"]["series"][which] = {
                    "mean": means[j], "ci_low": means[j] - 0.01, "ci_high": means[j] + 0.01}
        mdp = screen.member_delta_vs_parent(cr)
        cy = mdp["cycle8"]
        self.assertEqual(cy["argmax"], "mc_op")
        self.assertEqual(cy["max_abs_delta"], 0.75)
        self.assertEqual(cy["per_cue"]["mc_op"]["delta"], -0.75)
        self.assertEqual(cy["per_cue"]["mc_op"]["abs_delta"], 0.75)
        self.assertEqual(mdp["world_ps0"]["max_abs_delta"], 0.10)

    def test_cli_guards_main_void_and_atomic_output(self):
        os.makedirs(ACTIVE_TMP, exist_ok=True)
        tmp = tempfile.mkdtemp(prefix="test_cps_cli_", dir=ACTIVE_TMP)
        try:
            out = os.path.join(tmp, "report.json")
            base = dict(candidate=common.RUN_DIR, parent_models=common.PARENT_MODELS,
                        packs=",".join(common.PACKS), names=common.NAMES, rows_per_type=400,
                        seed=47110, boot_seed=47120, out=out)
            a = SimpleNamespace(**base)
            norm, log, meta = screen.validate_cli_args(a)
            self.assertEqual(norm, screen._norm(out))
            for override in ({"candidate": "C:/wrong"}, {"parent_models": "C:/wrong"},
                             {"packs": reversed(common.PACKS)}, {"packs": common.PACKS[0]},
                             {"names": "D:/wrong"}, {"rows_per_type": 399}, {"seed": 46110},
                             {"boot_seed": 46120}, {"out": "relative.json"}, {"out": "D:/x.json"},
                             {"out": "C:/ares/tmp/coplan26/x.json"}):
                if override.get("packs") is not None and not isinstance(override["packs"], str):
                    override = dict(override, packs=",".join(override["packs"]))
                with self.assertRaises(screen.ScreenVoid) as ctx:
                    screen.validate_cli_args(SimpleNamespace(**{**base, **override}))
                self.assertEqual(ctx.exception.condition, "V_cli_args_paths_out", override)
            for suffix in ("", ".log", ".log.meta.json"):
                p = out + suffix
                with open(p, "w", encoding="utf-8") as h:
                    h.write("sentinel")
                with self.assertRaises(screen.ScreenVoid) as ctx:
                    screen.validate_cli_args(SimpleNamespace(**base))
                self.assertEqual(ctx.exception.condition, "V_cli_args_paths_out")
                with open(p, encoding="utf-8") as h:
                    self.assertEqual(h.read(), "sentinel")
                os.remove(p)
            argv = ["--candidate", base["candidate"], "--parent-models", base["parent_models"],
                    "--packs", base["packs"], "--names", base["names"], "--rows-per-type", "400",
                    "--seed", "1", "--boot-seed", "47120", "--out", out]
            self.assertEqual(screen.main(argv), 1)
            self.assertFalse(os.path.exists(out))
            self.assertFalse(os.path.exists(out + ".log"))
            self.assertFalse(os.path.exists(out + ".log.meta.json"))
            # atomic writer valid + NaN + existing temp/out sentinels
            good = _valid_report()
            out2 = os.path.join(tmp, "written.json")
            screen.write_report_atomic(out2, good)
            self.assertEqual(json.load(open(out2, encoding="utf-8"))["verdict"], "CUE_PRESERVE_GO")
            self.assertFalse(os.path.exists(out2 + ".tmp"))
            bad = copy.deepcopy(good)
            bad["power_disclosure"] = dict(bad["power_disclosure"], cell_prior=float("nan"))
            out3 = os.path.join(tmp, "badnan.json")
            with self.assertRaises(screen.ScreenVoid) as ctx:
                screen.write_report_atomic(out3, bad)
            self.assertEqual(ctx.exception.condition, "V_output_atomic")
            self.assertFalse(os.path.exists(out3))
            self.assertFalse(os.path.exists(out3 + ".tmp"))
            out4 = os.path.join(tmp, "tmp_exists.json")
            with open(out4 + ".tmp", "w", encoding="utf-8") as h:
                h.write("sentinel")
            with self.assertRaises(screen.ScreenVoid):
                screen.write_report_atomic(out4, good)
            self.assertEqual(open(out4 + ".tmp", encoding="utf-8").read(), "sentinel")
            self.assertFalse(os.path.exists(out4))
            out5 = os.path.join(tmp, "existing.json")
            with open(out5, "w", encoding="utf-8") as h:
                h.write("precious")
            with self.assertRaises(screen.ScreenVoid):
                screen.write_report_atomic(out5, good)
            self.assertEqual(open(out5, encoding="utf-8").read(), "precious")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
