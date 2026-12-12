# Play ONE headless game with a bundle (no server, no browser): watch the champion play SMART or NETWORK and read the result.
#
#   powershell -ExecutionPolicy Bypass -File tools/play_game.ps1                       # the champion vs SMART, 1 game
#   powershell -ExecutionPolicy Bypass -File tools/play_game.ps1 -Opponent NETWORK -Games 3
#   powershell -ExecutionPolicy Bypass -File tools/play_game.ps1 -Bundle D:/ares/bundles/2026-12-02_diverse
#
# The bundle's own `RUN.json` supplies the flags (the same 13-type search the numbers were measured with). The recorded game
# lands in `-Out` so `ml/check_player.py --keep` or the seat/card instruments can read it afterwards.
param(
    [string]$Bundle = "D:/ares/bundles/2026-12-02_it1",
    [string]$Opponent = "SMART",
    [int]$Games = 1,
    [string]$Out = "C:/ares/tmp/play_game"
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Push-Location $root
try {
    if (-not (Test-Path (Join-Path $Bundle "RUN.json"))) { throw "$Bundle has no RUN.json" }
    if (-not (Test-Path "target/cp.txt")) { throw "target/cp.txt is missing: run 'mvn -s .mvn/settings.xml compile' first" }
    $classpath = "target/classes" + [IO.Path]::PathSeparator + (Get-Content "target/cp.txt" -Raw).Trim()

    # the flags come from the bundle, so this is the player the league measured, not a hand-typed approximation
    $flagArgs = py -3 -c "import json,sys; d=json.load(open(sys.argv[1],encoding='utf-8-sig')); print('\n'.join('-D%s=%s' % (k,v) for k,v in d['flags'].items()))" (Join-Path $Bundle "RUN.json")
    $jvm = @("-Xmx8g") + ($flagArgs | Where-Object { $_ })
    New-Item -ItemType Directory -Force -Path $Out | Out-Null

    "Bundle:   $Bundle"
    "Opponent: $Opponent $($Games)x  ->  $Out"
    & java @jvm -cp $classpath com.terraforming.ares.selfplay.SelfPlayMain --mode play --out $Out --games $Games `
        --games-per-chunk $Games --matchups "AGENT:$($Opponent):1" --threads 1 --max-rows-per-game-type 0
} finally {
    Pop-Location
}
