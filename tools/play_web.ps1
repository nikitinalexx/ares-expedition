# Play TODAY's player in the browser (owner, 30/11: "not the week-old champion").
#
# Today's work changed the VALUE, not the policy: the policy/phase/mulligan are still `five_it1`'s (no policy training ran
# today), and the value is today's best trio by the league. The defaults below are exactly that pair:
#   * policy/phase/mulligan: D:/ares/bundles/2026-11-27_five_it1/models
#   * value:                 today's 50 000-game self-generated trio (fresh50k_s1..3), which played
#                            51.6 % [46.7, 56.5] against the old trio - parity, not a gain.
#
# Other values from today, if you want to meet a different one:
#   * style-rotated trio:  C:/ares/runs/value/uni_s1,C:/ares/runs/value/uni_s2,C:/ares/runs/value/uni_s3
#   * income-style trio:   C:/ares/runs/value/inc_s1,C:/ares/runs/value/inc_s2,C:/ares/runs/value/inc_s3
#   * the old champion:    2026-11-27_five_it1 (for comparison)
#
#   powershell -ExecutionPolicy Bypass -File tools/play_web.ps1
param(
    [string]$Policy = "D:/ares/bundles/2026-11-27_five_it1/models/policy",
    [string]$Phase = "D:/ares/bundles/2026-11-27_five_it1/models/phase",
    [string]$Mulligan = "D:/ares/bundles/2026-11-27_five_it1/models/mulligan",
    [string]$Value = "C:/ares/runs/value/fresh50k_s1,C:/ares/runs/value/fresh50k_s2,C:/ares/runs/value/fresh50k_s3",
    [string]$Profile = "local"
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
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
        "-Dares.agent.valueModel.mulligan=$Mulligan",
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
    "Policy:  $Policy"
    "Value:   $Value"
    "Profile: $Profile   (frontend: cd frontend; ng serve)"
    & mvn spring-boot:run -s .mvn/settings.xml "-Dspring-boot.run.profiles=$Profile" "-Dspring-boot.run.jvmArguments=$($jvm -join ' ')"
} finally {
    Pop-Location
}
