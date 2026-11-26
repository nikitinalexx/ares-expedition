# One product arm, one place for the flags.
#
# Why: the night of 25/11 lost a baseline because the exact command behind "51.6%" was never stored. Every arm in this
# file is the deployment configuration (13 search types, pairs, phasePlayout, playout/junkGate, honest determinization,
# the phase and mulligan critics) with exactly ONE variable changed - usually the value-model list.
#
#   powershell -NoProfile -File tools/run_product_arm.ps1 -Name vsnet_trio_1000 -ValueModel "DIR1,DIR2,DIR3" -Games 1000
#
# Prints the [CONFIG] block and the RESULT line; the JSON lands in D:/ares/tmp/<Name>.json.
param(
    [Parameter(Mandatory = $true)][string]$Name,
    [Parameter(Mandatory = $true)][string]$ValueModel,
    [int]$Games = 1000,
    [int]$Concurrency = 8,
    [string]$Policy = "D:/ares/runs/policy/1120_clean5000",
    [string]$PhaseValue = "D:/ares/runs/value/v_1118-0058_13_s1",
    [string]$MulliganValue = "D:/ares/runs/value/v_1119_hand",
    [string]$Opponent = "NETWORK",
    [string]$Extra = "",
    [string]$Out = "",
    # "compare" (default) measures a win rate; "play" records a corpus with the same flags, which is what the
    # acceptance gate (ml/balance_metrics.py) reads.
    [ValidateSet("compare", "play")][string]$Mode = "compare",
    [string]$Corpus = ""
)

$root = Split-Path -Parent $PSScriptRoot
Push-Location $root
try {
    if (-not (Test-Path target/cp.txt)) {
        throw "target/cp.txt is missing - mvn clean deletes it. Regenerate: mvn -s .mvn/settings.xml dependency:build-classpath `"-Dmdep.outputFile=target/cp.txt`""
    }
    $cp = "target\classes;" + (Get-Content target\cp.txt -Raw).Trim()
    if (-not $Out) { $Out = "D:/ares/tmp/$Name.json" }

    $args = @(
        "-Xmx14g",
        "-Dares.agent.search=oneply",
        "-Dares.agent.search.symmetric=true",
        "-Dares.agent.search.pairs=true",
        "-Dares.agent.search.phasePlayout=true",
        "-Dares.agent.search.playout=MULLIGAN",
        "-Dares.agent.search.junkGate=MULLIGAN",
        "-Dares.agent.search.junkMargin=50",
        "-Dares.agent.search.determinize=true",
        "-Dares.agent.search.determinizeSamples=1",
        "-Dares.agent.valueModel.phase=$PhaseValue",
        "-Dares.agent.valueModel.mulligan=$MulliganValue",
        "-Dares.agent.search.types=BUILD_CARD,DRAFT_CARDS,PICK_PHASE,STANDARD_ACTION,PERFORM_BLUE_ACTION,DISCARD_CARDS,SELL_CARDS,SELL_CARDS_LAST_ROUND,BUILD_PAYMENT,PICK_CORPORATION,BLUE_INPUT,BUILD_INPUT,MULLIGAN",
        "-Dares.agent.models=$Policy",
        "-Dares.agent.valueModel=$ValueModel"
    )
    if ($Extra) { $args += $Extra.Split(" ") }

    if ($Mode -eq "play") {
        if (-not $Corpus) { $Corpus = "D:/ares/data/$Name" }
        Remove-Item -Recurse -Force $Corpus -ErrorAction SilentlyContinue
        $args += @("-cp", $cp, "com.terraforming.ares.selfplay.SelfPlayMain",
            "--mode", "play", "--matchups", "AGENT:${Opponent}:1",
            "--games", "$Games", "--threads", "$Concurrency", "--games-per-chunk", "$Games",
            "--max-rows-per-game-type", "0", "--out", $Corpus)
    }
    else {
        $args += @("-cp", $cp, "com.terraforming.ares.selfplay.SelfPlayMain",
            "--mode", "compare", "--a", "AGENT", "--b", $Opponent,
            "--games", "$Games", "--concurrency", "$Concurrency", "--out", $Out)
    }

    $started = Get-Date
    java @args 2>&1 | Select-String "RESULT|CONFIG|SELFPLAY" | ForEach-Object { $_.Line } | Tee-Object -FilePath "D:/ares/tmp/$Name.log"
    $seconds = ((Get-Date) - $started).TotalSeconds
    if ($seconds -gt 0) {
        "ARM {0}: {1} games in {2:N0} s = {3:N2} games/s" -f $Name, $Games, $seconds, ($Games / $seconds)
    }
    if ($Mode -eq "play") {
        "CORPUS {0} written; run: py -3 -c `"import sys,json; sys.path.insert(0,'ml'); import balance_metrics; print(json.dumps(balance_metrics.metrics('{0}'), indent=1))`"" -f $Corpus
    }
}
finally {
    Pop-Location
}
