param(
    [string[]]$Roots = @("C:\", "D:\"),
    [int]$MinGB = 2,
    [int]$Top = 30,
    [string]$Snapshot = "D:/ares/tmp/disk_audit.json",
    [switch]$Clean,
    [int]$MaxAgeDays = 3,
    [int]$KeepActiveHours = 6
)
# Disk audit: find the big directories WITHOUT remembering where they are. It scans the top level of each drive (so a
# forgotten C:\ares shows up), then drills into every top-level directory above MinGB and lists its children. The snapshot
# is compared with the previous run, so a directory that GREW or APPEARED since the last audit is printed explicitly.
# -Clean deletes only known disposable data (data/stage/tmp/bench_*/sl_* under the ares roots, pip cache, NVIDIA DXCache)
# older than MaxAgeDays; models, runs, packs and anything modified in the last KeepActiveHours are never touched.

$ErrorActionPreference = "SilentlyContinue"
$skip = @("Windows", "Program Files", "Program Files (x86)", "ProgramData", '$Recycle.Bin', "System Volume Information",
          "Recovery", "PerfLogs", "Windows.old")
$cacheDirs = @("C:\Users\$env:USERNAME\AppData\Local\pip", "C:\Users\$env:USERNAME\AppData\Local\NVIDIA\DXCache",
               "C:\Users\$env:USERNAME\.gradle\caches", "C:\Users\$env:USERNAME\.m2\repository")
$keepMarkers = @("runs", "models", "pack", "model", "bundle", "weights")
$deletePatterns = @("\\data\\", "\\stage\\", "\\tmp\\bench_", "\\tmp\\sl_", "\\tmp\\profile_", "\\tmp\\c_", "\\logs\\")

function Measure-Dir($path) {
    $m = Get-ChildItem -LiteralPath $path -Recurse -File -ErrorAction SilentlyContinue | Measure-Object Length -Sum
    return [pscustomobject]@{ Bytes = [int64]($m.Sum); Files = [int]$m.Count }
}

function Age-Days($path) {
    $t = (Get-Item -LiteralPath $path).LastWriteTime
    return [Math]::Round(((Get-Date) - $t).TotalDays, 1)
}

$previous = @{}
if (Test-Path $Snapshot) {
    try { (Get-Content $Snapshot -Raw | ConvertFrom-Json).PSObject.Properties | ForEach-Object { $previous[$_.Name] = [int64]$_.Value } } catch {}
}
$current = [ordered]@{}
$rows = @()

foreach ($root in $Roots) {
    $tops = Get-ChildItem -LiteralPath $root -Directory -Force -ErrorAction SilentlyContinue |
            Where-Object { $skip -notcontains $_.Name }
    foreach ($d in $tops) {
        $m = Measure-Dir $d.FullName
        $gb = [Math]::Round($m.Bytes / 1GB, 2)
        if ($gb -lt $MinGB) { continue }
        $age = Age-Days $d.FullName
        $current[$d.FullName] = $m.Bytes
        $rows += [pscustomobject]@{ Path = $d.FullName; GB = $gb; AgeDays = $age; Files = $m.Files; Level = 1 }
        # drill one level: the big children of a big directory
        $children = Get-ChildItem -LiteralPath $d.FullName -Directory -Force -ErrorAction SilentlyContinue
        foreach ($c in $children) {
            $cm = Measure-Dir $c.FullName
            $cgb = [Math]::Round($cm.Bytes / 1GB, 2)
            if ($cgb -lt $MinGB) { continue }
            $current[$c.FullName] = $cm.Bytes
            $rows += [pscustomobject]@{ Path = $c.FullName; GB = $cgb; AgeDays = (Age-Days $c.FullName); Files = $cm.Files; Level = 2 }
        }
    }
}

$rows | Sort-Object GB -Descending | Select-Object -First $Top |
    Format-Table @{n = 'GB'; e = { $_.GB }}, @{n = 'Age d'; e = { $_.AgeDays }}, @{n = 'Files'; e = { $_.Files }}, Path -AutoSize

"=== new or grown since the last audit (>= {0} GB):" -f $MinGB
$rows | Where-Object { $current.Contains($_.Path) -and ($previous[$_.Path] -eq $null -or $_.GB - ($previous[$_.Path] / 1GB) -ge $MinGB) } |
    ForEach-Object { "  + {0,7:N2} GB  {1}" -f $_.GB, $_.Path }

"=== files >= 1 GB (top 15):"
foreach ($root in $Roots) {
    Get-ChildItem -LiteralPath $root -Recurse -File -ErrorAction SilentlyContinue |
        Where-Object { $_.Length -ge 1GB } | Sort-Object Length -Descending | Select-Object -First 15 |
        ForEach-Object { "  {0,7:N2} GB  {1}  {2}" -f ($_.Length / 1GB), $_.LastWriteTime.ToString('MM-dd'), $_.FullName }
}

$drives = Get-PSDrive C, D | ForEach-Object { "{0}: {1:N0} GB free" -f $_.Name, ($_.Free / 1GB) }
"=== drives: " + ($drives -join " | ")

$deletable = $rows | Where-Object {
    $p = $_.Path
    $isOld = $_.AgeDays -ge $MaxAgeDays
    $isCache = $cacheDirs | Where-Object { $p -like "$_*" }
    $isData = ($deletePatterns | Where-Object { $p -match $_ }) -and -not ($keepMarkers | Where-Object { $p -match "\\$_\\" })
    $isOld -and ($isCache -or $isData)
}
"=== delete candidates (age >= {0} d, never models/runs/pack):" -f $MaxAgeDays
$deletable | ForEach-Object { "  - {0,7:N2} GB  {1}" -f $_.GB, $_.Path }

if ($Clean) {
    foreach ($d in $deletable) {
        $active = (Get-ChildItem -LiteralPath $d.Path -Recurse -File -ErrorAction SilentlyContinue |
                   Where-Object { $_.LastWriteTime -gt (Get-Date).AddHours(-$KeepActiveHours) } | Select-Object -First 1)
        if ($active) { "  skip (active): $($d.Path)"; continue }
        Remove-Item -LiteralPath $d.Path -Recurse -Force -ErrorAction SilentlyContinue
        "  deleted: $($d.Path)"
        $current.Remove($d.Path)
    }
}

$obj = [ordered]@{}
foreach ($k in $current.Keys) { $obj[$k] = [int64]$current[$k] }
$obj | ConvertTo-Json | Set-Content $Snapshot -Encoding UTF8
"snapshot: $Snapshot ($($obj.Count) dirs)"

