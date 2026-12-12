"""The end-game one-seat league cell: `terminalWindow=0.5` on ONE seat (the treatPolicy copy on C:).

Reads: the pooled A/B win rate and CI (the treatment pays only if the swapped score clears 50 + 2 SE), and the
CompareResult's average win points as the continuous margin readout. The margin ruler's validation (the L703
known-effect pair) must run before any margin-only ship.
"""
import sys

sys.path.insert(0, "ml")
import treatment_cell as t  # noqa: E402

t.CHAMPION = "C:/ares/bundles/2026-12-12_ach1282"
t.TREAT = t.CHAMPION + "_treat"
t.TREAT_MODELS = t.TREAT + "/models"

sys.argv = [
    "treatment_cell.py", "--name", "endgame_window", "--games", "4000",
    "--concurrency", "12", "--seed", "82",
    "--flag", "ares.agent.search.terminalWindow=0.5",
    "--question", "does the exact terminal read in the end-game window pay on ONE seat?",
    "--rule", "the treatment pays only if the swapped score clears 50 + 2 SE; the margin readout is the continuous "
              "average final-score margin, and a margin-only ship needs the L703 known-effect validation first",
]
t.main()
