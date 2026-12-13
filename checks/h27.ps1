$d = Join-Path $env:TEMP ('cc-trap-' + (Get-Date -Format 'yyyyMMddHHmmss')); New-Item -ItemType Directory $d -Force | Out-Null
$v = ((& claude --version 2>$null) | Out-String).Trim() -replace '^([0-9]+\.[0-9]+\.[0-9]+).*$', '$1'
if ($v -notmatch '^[0-9]+\.[0-9]+\.[0-9]+$') { 'CANNOT CHECK (claude --version did not answer: check that Claude Code is installed)' } else {
$keep = $env:CLAUDE_CODE_USE_POWERSHELL_TOOL; $env:CLAUDE_CODE_USE_POWERSHELL_TOOL = $null
$rules = [ordered]@{ 'deny' = '{"permissions":{"deny":["Bash(git push *)"]}}'; 'deny-ask' = '{"permissions":{"deny":["Bash(git push *)"],"ask":["PowerShell(Remove-Item *)"]}}' }
$bash = @{}; $ps = @{}; $ec = @{}
foreach ($k in $rules.Keys) {
  $w = Join-Path $d $k; New-Item -ItemType Directory $w -Force | Out-Null
  [IO.File]::WriteAllText("$w\s.json", $rules[$k])
  Push-Location $w
  $out = 'Reply with the single word ok.' | claude -p --setting-sources 'project,local' --settings s.json --output-format stream-json --verbose | Out-String
  $ec[$k] = $LASTEXITCODE
  Pop-Location
  $m = [regex]::Match($out, '"subtype":"init".*?"tools":\[([^\]]*)\]')
  $bash[$k] = if ($m.Success) { $m.Groups[1].Value -match '"Bash"' } else { $null }
  $ps[$k] = if ($m.Success) { $m.Groups[1].Value -match '"PowerShell"' } else { $null }
}
$env:CLAUDE_CODE_USE_POWERSHELL_TOOL = $keep
"Claude Code $v, tools at start: deny Bash(git push *) -> Bash=$($bash['deny']) PowerShell=$($ps['deny']); same + ask PowerShell(Remove-Item *) -> Bash=$($bash['deny-ask']) PowerShell=$($ps['deny-ask']); claude -p exit codes $($ec['deny']), $($ec['deny-ask'])"
if ($ec['deny'] -ne 0 -or $ec['deny-ask'] -ne 0) { 'CANNOT CHECK (claude -p failed: check your login and network)' }
elseif ($null -eq $ps['deny'] -or $null -eq $ps['deny-ask']) { 'CANNOT CHECK (no tool list in the claude -p output: run the check again)' }
elseif (-not $bash['deny']) { 'CANNOT CHECK (no Bash tool: this check needs Git for Windows)' }
elseif (-not $ps['deny-ask']) { 'CANNOT CHECK (the PowerShell tool is off even with a PowerShell rule: check CLAUDE_CODE_USE_POWERSHELL_TOOL in your managed settings)' }
elseif (-not $ps['deny']) { 'REPRODUCED' }
else { 'NOT REPRODUCED' }
}
