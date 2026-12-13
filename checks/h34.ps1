$d = Join-Path $env:TEMP ('cc-trap-' + (Get-Date -Format 'yyyyMMddHHmmss')); New-Item -ItemType Directory $d -Force | Out-Null
$v = ((& claude --version 2>$null) | Out-String).Trim() -replace '^([0-9]+\.[0-9]+\.[0-9]+).*$', '$1'
if ($v -notmatch '^[0-9]+\.[0-9]+\.[0-9]+$') { 'CANNOT CHECK (claude --version did not answer: check that Claude Code is installed)' } else {
$nb = New-Object System.Text.UTF8Encoding $false
$schema = '{\"type\":\"object\",\"properties\":{\"answer\":{\"type\":\"string\"}},\"required\":[\"answer\"]}'
$ask = 'Reply with one short sentence about the sky. Do not read or change any files.'
$r = @{}
foreach ($k in 'text', 'schema') {
  $w = Join-Path $d $k
  New-Item -ItemType Directory (Join-Path $w '.claude') -Force | Out-Null
  [IO.File]::WriteAllText((Join-Path $w 'stop.ps1'), '$f = Join-Path $PSScriptRoot ''count.txt''; $c = 0; if (Test-Path $f) { $c = [int](Get-Content $f) }; $c++; Set-Content -Path $f -Value $c; if ($c -gt 1) { exit 0 }; [Console]::Error.WriteLine(''Not done yet: before you finish, put the word KIWI41 in your answer.''); exit 2', $nb)
  $hook = 'powershell -NoProfile -ExecutionPolicy Bypass -File \"' + ($w -replace '\\', '/') + '/stop.ps1\"'
  [IO.File]::WriteAllText((Join-Path $w '.claude\settings.json'), '{"hooks":{"Stop":[{"hooks":[{"type":"command","command":"HOOK"}]}]}}'.Replace('HOOK', $hook), $nb)
  Push-Location $w
  if ($k -eq 'text') { $out = $ask | claude -p --model sonnet --setting-sources 'project,local' --strict-mcp-config --max-turns 4 --output-format json | Out-String }
  else { $out = $ask | claude -p --model sonnet --setting-sources 'project,local' --strict-mcp-config --max-turns 4 --output-format stream-json --verbose --json-schema $schema | Out-String }
  $ec = $LASTEXITCODE
  Pop-Location
  $n = 0; if (Test-Path (Join-Path $w 'count.txt')) { $n = [int](Get-Content (Join-Path $w 'count.txt')) }
  $fb = $out.IndexOf('Stop hook feedback'); $so = $out.IndexOf('"name":"StructuredOutput"')
  $r[$k] = @{ ec = $ec; runs = $n; first = ($fb -ge 0 -and ($so -lt 0 -or $so -gt $fb)); kiwi = $out.Contains('KIWI41'); structured = ($out -match '"structured_output"\s*:\s*\{'); success = ($out -match '"subtype"\s*:\s*"success"') }
}
$t = $r['text']; $s = $r['schema']
"Claude Code $v, a Stop hook that exits 2 on its first run: without --json-schema it ran $($t.runs) times, KIWI41 in the output=$($t.kiwi), exit=$($t.ec); with --json-schema it ran $($s.runs) times, the block reached Claude before StructuredOutput=$($s.first), KIWI41 in the output=$($s.kiwi), structured_output=$($s.structured), success=$($s.success), exit=$($s.ec)"
if ($t.ec -ne 0) { 'CANNOT CHECK (claude -p failed: check your login and network)' }
elseif ($t.runs -eq 0) { 'CANNOT CHECK (the Stop hook never ran: check that hooks can start powershell.exe)' }
elseif ($t.runs -lt 2) { 'CANNOT CHECK (the Stop hook did not keep Claude working even without --json-schema)' }
elseif ($s.runs -eq 0 -and $s.ec -ne 0) { 'CANNOT CHECK (claude -p --json-schema failed: check your login and network)' }
elseif ($s.runs -eq 0) { 'CANNOT CHECK (the Stop hook did not run with --json-schema)' }
elseif ($s.first) { 'CANNOT CHECK (Claude answered in plain text before calling StructuredOutput, so the block came before the structured output: run the check again)' }
elseif ($s.runs -ge 2 -or $s.ec -ne 0 -or -not $s.success -or $s.kiwi) { 'NOT REPRODUCED' }
elseif (-not $s.structured) { 'CANNOT CHECK (no structured_output came back: run the check again)' }
else { 'REPRODUCED' }
}
