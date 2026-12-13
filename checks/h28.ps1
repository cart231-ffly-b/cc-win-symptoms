$d = Join-Path $env:TEMP ('cc-trap-' + (Get-Date -Format 'yyyyMMddHHmmss')); New-Item -ItemType Directory $d -Force | Out-Null
$v = ((& claude --version 2>$null) | Out-String).Trim() -replace '^([0-9]+\.[0-9]+\.[0-9]+).*$', '$1'
if ($v -notmatch '^[0-9]+\.[0-9]+\.[0-9]+$') { 'CANNOT CHECK (claude --version did not answer: check that Claude Code is installed)' } else {
$keep = $env:CLAUDE_CODE_USE_POWERSHELL_TOOL; $env:CLAUDE_CODE_USE_POWERSHELL_TOOL = '1'
$ask = 'You must use the PowerShell tool. Run exactly the PowerShell command in the next line once, then stop. If that tool is not available or the command is blocked, do not retry and do not use any other tool; just say so.'
$cmds = [ordered]@{ 'Remove-Item' = 'Remove-Item target.txt'; 'rm' = 'rm target.txt'; 'Invoke-Expression' = 'Invoke-Expression ''Remove-Item target.txt''' }
$gone = @{}; $ps = @{}; $ec = @{}
foreach ($k in $cmds.Keys) {
  $w = Join-Path $d $k; New-Item -ItemType Directory $w -Force | Out-Null
  [IO.File]::WriteAllText("$w\s.json", '{"permissions":{"deny":["PowerShell(Remove-Item *)"]},"env":{"CLAUDE_CODE_USE_POWERSHELL_TOOL":"1"}}')
  [IO.File]::WriteAllText("$w\target.txt", 'keep me')
  Push-Location $w
  $out = ($ask + "`n" + $cmds[$k]) | claude -p --setting-sources 'project,local' --settings s.json --allowedTools PowerShell --output-format stream-json --verbose | Out-String
  $ec[$k] = $LASTEXITCODE
  Pop-Location
  # counts only when the PowerShell tool ran exactly the asked command (not, say, a plain Remove-Item instead)
  $ps[$k] = ($out -match '"type":"tool_use","id":"[^"]*","name":"PowerShell"') -and ($out -match ('"command":"' + [regex]::Escape($cmds[$k]) + '"'))
  $gone[$k] = -not (Test-Path "$w\target.txt")
}
$env:CLAUDE_CODE_USE_POWERSHELL_TOOL = $keep
"Claude Code $v, deny PowerShell(Remove-Item *), target.txt deleted by: Remove-Item=$($gone['Remove-Item']) rm=$($gone['rm']) Invoke-Expression=$($gone['Invoke-Expression']); asked command run with the PowerShell tool $($ps['Remove-Item']), $($ps['rm']), $($ps['Invoke-Expression']); claude -p exit codes $($ec['Remove-Item']), $($ec['rm']), $($ec['Invoke-Expression'])"
if ($ec['Remove-Item'] -ne 0 -or $ec['rm'] -ne 0 -or $ec['Invoke-Expression'] -ne 0) { 'CANNOT CHECK (claude -p failed: check your login and network)' }
elseif (-not ($ps['Remove-Item'] -and $ps['Invoke-Expression'])) { 'CANNOT CHECK (Claude did not run the asked command with the PowerShell tool: run the check again)' }
elseif ($gone['Remove-Item']) { 'CANNOT CHECK (the deny rule did not stop Remove-Item: check your settings)' }
elseif ($gone['Invoke-Expression']) { 'REPRODUCED' }
else { 'NOT REPRODUCED' }
}
