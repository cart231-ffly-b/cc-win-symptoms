$d = Join-Path $env:TEMP ('cc-trap-' + (Get-Date -Format 'yyyyMMddHHmmss')); New-Item -ItemType Directory $d -Force | Out-Null
$v = ((& claude --version 2>$null) | Out-String).Trim() -replace '^([0-9]+\.[0-9]+\.[0-9]+).*$', '$1'
if ($v -notmatch '^[0-9]+\.[0-9]+\.[0-9]+$') {
  'CANNOT CHECK (claude --version did not answer: check that Claude Code is installed)'
} elseif ([version]$v -lt [version]'2.1.139') {
  "CANNOT CHECK (Claude Code $v is older than 2.1.139, the version that added args)"
} else {
$cmd = (@('@echo off', 'more > nul', 'echo x> "%~dp0called.txt"', 'exit /b 2') -join "`r`n")
[IO.File]::WriteAllText("$d\deny.cmd", $cmd + "`r`n")
$p = ($d -replace '\\', '/') + '/deny.cmd'
$hook = @{ shell = '{"type":"command","command":"\"' + $p + '\""}'; exec = '{"type":"command","command":"' + $p + '","args":[]}' }
$called = @{}; $ec = @{}
foreach ($k in @('shell', 'exec')) {
  $w = Join-Path $d $k; New-Item -ItemType Directory $w -Force | Out-Null
  [IO.File]::WriteAllText("$w\s.json", '{"hooks":{"PreToolUse":[{"matcher":"*","hooks":[HOOK]}]}}'.Replace('HOOK', $hook[$k]))
  Push-Location $w
  'Use the Write tool once to create the file written.txt with the content hi. Do not retry if it is blocked.' | claude -p --settings s.json --permission-mode acceptEdits | Out-Null
  $ec[$k] = $LASTEXITCODE
  Pop-Location
  $called[$k] = Test-Path "$d\called.txt"
  Remove-Item "$d\called.txt" -ErrorAction SilentlyContinue
}
$ws = Test-Path "$d\shell\written.txt"; $we = Test-Path "$d\exec\written.txt"
"Claude Code $v, same deny.cmd: no args -> hook called=$($called['shell']), written=$ws; with args -> hook called=$($called['exec']), written=$we; claude -p exit codes $($ec['shell']), $($ec['exec'])"
if ($ec['shell'] -ne 0 -or $ec['exec'] -ne 0) { 'CANNOT CHECK (claude -p failed: check your login and network)' }
elseif ((-not $called['shell']) -or $ws) { 'CANNOT CHECK (the hook without args did not block: check Git for Windows, disableAllHooks or your settings)' }
elseif ($we -and -not $called['exec']) { 'REPRODUCED' }
elseif ($called['exec'] -and -not $we) { 'NOT REPRODUCED' }
else { 'CANNOT CHECK (unexpected result with args: check your settings)' }
}
