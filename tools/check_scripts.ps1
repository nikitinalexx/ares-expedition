# Parses every tool script and prints the syntax errors, if any. Used after editing a loop while it is not running.
$files = Get-ChildItem (Join-Path $PSScriptRoot "*.ps1")
foreach ($file in $files) {
    $errors = $null
    [System.Management.Automation.Language.Parser]::ParseFile($file.FullName, [ref]$null, [ref]$errors) | Out-Null
    if ($errors) {
        "FAIL $($file.Name)"
        $errors | ForEach-Object { "   " + $_.Message }
    }
    else {
        "ok   $($file.Name)"
    }
}
