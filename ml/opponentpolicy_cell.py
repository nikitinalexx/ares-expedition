"""The v4.1 one-seat league cell: the treatment copy lives on C: (the owner's rule: no new work on D:).

`ml/treatment_cell.py` hard-codes D:/ares/bundles for the champion and its _treat copy; this driver points both at the
served C: bundle before calling its main, so the cell applies `opponentPick=POLICY` to ONE seat via `treatPolicy`.
"""
import sys

sys.path.insert(0, "ml")
import treatment_cell as t  # noqa: E402

t.CHAMPION = "C:/ares/bundles/2026-12-12_ach1282"
t.TREAT = t.CHAMPION + "_treat"
t.TREAT_MODELS = t.TREAT + "/models"

sys.argv = [
    "treatment_cell.py", "--name", "opponentpolicy", "--games", "4000",
    "--concurrency", "12", "--seed", "81",
    "--flag", "ares.agent.search.opponentPick=POLICY",
    "--question", "does the phase playout's opponent model (Policy instead of Uniform) pay on ONE seat?",
]
t.main()
