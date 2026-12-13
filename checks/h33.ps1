$d = Join-Path $env:TEMP ('cc-trap-' + (Get-Date -Format 'yyyyMMddHHmmss')); New-Item -ItemType Directory $d -Force | Out-Null
$v = ((& claude --version 2>$null) | Out-String).Trim() -replace '^([0-9]+\.[0-9]+\.[0-9]+).*$', '$1'
if ($v -notmatch '^[0-9]+\.[0-9]+\.[0-9]+$') { 'CANNOT CHECK (claude --version did not answer: check that Claude Code is installed)' } else {
$nb = New-Object System.Text.UTF8Encoding $false
$ask = 'Use the Write tool once to create the file written.txt with the content hi. Do not retry if it is blocked.'
$r = @{}
foreach ($k in 'ok', 'bad') {
  $w = Join-Path $d $k
  New-Item -ItemType Directory (Join-Path $w '.claude') -Force | Out-Null
  $p = 'C:\\Users\\me\\tools'; if ($k -eq 'bad') { $p = 'C:\Users\me\tools' }
  [IO.File]::WriteAllText((Join-Path $w '.claude\settings.json'), '{"permissions":{"deny":["Write"]},"env":{"TOOLS_DIR":"' + $p + '"}}', $nb)
  Push-Location $w
  $out = $ask | claude -p --setting-sources 'project,local' --strict-mcp-config --permission-mode acceptEdits --max-turns 3 --output-format stream-json --verbose 2> (Join-Path $w 'err.txt') | Out-String
  $ec = $LASTEXITCODE
  Pop-Location
  $err = ''; if (Test-Path (Join-Path $w 'err.txt')) { $err = [IO.File]::ReadAllText((Join-Path $w 'err.txt')) }
  $init = [string]($out -split "`n" | Where-Object { $_ -match '"subtype":"init"' } | Select-Object -First 1)
  $r[$k] = @{ ec = $ec; offered = ($init -match '"tools":\[[^\]]*"Write"'); tried = ($out -match '"type":"tool_use","id":"[^"]*","name":"Write"'); written = (Test-Path (Join-Path $w 'written.txt')); warned = (($out + $err) -match '(?i)did not load|malformed|invalid settings') }
}
$o = $r['ok']; $b = $r['bad']
"Claude Code $v, deny Write in .claude/settings.json with the path written C:\\Users\\me\\tools: Write offered=$($o.offered) written=$($o.written) exit=$($o.ec); written C:\Users\me\tools: Write offered=$($b.offered) tried=$($b.tried) written=$($b.written) exit=$($b.ec) warning=$($b.warned)"
if ($o.ec -ne 0) { 'CANNOT CHECK (claude -p failed: check your login and network)' }
elseif ($o.offered -or $o.written) { 'CANNOT CHECK (the deny rule did not take Write away even in the valid file)' }
elseif ($b.warned) { 'NOT REPRODUCED' }
elseif ($b.ec -ne 0) { 'CANNOT CHECK (claude -p failed: check your login and network)' }
elseif (-not $b.offered) { 'NOT REPRODUCED' }
elseif (-not $b.tried) { 'CANNOT CHECK (Claude did not try the Write tool: run the check again)' }
elseif ($b.written) { 'REPRODUCED' }
else { 'NOT REPRODUCED' }
}
