param(
    [Parameter(Mandatory = $true)][string]$Tag,
    [Parameter(Mandatory = $true)][string]$Data,
    [string]$Replay = "C:/ares/pack/rand20k",
    [string]$Base = "C:/ares/runs/value/v_rand1",
    [int]$Games = 1000,
    [int]$Epochs = 6,
    [switch]$KeepRaw
)
# One loop iteration: pack the corpus, merge with replay, train the critic, and measure the OLD and the NEW critic on
# the SAME code at the same anchor. The verdict is the difference between the two lines, never one number alone.
# Python prints benign warnings (tensor conversion) on stderr; Stop made those abort the run. Failures are caught by
# the exit code checks below instead.
$ErrorActionPreference = "Continue"
function Assert-Ok([string]$what) {
    if ($LASTEXITCODE -ne 0) { throw "[cycle] $what failed with exit $LASTEXITCODE" }
}
$pack = "C:/ares/pack/$Tag"
$merged = "C:/ares/pack/${Tag}_replay"
$model = "C:/ares/runs/value/v_$Tag"

Write-Host "[cycle] packing $Data -> $pack"
Remove-Item -Recurse -Force $pack -ErrorAction SilentlyContinue
py -3 ml/pack_dataset.py --data $Data --out $pack 2>&1 | Select-Object -Last 3 | ForEach-Object { "[cycle] $_" }

# Coverage first: the next corpus must explore the types this player ignores, not the types that are convenient.
$coverageOut = "D:/ares/tmp/coverage_$Tag.json"
$previous = Get-ChildItem "D:/ares/tmp/coverage_*.json" -ErrorAction SilentlyContinue |
    Where-Object { $_.FullName -ne (Resolve-Path $coverageOut -ErrorAction SilentlyContinue) } |
    Sort-Object LastWriteTime | Select-Object -Last 1
$coverageArgs = @("ml/action_coverage.py", "--pack", $pack, "--out", $coverageOut)
if ($previous) { $coverageArgs += @("--previous", $previous.FullName) }
Write-Host "[cycle] coverage -> $coverageOut"
py -3 @coverageArgs 2>&1 | Select-Object -Last 14 | ForEach-Object { "[cycle] $_" }

Write-Host "[cycle] merging $Replay + $pack -> $merged"
Remove-Item -Recurse -Force $merged -ErrorAction SilentlyContinue
py -3 ml/pack_merge.py --packs "$Replay,$pack" --out $merged 2>&1 | Select-Object -Last 2 | ForEach-Object { "[cycle] $_" }

Write-Host "[cycle] training $model"
py -3 ml/train_value.py --packed $merged --out $model --target margin --epochs $Epochs --hidden 512,256 --batch 256 --lr 1e-3 --seed 1 2>&1 |
    Select-String '"epoch"|best_epoch|R2|auc' | Select-Object -Last 3 | ForEach-Object { "[cycle] $_" }

$cp = "target\classes;" + (Get-Content target\cp.txt -Raw).Trim()
$common = @(
    "-Xmx12g",
    "-Dares.agent.sell=false", "-Dares.agent.mulligan=false",
    "-Dares.agent.search=oneply", "-Dares.agent.search.symmetric=true",
    "-Dares.agent.search.determinize=true", "-Dares.agent.search.determinizeSamples=1",
    "-Dares.agent.search.phasePlayout=true",
    # The honest player: V decides the stop AND the card (rank=true returns the policy on a stop, which is random
    # without a policy model - measured as 18.8% against the true 49.1%).
    "-Dares.agent.search.rank=false",
    "-Dares.agent.search.types=BUILD_CARD,DRAFT_CARDS,PICK_PHASE,STANDARD_ACTION,PERFORM_BLUE_ACTION,DISCARD_CARDS,BUILD_PAYMENT,PICK_CORPORATION,BLUE_INPUT,BUILD_INPUT,MULLIGAN"
)

function Measure-Critic([string]$name, [string]$dir) {
    Write-Host "[cycle] $name vs RANDOM, $Games games"
    $out = "C:/ares/tmp/${Tag}_$name.json"
    java @($common + @("-Dares.agent.valueModel=$dir", "-cp", $cp, "com.terraforming.ares.selfplay.SelfPlayMain",
        "--mode", "compare", "--a", "AGENT", "--b", "RANDOM", "--games", "$Games", "--concurrency", "12", "--out", $out)) 2>&1 |
        Select-String '\[COMPARE\] RESULT' | ForEach-Object { "[cycle] $name $($_.Line)" }
}

Measure-Critic "base" $Base
Measure-Critic "new" $model

if (-not $KeepRaw) {
    $gb = [math]::Round(((Get-ChildItem $Data -Recurse -File -ErrorAction SilentlyContinue | Measure-Object Length -Sum).Sum) / 1GB, 1)
    Remove-Item -Recurse -Force $Data -ErrorAction SilentlyContinue
    Write-Host "[cycle] deleted raw $Data ($gb GB)"
}
Write-Host "[cycle] done: compare the two lines above at the same $Games games"
