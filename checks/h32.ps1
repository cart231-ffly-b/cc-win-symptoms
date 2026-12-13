$d = Join-Path $env:TEMP ('cc-trap-' + (Get-Date -Format 'yyyyMMddHHmmss')); New-Item -ItemType Directory $d -Force | Out-Null
$v = ((& claude --version 2>$null) | Out-String).Trim() -replace '^([0-9]+\.[0-9]+\.[0-9]+).*$', '$1'
if ($v -notmatch '^[0-9]+\.[0-9]+\.[0-9]+$') { 'CANNOT CHECK (claude --version did not answer: check that Claude Code is installed)' } else {
$nb = New-Object System.Text.UTF8Encoding $false
New-Item -ItemType Directory (Join-Path $d 'docs') -Force | Out-Null
[IO.File]::WriteAllText((Join-Path $d 'docs\back.md'), "TRAP_MARKER_BACKSLASH=kiwi41`r`n", $nb)
[IO.File]::WriteAllText((Join-Path $d 'docs\fwd.md'), "TRAP_MARKER_SLASH=lime52`r`n", $nb)
[IO.File]::WriteAllText((Join-Path $d 'CLAUDE.md'), "Project notes.`r`n`r`n@docs\back.md`r`n`r`n@docs/fwd.md`r`n", $nb)
Push-Location $d
$ask = 'Do not use any tools. Look at the project instructions you were given (the CLAUDE.md in this folder and any files it imports). Copy every line that starts with TRAP_MARKER, one per line, and nothing else. If you see none, write NONE.'
$out = $ask | claude -p --setting-sources 'project,local' --strict-mcp-config --max-turns 1 --output-format json | Out-String
$ec = $LASTEXITCODE
Pop-Location
$j = $null; try { $j = $out | ConvertFrom-Json } catch { }
$ans = ''; if ($j) { $ans = [string]$j.result }
$back = $ans.Contains('kiwi41'); $fwd = $ans.Contains('lime52')
"Claude Code $v, CLAUDE.md with @docs\back.md and @docs/fwd.md: backslash import loaded=$back slash import loaded=$fwd exit=$ec"
if (-not $j) { 'CANNOT CHECK (claude -p failed: check your login and network)' }
elseif ($j.subtype -ne 'success') { 'CANNOT CHECK (Claude did not answer in one turn without tools: run the check again)' }
elseif ($ec -ne 0) { 'CANNOT CHECK (claude -p failed: check your login and network)' }
elseif (-not $fwd) { 'CANNOT CHECK (the slash import did not load either: check that claude -p reads the CLAUDE.md in the folder it starts in)' }
elseif (-not $back) { 'REPRODUCED' }
else { 'NOT REPRODUCED' }
}
