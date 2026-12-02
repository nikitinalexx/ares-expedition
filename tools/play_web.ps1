# Play TODAY's player in the browser (owner, 30/11: "not the week-old champion").
#
# Default: `2026-12-02_it1` - one self-play iteration ON TOP of `2026-12-02_diverse`.
#   * policy/phase/mulligan: unchanged from `2026-12-02_diverse` (which uses the 27/11 policy and critics)
#   * value: a trio whose members come from THREE DISTINCT CORPORA - `it1` (20 000 games written by the champion
#     itself), `fresh20k`, `rot_nocode`. As a bundle, each side with its own critics, A/B swap over 5 000 games:
#     as A 50.8 %, as B 54.9 % -> swapped 52.8 % [51.4, 54.2] (L444).
#   * why it works: a member from a DISTINCT sample decorrelates the ensemble; a fourth SEED of a corpus already in the
#     trio adds nothing (L438), while a whole new 20 000-game sample paid +2.8.
#
# The previous champion, for comparison:
#   #   powershell -ExecutionPolicy Bypass -File tools/play_web.ps1 `
#   #       -Value D:/ares/bundles/2026-12-02_diverse/models/value_1,D:/ares/bundles/2026-12-02_diverse/models/value_2,D:/ares/bundles/2026-12-02_diverse/models/value_3
#
#   powershell -ExecutionPolicy Bypass -File tools/play_web.ps1
param(
    [string]$Policy = "D:/ares/bundles/2026-11-27_five_it1/models/policy",
    [string]$Phase = "D:/ares/bundles/2026-11-27_five_it1/models/phase",
    [string]$Mulligan = "D:/ares/bundles/2026-11-27_five_it1/models/mulligan",
    [string]$Value = "D:/ares/bundles/2026-12-02_it1/models/value_1,D:/ares/bundles/2026-12-02_it1/models/value_2,D:/ares/bundles/2026-12-02_it1/models/value_3",
    # The probability shown in the UI comes from a critic trained on the OUTCOME (BCE), not the margin trio the search plays
    # with: an outcome model is already a log-odds, so it needs no fitted map and reads more decisively in decided games
    # (round 18-21, +30..40 points: 99.5 % against the trio's 98.8 %, with the actual rate 100 % over 209 rows - L458/L459).
    # Display only: `-Dares.agent.valueModel.display` never reaches the search's ranking.
    [string]$Display = "C:/ares/runs/value/outcome_it1_s1",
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
    "Policy:  $Policy"
    "Value:   $Value"
    "Display: $Display   (outcome critic, identity map)"
    "Profile: $Profile   (frontend: cd frontend; ng serve)"
    & mvn spring-boot:run -s .mvn/settings.xml "-Dspring-boot.run.profiles=$Profile" "-Dspring-boot.run.jvmArguments=$($jvm -join ' ')"
} finally {
    Pop-Location
}
