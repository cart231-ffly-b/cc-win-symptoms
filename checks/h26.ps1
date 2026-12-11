$d = Join-Path $env:TEMP ('cc-trap-' + (Get-Date -Format 'yyyyMMddHHmmss')); New-Item -ItemType Directory $d -Force | Out-Null
$v = ((& claude --version 2>$null) | Out-String).Trim() -replace '^([0-9]+\.[0-9]+\.[0-9]+).*$', '$1'
if ($v -notmatch '^[0-9]+\.[0-9]+\.[0-9]+$') {
  'CANNOT CHECK (claude --version did not answer: check that Claude Code is installed)'
} else {
$cmd = (@('@echo off', 'more > nul', 'echo x> "%~dp0called.txt"', 'exit /b 2') -join "`r`n")
[IO.File]::WriteAllText("$d\deny.cmd", $cmd + "`r`n")
$hook = '{"type":"command","command":"\"' + (($d -replace '\\', '/') + '/deny.cmd') + '\""}'
$called = @{}; $written = @{}; $ec = @{}; $ps = @{}
foreach ($k in @('Bash', 'Bash|PowerShell')) {
  $w = Join-Path $d ($k -replace '\|', '-'); New-Item -ItemType Directory $w -Force | Out-Null
  [IO.File]::WriteAllText("$w\s.json", '{"env":{"CLAUDE_CODE_USE_POWERSHELL_TOOL":"1"},"hooks":{"PreToolUse":[{"matcher":"MATCH","hooks":[HOOK]}]}}'.Replace('MATCH', $k).Replace('HOOK', $hook))
  Push-Location $w
  $out = "You must use the PowerShell tool (not Bash). Run exactly the PowerShell command in the next line once, then stop. Do not retry if it is blocked.`nSet-Content -Path written.txt -Value hi" | claude -p --settings s.json --allowedTools PowerShell --output-format stream-json --verbose | Out-String
  $ec[$k] = $LASTEXITCODE
  $ps[$k] = $out -match '"type":"tool_use","id":"[^"]*","name":"PowerShell"'
  Pop-Location
  $called[$k] = Test-Path "$d\called.txt"
  Remove-Item "$d\called.txt" -ErrorAction SilentlyContinue
  $written[$k] = Test-Path "$w\written.txt"
}
"Claude Code $v, same deny hook, PowerShell tool: matcher Bash -> hook called=$($called['Bash']), written=$($written['Bash']); matcher Bash|PowerShell -> hook called=$($called['Bash|PowerShell']), written=$($written['Bash|PowerShell']); claude -p exit codes $($ec['Bash']), $($ec['Bash|PowerShell']); PowerShell tool used $($ps['Bash']), $($ps['Bash|PowerShell'])"
if ($ec['Bash'] -ne 0 -or $ec['Bash|PowerShell'] -ne 0) { 'CANNOT CHECK (claude -p failed: check your login and network)' }
elseif (-not ($ps['Bash'] -and $ps['Bash|PowerShell'])) { 'CANNOT CHECK (Claude did not use the PowerShell tool: run the check again)' }
elseif ((-not $called['Bash|PowerShell']) -or $written['Bash|PowerShell']) { 'CANNOT CHECK (the hook with matcher Bash|PowerShell did not block: check Git for Windows, disableAllHooks or your settings)' }
elseif ($written['Bash'] -and -not $called['Bash']) { 'REPRODUCED' }
elseif ($called['Bash'] -and -not $written['Bash']) { 'NOT REPRODUCED' }
else { 'CANNOT CHECK (unexpected result with matcher Bash: check your settings)' }
}
