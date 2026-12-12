# Paired card labels (METHOD 26): one command, one sample.
#
# The instrument: RelabelQ captures a state at the first card decision of the type at or after a random turn, applies every
# arm of the menu to a copy, and plays the rest of the game in the SAME world (state seed, K worlds). The label of an arm
# is the final margin, so two arms of one state differ by the card and nothing else.
#
# Cost: a search-enabled playout is ~25-60 s. States are captured sequentially (the decision probe is per-thread); the arms
# run in parallel across states. 150 states x 4 arms x 2 worlds on 12 threads is under an hour on this box.
#
# Read the sample with:
#   py -3 ml/pair_check.py --rows C:/ares/tmp/pairs_build.json --model C:/ares/runs/value/gate_off_s1
# then train:
#   py -3 ml/train_pairs.py --rows C:/ares/tmp/pairs_build.json --template C:/ares/runs/value/gate_off_s1 ^
#       --out C:/ares/runs/pairs/p1 --epochs 60
#
# Acceptance (pre-declared, L327): out-of-fold pairwise accuracy > 0.5 with a state-clustered CI excluding 0.5; the ordering
# correlation with the measured dM > 0; then the engine identity swap at >= 200 games; then the player 4 000 games against
# the masked control (no +2 gate - 4 000 cannot resolve it).

param(
    [string]$Out = "C:/ares/tmp/pairs_build.json",
    [string]$Type = "BUILD_CARD",
    [int]$Positions = 150,
    [int]$Candidates = 4,
    [int]$Worlds = 2,
    [int]$Threads = 12,
    [string]$Value = "C:/ares/runs/value/gate_off_s1"
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Push-Location $root
try {
    $cp = "target\classes;" + (Get-Content target\cp.txt -Raw).Trim()
    $prev = "D:/ares/bundles/2026-11-27_five_it1/models"
    java @("-Xmx12g",
        "-Dares.agent.search=oneply", "-Dares.agent.search.symmetric=true", "-Dares.agent.search.pairs=true",
        "-Dares.agent.search.phasePlayout=true", "-Dares.agent.search.playout=MULLIGAN",
        "-Dares.agent.search.junkGate=MULLIGAN", "-Dares.agent.search.junkMargin=50",
        "-Dares.agent.search.determinize=true", "-Dares.agent.search.determinizeSamples=1",
        "-Dares.agent.search.types=BUILD_CARD,DRAFT_CARDS,PICK_PHASE,STANDARD_ACTION,PERFORM_BLUE_ACTION,DISCARD_CARDS,SELL_CARDS,SELL_CARDS_LAST_ROUND,BUILD_PAYMENT,PICK_CORPORATION,BLUE_INPUT,BUILD_INPUT,MULLIGAN",
        "-Dares.agent.models=$prev/policy",
        "-Dares.agent.valueModel=$Value",
        "-Dares.agent.valueModel.phase=$prev/phase",
        "-Dares.agent.valueModel.mulligan=$prev/mulligan",
        "-cp", $cp, "com.terraforming.ares.selfplay.SelfPlayMain",
        "--mode", "relabelq", "--out", $Out, "--positions", "$Positions", "--type", $Type,
        "--candidates", "$Candidates", "--worlds", "$Worlds", "--threads", "$Threads") 2>&1 |
        Select-String "RELABELQ|CRASH" | ForEach-Object { $_.Line }
    py -3 ml/pair_check.py --rows $Out --model $Value
    py -3 ml/train_pairs.py --rows $Out --template $Value --out C:/ares/runs/pairs/p1 --epochs 60
} finally {
    Pop-Location
}
