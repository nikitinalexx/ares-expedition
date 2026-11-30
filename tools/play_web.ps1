# Play the champion in the browser (the owner's request, 30/11).
#
# The UI's "Test (learned + search)" option is the old "Ares" radio: it sends AGENT_V2 to the backend, which is the allowed
# difficulty that plays through the SECOND model set. So the properties below point the second set at the bundle - change
# `$Bundle` to meet another one.
#
#   powershell -ExecutionPolicy Bypass -File tools/play_web.ps1
#
# The frontend is separate: `cd frontend && ng serve`, then http://localhost:4200.
param(
    [string]$Bundle = "D:/ares/bundles/2026-11-27_five_it1/models",
    [string]$Profile = "local"
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Push-Location $root
try {
    $jvm = @(
        "-Xmx12g",
        # AGENT_V2 (the "Test" option): the second model set.
        "-Dares.agent.models2=$Bundle/policy",
        "-Dares.agent.valueModel2=$Bundle/value_1,$Bundle/value_2,$Bundle/value_3",
        # The first set too, so an AGENT opponent (the normal computer) also works in the same server.
        "-Dares.agent.models=$Bundle/policy",
        "-Dares.agent.valueModel=$Bundle/value_1,$Bundle/value_2,$Bundle/value_3",
        "-Dares.agent.valueModel.phase=$Bundle/phase",
        "-Dares.agent.valueModel.mulligan=$Bundle/mulligan",
        # The search: the same flags the bundle's play.ps1 uses (the line bundle's own tree flags are NOT used here).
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
    "Bundle: $Bundle"
    "Profile: $Profile   (frontend: cd frontend; ng serve)"
    # The value list contains commas: spring-boot.run.jvmArguments takes one string, so join with spaces.
    & mvn spring-boot:run -s .mvn/settings.xml "-Dspring-boot.run.profiles=$Profile" "-Dspring-boot.run.jvmArguments=$($jvm -join ' ')"
} finally {
    Pop-Location
}
