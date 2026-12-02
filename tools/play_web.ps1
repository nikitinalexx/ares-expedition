# Play TODAY's player in the browser (owner, 30/11: "not the week-old champion").
#
# Default: `2026-12-02_diverse` - the first bundle in two days that beat the champion in the league.
#   * policy/phase/mulligan: unchanged from `2026-11-27_five_it1`
#   * value: a trio whose members come from THREE DIFFERENT CORPORA (`rot_nocode`, `fresh20k`, `w1`), not three seeds of
#     one corpus. As a bundle, each side with its own critics, A/B swap over 5 000 games: 53.3 % [51.9, 54.7] (L432).
#   * why it works: the deployed trio's members were interchangeable (L360); a member from a different corpus
#     decorrelates the ensemble by ~3-5 points, and the style content of that corpus does not matter (L427/L429/L431).
#
# The champion, for comparison:
#   #   powershell -ExecutionPolicy Bypass -File tools/play_web.ps1 -Value <2026-11-27_five_it1/models/value_1,...>
#
#   powershell -ExecutionPolicy Bypass -File tools/play_web.ps1
param(
    [string]$Policy = "D:/ares/bundles/2026-11-27_five_it1/models/policy",
    [string]$Phase = "D:/ares/bundles/2026-11-27_five_it1/models/phase",
    [string]$Mulligan = "D:/ares/bundles/2026-11-27_five_it1/models/mulligan",
    [string]$Value = "D:/ares/bundles/2026-12-02_diverse/models/value_1,D:/ares/bundles/2026-12-02_diverse/models/value_2,D:/ares/bundles/2026-12-02_diverse/models/value_3",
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
