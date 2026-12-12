# Provenance of a frozen bundle: where each brick came from.
#
# The RUN.json of a bundle records the flags, the commit and the sha256 of every file, but not HOW each model was trained.
# That is brick 4-6 of the player anatomy (docs/KNOWLEDGE.md 0.1): without it "same critic" is unverifiable. This script
# reads the trainer's own train_metrics.json inside the bundle copies and writes one compact sidecar per bundle, which is
# then committed to docs/bundles/ together with the RUN.json.
#
#   powershell -NoProfile -File tools/bundle_provenance.ps1 -Bundle 2026-11-27_five_it1
#   powershell -NoProfile -File tools/bundle_provenance.ps1 -All
param(
    [string]$Bundle = "",
    [switch]$All
)

function Read-Provenance([string]$bundleDir) {
    $models = Join-Path $bundleDir "models"
    if (-not (Test-Path $models)) { return $null }
    $result = [ordered]@{ bundle = (Split-Path $bundleDir -Leaf); models = [ordered]@{} }
    Get-ChildItem $models -Directory | ForEach-Object {
        $metrics = Join-Path $_.FullName "train_metrics.json"
        if (-not (Test-Path $metrics)) {
            $result.models[$_.Name] = @{ note = "no train_metrics.json (a policy head, or an older export)" }
            return
        }
        $m = Get-Content $metrics -Raw | ConvertFrom-Json
        $result.models[$_.Name] = [ordered]@{
            corpus      = $m.data
            target      = $m.target
            games       = $m.games
            rows_train  = $m.rows_train
            dropped     = $m.dropped_columns
            best_epoch  = $m.best_epoch
            val_r2      = $m.val_r2
            auc         = $m.auc
            observation = $m.observation_hash
        }
    }
    return $result
}

$root = Split-Path -Parent $PSScriptRoot
$targets = @()
if ($All) {
    $targets = Get-ChildItem "D:/ares/bundles" -Directory | ForEach-Object { $_.FullName }
}
elseif ($Bundle) {
    $targets = @((Join-Path "D:/ares/bundles" $Bundle))
}
else {
    throw "pass -Bundle <name> or -All"
}

New-Item -ItemType Directory -Path (Join-Path $root "docs/bundles") -Force | Out-Null
foreach ($dir in $targets) {
    if (-not (Test-Path $dir)) { "missing: $dir"; continue }
    $prov = Read-Provenance $dir
    if ($null -eq $prov) { "no models/ in $dir"; continue }
    $out = Join-Path $root ("docs/bundles/" + $prov.bundle + ".provenance.json")
    $prov | ConvertTo-Json -Depth 6 | Set-Content -Path $out -Encoding UTF8
    "wrote $out"
}
