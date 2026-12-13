$d = Join-Path $env:TEMP ('cc-trap-' + (Get-Date -Format 'yyyyMMddHHmmss')); New-Item -ItemType Directory $d -Force | Out-Null
$v = ((& claude --version 2>$null) | Out-String).Trim() -replace '^([0-9]+\.[0-9]+\.[0-9]+).*$', '$1'
if ($v -notmatch '^[0-9]+\.[0-9]+\.[0-9]+$') { 'CANNOT CHECK (claude --version did not answer: check that Claude Code is installed)' } else {
$cmd = "'APP_MODE=prod', 'APP_PORT=8080' > app.txt"
$ask = 'Use the PowerShell tool exactly once to run the command in the next line, with nothing added or changed, then stop. If that tool is not available, do not use any other tool; just say so.'
Push-Location $d
$out = ($ask + "`n" + $cmd) | claude -p --setting-sources 'project,local' --allowedTools PowerShell --output-format stream-json --verbose | Out-String
$ec = $LASTEXITCODE
Pop-Location
$ran = ($out -match '"type":"tool_use","id":"[^"]*","name":"PowerShell"') -and $out.Contains('"command":"' + $cmd.Replace('"', '\"') + '"')
$f = Join-Path $d 'app.txt'
$head = ''
if (Test-Path $f) { $head = ([IO.File]::ReadAllBytes($f) | Select-Object -First 3 | ForEach-Object { $_.ToString('x2') }) -join '' }
"Claude Code $v, first bytes of app.txt written with > in the PowerShell tool: $head (efbbbf is a BOM); asked command run with the PowerShell tool=$ran exit=$ec"
if ($ec -ne 0) { 'CANNOT CHECK (claude -p failed: check your login and network)' }
elseif (-not $ran) { 'CANNOT CHECK (Claude did not run the asked command with the PowerShell tool: check that it is on, see h27)' }
elseif (-not $head) { 'CANNOT CHECK (app.txt was not written: run the check again)' }
elseif ($head -eq 'efbbbf') { 'REPRODUCED' }
else { 'NOT REPRODUCED' }
}
