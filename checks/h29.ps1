$d = Join-Path $env:TEMP ('cc-trap-' + (Get-Date -Format 'yyyyMMddHHmmss')); New-Item -ItemType Directory $d -Force | Out-Null
$v = ((& claude --version 2>$null) | Out-String).Trim() -replace '^([0-9]+\.[0-9]+\.[0-9]+).*$', '$1'
if ($v -notmatch '^[0-9]+\.[0-9]+\.[0-9]+$') { 'CANNOT CHECK (claude --version did not answer: check that Claude Code is installed)' } elseif (-not (Get-Command git -ErrorAction SilentlyContinue)) { 'CANNOT CHECK (git not found: this check uses git hash-object)' } else {
$bom = '277c16148ebf58c48a93cd08dbf6fe5bd9be42f0'; $plain = '06d4b2cdfcc249c0479eed7c9b75792d805246bd'
Push-Location $d
$ask = "Use the PowerShell tool exactly once to run this command, with nothing added or changed, then stop: 'abc' | git hash-object --stdin"
$out = $ask | claude -p --setting-sources 'project,local' --allowedTools PowerShell --output-format stream-json --verbose | Out-String
$ec = $LASTEXITCODE
Pop-Location
$ps = ($out -match '"type":"tool_use","id":"[^"]*","name":"PowerShell"') -and $out.Contains('"command":"''abc'' | git hash-object --stdin"')
"Claude Code $v, 'abc' piped to git hash-object in the PowerShell tool: with BOM=$($out.Contains($bom)) without BOM=$($out.Contains($plain)) asked command run with the PowerShell tool=$ps exit=$ec"
if ($ec -ne 0) { 'CANNOT CHECK (claude -p failed: check your login and network)' }
elseif (-not $ps) { 'CANNOT CHECK (Claude did not run the asked command with the PowerShell tool: check that it is on, see h27)' }
elseif ($out.Contains($bom)) { 'REPRODUCED' }
elseif ($out.Contains($plain)) { 'NOT REPRODUCED' }
else { 'CANNOT CHECK (no hash in the output: run the check again)' }
}
