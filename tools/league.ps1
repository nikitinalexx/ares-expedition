# League v0 - a value-variant ring (the first step of docs/archive/LEAGUE.md)
#
# What it can do TODAY: the compare runner seats two AGENT players with different VALUE models
# (`-Dares.agent.valueModel` vs `-Dares.agent.valueModel2`, AGENT vs AGENT_V2). The policy, phase and mulligan models
# are global system properties, so a full roster of past BUNDLES (policy + value tuples) needs the per-seat loading that
# does not exist yet - the ring below is the value axis, which is the axis the card line lived on.
#
# Each cell: 400 games, seats swapped every game, 12 threads. Six cells ~= 1-2 hours on this box.

param(
    [int]$Games = 400,
    [int]$Concurrency = 12,
    [string]$Out = "C:/ares/tmp/league_v0",
    [string]$Members = "champion=C:/ares/bundles/2026-11-27_five_it1/models/value_1,gate_off=C:/ares/runs/value/gate_off_s1,gate_on=C:/ares/runs/value/gate_on_s1,hand_u1=C:/ares/runs/value/hand_u1,hand_m1=C:/ares/runs/value/hand_m1",
    [string]$Pairs = "champion:gate_off,champion:gate_on,champion:hand_u1,gate_off:gate_on,hand_u1:hand_m1,gate_off:hand_u1"
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Push-Location $root
try {
    $cp = "target\classes;" + (Get-Content target\cp.txt -Raw).Trim()
    $prev = "D:/ares/bundles/2026-11-27_five_it1/models"
    $map = @{}
    foreach ($pair in $Members.Split(",")) {
        $kv = $pair.Split("=", 2)
        $map[$kv[0].Trim()] = $kv[1].Trim()
    }
    New-Item -ItemType Directory -Force -Path $Out | Out-Null
    foreach ($cell in $Pairs.Split(",")) {
        $ab = $cell.Split(":")
        $a = $ab[0].Trim(); $b = $ab[1].Trim()
        if (-not $map.ContainsKey($a) -or -not $map.ContainsKey($b)) { throw "unknown member in '$cell'" }
        $file = Join-Path $Out "$a-vs-$b.json"
        if (Test-Path $file) { "[LEAGUE] skip (done) $a vs $b"; continue }
        "[LEAGUE] $a vs $b, $Games games"
        $sw = [Diagnostics.Stopwatch]::StartNew()
        java @("-Xmx12g",
            "-Dares.agent.search=oneply", "-Dares.agent.search.symmetric=true", "-Dares.agent.search.pairs=true",
            "-Dares.agent.search.phasePlayout=true", "-Dares.agent.search.playout=MULLIGAN",
            "-Dares.agent.search.junkGate=MULLIGAN", "-Dares.agent.search.junkMargin=50",
            "-Dares.agent.search.determinize=true", "-Dares.agent.search.determinizeSamples=1",
            "-Dares.agent.search.types=BUILD_CARD,DRAFT_CARDS,PICK_PHASE,STANDARD_ACTION,PERFORM_BLUE_ACTION,DISCARD_CARDS,SELL_CARDS,SELL_CARDS_LAST_ROUND,BUILD_PAYMENT,PICK_CORPORATION,BLUE_INPUT,BUILD_INPUT,MULLIGAN",
            "-Dares.agent.models=$prev/policy",
            "-Dares.agent.valueModel=$($map[$a])",
            "-Dares.agent.valueModel2=$($map[$b])",
            "-Dares.agent.valueModel.phase=$prev/phase",
            "-Dares.agent.valueModel.mulligan=$prev/mulligan",
            "-cp", $cp, "com.terraforming.ares.selfplay.SelfPlayMain",
            "--mode", "compare", "--a", "AGENT", "--b", "AGENT_V2",
            "--games", "$Games", "--concurrency", "$Concurrency", "--out", $file) 2>&1 |
            Select-String "RESULT|CRASH" | ForEach-Object { $_.Line }
        "[LEAGUE] done in $([math]::Round($sw.Elapsed.TotalSeconds,0)) s"
    }
    py -3 ml/league.py --dir $Out
} finally {
    Pop-Location
}
