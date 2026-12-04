# Play TODAY's player in the browser (owner, 30/11: "not the week-old champion").
#
# NO MODEL PATH IS WRITTEN HERE. The defaults are resolved at start-up from `D:/ares/CURRENT_CHAMPION.txt`, so this script
# cannot serve a stale player: freezing a champion is one write to that pointer (`py -3 ml/current_champion.py --set ...`)
# and the next launch serves it. (A default path written by hand was already three champions behind once; a pointer that is
# read is the executable check, not a comment.)
#
# Today: `2026-12-04_planmix` - the conditional-plan world (phase 3 halves when the opponent holds two blue cards) ADDED to
# the champion's own corpus: 40 000 games, trio {planmix_s1, it2_s1, rot_nocode}, +1.2 points over `2026-12-02_it2` over
# 10 000 games, 51.2 % [50.2, 52.2] (L488). The value member is the only thing that changed; policy/phase/mulligan are the
# champion's.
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
    $jvm = @(
        "-Xmx12g",
        # The "Test" option in the UI is AGENT_V2, which plays the SECOND model set.
        "-Dares.agent.models2=$Policy",
        "-Dares.agent.valueModel2=$Value",
        # The first set too, so a normal computer works in the same server.
        "-Dares.agent.models=$Policy",
        "-Dares.agent.valueModel=$Value",
        "-Dares.agent.valueModel.phase=$Phase",
        "-Dares.agent.valueModel.phase2=$Phase",
        "-Dares.agent.valueModel.mulligan=$Mulligan",
        "-Dares.agent.valueModel.mulligan2=$Mulligan",
        "-Dares.agent.valueModel.display=$Display",
        "-Dares.agent.search=oneply",
        "-Dares.agent.search.symmetric=true",
        "-Dares.agent.search.pairs=true",
        "-Dares.agent.search.phasePlayout=true",
        "-Dares.agent.search.playout=MULLIGAN",
        "-Dares.agent.search.junkGate=MULLIGAN",
        "-Dares.agent.search.junkMargin=50",
        "-Dares.agent.search.determinize=true",
        "-Dares.agent.search.determinizeSamples=1",
        "-Dares.agent.search.types=BUILD_CARD,DRAFT_CARDS,PICK_PHASE,STANDARD_ACTION,PERFORM_BLUE_ACTION,DISCARD_CARDS,SELL_CARDS,SELL_CARDS_LAST_ROUND,BUILD_PAYMENT,PICK_CORPORATION,BLUE_INPUT,BUILD_INPUT,MULLIGAN"
    )
    "Serving: $champion  ($bundle)"
    "Policy:  $Policy"
    "Value:   $Value"
    "Display: $Display   (outcome critic, identity map)"
    "Profile: $Profile   (frontend: cd frontend; ng serve)"
    & mvn spring-boot:run -s .mvn/settings.xml "-Dspring-boot.run.profiles=$Profile" "-Dspring-boot.run.jvmArguments=$($jvm -join ' ')"
} finally {
    Pop-Location
}
