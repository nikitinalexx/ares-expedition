# Play TODAY's player in the browser (owner, 30/11: "not the week-old champion").
#
# NO MODEL PATH IS WRITTEN HERE. The defaults are resolved at start-up from `D:/ares/CURRENT_CHAMPION.txt`, so this script
# cannot serve a stale player: freezing a champion is one write to that pointer (`py -3 ml/current_champion.py --set ...`)
# and the next launch serves it. (A default path written by hand was already three champions behind once; a pointer that is
# read is the executable check, not a comment.)
#
# Today: `2026-12-06_phase2` (L528) - the aligned champion with ONLY the phase critic refreshed on `plancond2mix`, +2.0 points
# over `2026-12-06_aligned` (52.01 % [50.63, 53.39], one cell; the replicate and the NETWORK anchor are in the ledger). Its
# predecessor `2026-12-06_aligned` is `2026-12-05_phase1` with the mulligan repointed to the current encoder (correctness, L525).
#
#   powershell -ExecutionPolicy Bypass -File tools/play_web.ps1
#   powershell -ExecutionPolicy Bypass -File tools/play_web.ps1 -Value <a,b,c> -Policy <path>   # an override still wins
param(
    [string]$Policy = "",
    [string]$Phase = "",
    [string]$Mulligan = "",
    [string]$Value = "",
    # The probability shown in the UI comes from a critic trained on the OUTCOME (BCE), not the margin trio the search plays
    # with: an outcome model is already a log-odds, so it needs no fitted map and reads more decisively in decided games
    # (round 18-21, +30..40 points: 99.5 % against the trio's 98.8 %, with the actual rate 100 % over 209 rows - L458/L459).
    # Display only: `-Dares.agent.valueModel.display` never reaches the search's ranking.
    [string]$Display = "C:/ares/runs/value/outcome_it1_s1",
    [string]$Profile = "local"
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot

$pointer = "D:/ares/CURRENT_CHAMPION.txt"
if (-not (Test-Path $pointer)) {
    # Falling back silently is the class of failure this project pays for: if the pointer is missing, say so and stop.
    throw "no $pointer - run: py -3 ml/current_champion.py --set D:/ares/bundles/<champion>"
}
$champion = (Get-Content $pointer -Raw).Trim()
if (-not $champion) { throw "$pointer is empty - no champion to serve" }
$bundle = "D:/ares/bundles/$champion"
if (-not (Test-Path "$bundle/models/policy")) { throw "$bundle/models/policy does not exist (pointer: $champion)" }

if (-not $Policy) { $Policy = "$bundle/models/policy" }
if (-not $Phase) { $Phase = "$bundle/models/phase" }
if (-not $Mulligan) { $Mulligan = "$bundle/models/mulligan" }
if (-not $Value) { $Value = "$bundle/models/value_1,$bundle/models/value_2,$bundle/models/value_3" }

Push-Location $root
try {
    # THE DEPLOYMENT CONFIG IS THE BUNDLE'S, NOT THIS SCRIPT'S (12/12). This list used to hard-code the search flags - including
    # `junkMargin=50` while the served champion's RUN.json declares 117, and no `ares.obs.layout` at all, so a 1282-wide bundle
    # could not be served. The pointer already makes the BRICKS follow the champion; the FLAGS must follow it too, or the served
    # player runs a config nobody measured. The overrides (-Policy/-Value/...) still win, because they come last.
    $runJson = "$bundle/RUN.json"
    if (-not (Test-Path $runJson)) { throw "$runJson does not exist - a bundle without its recipe cannot be served" }
    $bundleFlags = (Get-Content $runJson -Raw | ConvertFrom-Json).flags
    if (-not $bundleFlags) { throw "$runJson has no flags - the deployment config is missing" }
    $layout = $bundleFlags.'ares.obs.layout'
    if (-not $layout) { $layout = "2026-01" }
    $jvm = @("-Xmx12g")
    # Every flag the bundle declares (models, value critics, phase, mulligan, layout, search config) - read, not remembered.
    foreach ($property in $bundleFlags.PSObject.Properties) {
        $value = $property.Value
        if ($value -is [System.Object[]]) { $value = $value -join ',' }
        $jvm += "-D$($property.Name)=$value"
    }
    # The overrides win (Java keeps the LAST -D), then the display critic, which is a UI choice and not a deployment brick.
    $jvm += @(
        "-Dares.agent.models2=$Policy",
        "-Dares.agent.valueModel2=$Value",
        "-Dares.agent.models=$Policy",
        "-Dares.agent.valueModel=$Value",
        "-Dares.agent.valueModel.phase=$Phase",
        "-Dares.agent.valueModel.phase2=$Phase",
        "-Dares.agent.valueModel.mulligan=$Mulligan",
        "-Dares.agent.valueModel.mulligan2=$Mulligan",
        "-Dares.agent.valueModel.display=$Display"
    )
    "Serving: $champion  ($bundle)"
    "Layout:  $layout   (read from the bundle's RUN.json)"
    "Policy:  $Policy"
    "Value:   $Value"
    "Display: $Display   (outcome critic, identity map)"
    "Profile: $Profile   (frontend: cd frontend; ng serve)"
    & mvn spring-boot:run -s .mvn/settings.xml "-Dspring-boot.run.profiles=$Profile" "-Dspring-boot.run.jvmArguments=$($jvm -join ' ')"
} finally {
    Pop-Location
}
