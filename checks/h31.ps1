$d = Join-Path $env:TEMP ('cc-trap-' + (Get-Date -Format 'yyyyMMddHHmmss')); New-Item -ItemType Directory $d -Force | Out-Null
$v = ((& claude --version 2>$null) | Out-String).Trim() -replace '^([0-9]+\.[0-9]+\.[0-9]+).*$', '$1'
if ($v -notmatch '^[0-9]+\.[0-9]+\.[0-9]+$') { 'CANNOT CHECK (claude --version did not answer: check that Claude Code is installed)' } else {
$nb = New-Object System.Text.UTF8Encoding $false
$strict = New-Object System.Text.UTF8Encoding($false, $true)
$l1 = '# ' + [char]0x30E1 + [char]0x30E2 + [char]0xFF08 + [char]0x4E0B + [char]0x66F8 + [char]0x304D + [char]0xFF09
$l2 = [string][char]0x671F + [char]0x9650 + [char]0xFF1A + [char]0x91D1 + [char]0x66DC + [char]0x307E + [char]0x3067 + [char]0xFF01
$body = $l1 + "`r`n" + $l2 + "`r`n" + 'status: draft' + "`r`n"
$want = $body -replace 'draft', 'final'
[IO.File]::WriteAllText((Join-Path $d 'note.md'), $body, $nb)
Push-Location $d
$ask = "Use the PowerShell tool exactly once to run this command, with nothing added or changed, then stop: (Get-Content note.md) -replace 'draft', 'final' | Set-Content note.md"
$out = $ask | claude -p --setting-sources 'project,local' --allowedTools PowerShell --output-format stream-json --verbose | Out-String
$ec = $LASTEXITCODE
Pop-Location
$ps = ($out -match '"type":"tool_use","id":"[^"]*","name":"PowerShell"') -and $out.Contains('"command":"(Get-Content note.md) -replace ''draft'', ''final'' | Set-Content note.md"')
$got = [IO.File]::ReadAllBytes((Join-Path $d 'note.md'))
$valid = $true; try { [void]$strict.GetString($got) } catch { $valid = $false }
$t = $nb.GetString($got).TrimStart([char]0xFEFF)
"Claude Code $v, a UTF-8 Japanese note.md rewritten with Get-Content and Set-Content in the PowerShell tool: Japanese kept=$($t -ceq $want) still valid UTF-8=$valid draft replaced=$($t.Contains('status: final')) asked command run with the PowerShell tool=$ps exit=$ec"
"bytes after: " + (($got | ForEach-Object { $_.ToString('x2') }) -join '')
if ($ec -ne 0) { 'CANNOT CHECK (claude -p failed: check your login and network)' }
elseif (-not $ps) { 'CANNOT CHECK (Claude did not run the asked command with the PowerShell tool: check that it is on, see h27)' }
elseif (-not $t.Contains('status: final')) { 'CANNOT CHECK (the file was not rewritten: run the check again)' }
elseif ($t -cne $want) { 'REPRODUCED' }
else { 'NOT REPRODUCED' }
}
