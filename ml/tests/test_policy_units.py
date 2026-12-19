"""Policy/GAE objective unit guards (audit L903/L913): wrong behaviour formula and mixed reward/critic units refuse."""
import os
import sys
import unittest
from types import SimpleNamespace

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import gae  # noqa: E402
import train_policy_ce as tpc  # noqa: E402


class PolicyBehaviourGuardTest(unittest.TestCase):
    def args(self, **overrides):
        base = dict(objective="pg-uniform", data="", packed="C:/pack", behaviour=0.2)
        base.update(overrides)
        return SimpleNamespace(**base)

    def test_policy_controlled_type_with_matching_explore_is_allowed(self):
        manifest = {"recipe": {"generator": "C:/missing", "explore": "PICK_PHASE:0.2",
                               "flags": {"ares.agent.search": "oneply",
                                         "ares.agent.search.types": "BUILD_CARD,STANDARD_ACTION"}}}
        tpc.validate_pg_behaviour(self.args(), manifest, ["PICK_PHASE"])

    def test_search_handled_type_is_refused(self):
        manifest = {"recipe": {"generator": "C:/missing", "explore": "BUILD_CARD:0.2",
                               "flags": {"ares.agent.search": "oneply",
                                         "ares.agent.search.types": "BUILD_CARD,STANDARD_ACTION"}}}
        with self.assertRaises(SystemExit) as caught:
            tpc.validate_pg_behaviour(self.args(), manifest, ["BUILD_CARD"])
        self.assertIn("search=oneply", str(caught.exception))

    def test_explore_probability_must_match_behaviour(self):
        manifest = {"recipe": {"generator": "C:/missing", "explore": "PICK_PHASE:0.3",
                               "flags": {"ares.agent.search": "oneply",
                                         "ares.agent.search.types": "BUILD_CARD"}}}
        with self.assertRaises(SystemExit) as caught:
            tpc.validate_pg_behaviour(self.args(behaviour=0.2), manifest, ["PICK_PHASE"])
        self.assertIn("explore probability", str(caught.exception))

    def test_missing_recipe_and_zero_corpus_are_refused(self):
        with self.assertRaises(SystemExit):
            tpc.validate_pg_behaviour(self.args(), None, ["PICK_PHASE"])
        manifest = {"recipe": {"generator": "zero", "zero": True, "explore": "PICK_PHASE:0.2"}}
        with self.assertRaises(SystemExit):
            tpc.validate_pg_behaviour(self.args(), manifest, ["PICK_PHASE"])


class PolicyGradientLossTest(unittest.TestCase):
    def test_pg_uniform_gradient_is_importance_weighted_reinforce(self):
        import torch
        logits = torch.tensor([[1.0, 0.5, -0.2]], requires_grad=True)
        chosen = torch.tensor([0])
        behaviour = torch.tensor([0.8])
        weight = torch.tensor([0.3])
        loss = tpc.pg_uniform_loss(logits, chosen, behaviour, weight)
        loss.backward()
        prob = torch.softmax(logits.detach(), dim=1)
        ratio = float(prob[0, 0] / behaviour[0])
        expected = -float(weight[0]) * ratio * (torch.nn.functional.one_hot(chosen, 3).float() - prob)
        self.assertTrue(torch.allclose(logits.grad, expected, atol=1e-6), (logits.grad, expected))

    def test_pg_uniform_surrogate_differs_from_old_buggy_log_multiplier(self):
        import torch
        logits = torch.tensor([[0.2, -2.0]], requires_grad=True)
        chosen = torch.tensor([1])
        behaviour = torch.tensor([0.1])
        weight = torch.tensor([0.5])
        loss = tpc.pg_uniform_loss(logits, chosen, behaviour, weight)
        loss.backward()
        log_pi = torch.log_softmax(logits.detach(), dim=1)[0, 1]
        # old factor (1+log_pi) is far from 1 for unlikely chosen action; fixed loss uses exact factor 1
        old_grad = torch.autograd.grad(
            -(weight * (torch.exp(torch.log_softmax(logits, dim=1)[0, 1]) / behaviour) * torch.log_softmax(logits, dim=1)[0, 1]).mean(),
            logits, retain_graph=True)[0]
        self.assertFalse(torch.allclose(logits.grad, old_grad, atol=1e-4))
        self.assertTrue(log_pi < -1.0)

    def test_pg_uniform_negative_advantage_flips_gradient_sign(self):
        import torch
        pos = torch.tensor([[0.4, -0.3, 0.1]], requires_grad=True)
        neg = pos.detach().clone().requires_grad_(True)
        chosen = torch.tensor([1])
        behaviour = torch.tensor([0.25])
        w = torch.tensor([0.35])
        tpc.pg_uniform_loss(pos, chosen, behaviour, w).backward()
        tpc.pg_uniform_loss(neg, chosen, behaviour, -w).backward()
        self.assertTrue(torch.allclose(pos.grad, -neg.grad, atol=1e-6), (pos.grad, neg.grad))
        self.assertLess(float(pos.grad[0, 1]), 0.0)   # positive advantage: descent increases chosen prob
        self.assertGreater(float(neg.grad[0, 1]), 0.0)  # negative advantage: descent decreases chosen prob

    def test_pg_objective_refuses_positive_advantage_floor(self):
        with self.assertRaises(SystemExit) as caught:
            tpc.validate_pg_adv_clip("pg-uniform", 0.2, 3.0)
        self.assertIn("signed", str(caught.exception))
        tpc.validate_pg_adv_clip("pg-uniform", -1.0, 1.0)
        tpc.validate_pg_adv_clip("ce", 0.2, 3.0)

class GaeUnitsTest(unittest.TestCase):
    def test_mismatched_or_mixed_targets_are_refused(self):
        self.assertEqual("outcome", gae.validate_targets(["outcome", "outcome"], "outcome"))
        with self.assertRaises(SystemExit):
            gae.validate_targets(["margin", "margin"], "outcome")
        with self.assertRaises(SystemExit):
            gae.validate_targets(["margin", "outcome"], "outcome")

    def test_outcome_value_is_probability_not_raw_margin(self):
        raw = np.array([-2.0, 0.0, 2.0])
        prob = gae.value_for_reward(raw, "outcome")
        self.assertAlmostEqual(0.5, prob[1], places=12)
        self.assertTrue(np.all((prob > 0) & (prob < 1)))
        np.testing.assert_allclose(raw, gae.value_for_reward(raw, "margin"))


if __name__ == "__main__":
    unittest.main()
