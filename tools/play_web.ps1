# Play the REPO-SERVED player in the browser.
#
# Everything loaded by default is inside this repository: the agent flags come from the top-level `Procfile`
# (the same line Heroku runs) and the model weights come from `models/`. No absolute path, bundle pointer or
# external folder is needed after `git pull`.
#
#   powershell -ExecutionPolicy Bypass -File tools/play_web.ps1
#   powershell -ExecutionPolicy Bypass -File tools/play_web.ps1 -Profile local
#   powershell -ExecutionPolicy Bypass -File tools/play_web.ps1 -Value <a,b,c> -Policy <path>   # explicit override
param(
    [string]$Policy = "",
    [string]$Phase = "",
    [string]$Mulligan = "",
    [string]$Value = "",
    # Optional display-only critic (never used by search ranking). Empty = use the repo's value models as before.
    [string]$Display = "",
    [string]$Profile = "local"
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot

# The Procfile is the single deployment config. Copy its -Dares.* flags so local play matches the served player
# (and never passes the Heroku-only -Dserver.port=$PORT token).
$procfile = Join-Path $root "Procfile"
if (-not (Test-Path $procfile)) { throw "Procfile not found at $procfile - incomplete checkout" }
$webLine = Get-Content $procfile | Where-Object { $_ -match '^\s*web:' } | Select-Object -First 1
if (-not $webLine) { throw "Procfile has no web: line - cannot configure the served player" }
$jvm = @("-Xmx12g")
$flagCount = 0
$layout = ""
foreach ($token in (($webLine -replace '^\s*web:\s*', '') -split '\s+')) {
    if ($token -match '^-Dares\.') {
        $jvm += $token
        $flagCount += 1
        if ($token -match '^-Dares\.obs\.layout=(.+)$') { $layout = $Matches[1] }
    }
}
if ($flagCount -eq 0) { throw "Procfile web: line has no -Dares.* flags - cannot configure the served player" }
if (-not $layout) { $layout = "(default)" }

# Default paths are repo-relative `models/` (never any external folder).
if (-not $Policy) { $Policy = Join-Path $root "models/policy" }
if (-not $Phase) { $Phase = Join-Path $root "models/phase" }
if (-not $Mulligan) { $Mulligan = Join-Path $root "models/mulligan" }
if (-not $Value) {
    $Value = @(
        (Join-Path $root "models/value_1"),
        (Join-Path $root "models/value_2"),
        (Join-Path $root "models/value_3")
    ) -join ","
}
if (-not (Test-Path $Policy)) { throw "policy models not found in repo: $Policy" }
foreach ($dir in @($Phase, $Mulligan) + ($Value -split ',')) {
    if (-not (Test-Path (Join-Path $dir "model.json"))) { throw "model not found in repo: $dir" }
}
if ($Display -and -not (Test-Path (Join-Path $Display "model.json"))) { throw "display model not found: $Display" }

Push-Location $root
try {
    # These overrides make both seats use the same repo models. Java keeps the LAST -D, which is intentional.
    $jvm += @(
        "-Dares.agent.models2=$Policy",
        "-Dares.agent.valueModel2=$Value",
        "-Dares.agent.models=$Policy",
        "-Dares.agent.valueModel=$Value",
        "-Dares.agent.valueModel.phase=$Phase",
        "-Dares.agent.valueModel.phase2=$Phase",
        "-Dares.agent.valueModel.mulligan=$Mulligan",
        "-Dares.agent.valueModel.mulligan2=$Mulligan"
    )
    if ($Display) { $jvm += "-Dares.agent.valueModel.display=$Display" }
    "Serving: repo models/ ($root/models) with $flagCount flags from Procfile"
    "Layout:  $layout   (read from Procfile)"
    "Policy:  $Policy"
    "Value:   $Value"
    if ($Display) { "Display: $Display" }
    "Profile: $Profile   (frontend: cd frontend; ng serve)"
    & mvn spring-boot:run -s .mvn/settings.xml "-Dspring-boot.run.profiles=$Profile" "-Dspring-boot.run.jvmArguments=$($jvm -join ' ')"
} finally {
    Pop-Location
}
