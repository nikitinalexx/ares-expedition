# Checkpoint snapshot for an unattended run: what is running, what finished, how much disk is left.
# A background shell that sleeps until the mark and then runs this file wakes the agent with a notification,
# which is the only timer mechanism the harness has (there is no sleep tool).
param([string]$Label = "checkpoint", [string]$Next = "")
$now = Get-Date
"=== CHECKPOINT $Label  $($now.ToString('yyyy-MM-dd HH:mm:ss')) ==="
if ($Next) { "next planned stage: $Next" }
"disk: C {0:N1} GB free | D {1:N1} GB free" -f ((Get-PSDrive C).Free / 1GB), ((Get-PSDrive D).Free / 1GB)

"--- java processes:"
$java = Get-CimInstance Win32_Process -Filter "Name='java.exe'"
if ($java) { $java | ForEach-Object { "  pid {0} started {1}" -f $_.ProcessId, $_.CreationDate } } else { "  none" }

"--- python processes:"
$py = Get-CimInstance Win32_Process -Filter "Name='python.exe'"
if ($py) { $py | ForEach-Object { "  pid {0} started {1}" -f $_.ProcessId, $_.CreationDate } } else { "  none" }

"--- newest result files (D:/ares/tmp):"
Get-ChildItem D:/ares/tmp -Filter *.json -ErrorAction SilentlyContinue |
    Sort-Object LastWriteTime -Descending | Select-Object -First 6 |
    ForEach-Object { "  {0}  {1}  {2} KB" -f $_.Name, $_.LastWriteTime.ToString('HH:mm'), [math]::Round($_.Length / 1KB) }

"--- newest value models:"
Get-ChildItem C:/ares/runs/value, D:/ares/runs/value -Directory -ErrorAction SilentlyContinue |
    Sort-Object LastWriteTime -Descending | Select-Object -First 4 |
    ForEach-Object { "  {0}  {1}" -f $_.Name, $_.LastWriteTime.ToString('HH:mm') }

"--- newest corpora (C:/ares/data, D:/ares/data):"
Get-ChildItem C:/ares/data, D:/ares/data -Directory -ErrorAction SilentlyContinue |
    Sort-Object LastWriteTime -Descending | Select-Object -First 4 |
    ForEach-Object { "  {0}  {1}  ({2} chunks)" -f $_.Name, $_.LastWriteTime.ToString('HH:mm'), (Get-ChildItem $_.FullName -Filter *.ares -ErrorAction SilentlyContinue | Measure-Object).Count }

"--- last lines of the newest 3 logs:"
Get-ChildItem D:/ares/tmp -Filter *.log -ErrorAction SilentlyContinue |
    Sort-Object LastWriteTime -Descending | Select-Object -First 3 |
    ForEach-Object { "  [$($_.Name)]"; (Get-Content $_.FullName -Tail 2 -ErrorAction SilentlyContinue) | ForEach-Object { "    " + $_.Substring(0, [Math]::Min(150, $_.Length)) } }
