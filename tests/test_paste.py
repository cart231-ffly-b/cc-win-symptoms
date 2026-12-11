"""A reader pastes the check into a PowerShell window, where it can arrive one line at a time.

The console runs the input as soon as it is a complete statement, so an "else" (or "elseif", "catch",
"finally") that starts its own line outside every brace runs alone, away from its "if" (or "try"):
PowerShell does not know the word, and the check never prints a verdict. Keep "} else {" on one line.
The simulation below adds one line at a time and asks the PowerShell parser whether the input is still
incomplete, which is the test the console uses before it runs what was typed or pasted.
"""
import os
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from traps import TRAPS

CHUNKS = r"""param([string]$Dir)
foreach ($f in (Get-ChildItem -LiteralPath $Dir -Filter '*.ps1' | Sort-Object Name)) {
  $lines = [IO.File]::ReadAllText($f.FullName) -split "`r?`n"
  $buf = @(); $start = 0
  for ($i = 0; $i -lt $lines.Count; $i++) {
    if ($buf.Count -eq 0) { $start = $i + 1 }
    $buf += $lines[$i]
    $tokens = $null; $errors = $null
    [void][System.Management.Automation.Language.Parser]::ParseInput(($buf -join "`n"), [ref]$tokens, [ref]$errors)
    if (@($errors | Where-Object { $_.IncompleteInput }).Count -eq 0) {
      $first = @($buf | Where-Object { $_.Trim() -ne '' })
      if ($first.Count -gt 0 -and $first[0].Trim() -match '^(else|elseif|catch|finally)\b') { "ALONE $($f.BaseName) $start" }
      $buf = @()
    }
  }
  "DONE $($f.BaseName)"
}
"""

SPLIT = "$v = 'x'\nif ($v -eq 'y') { 'first' }\nelse {\n  'second'\n}\n"
JOINED = "$v = 'x'\nif ($v -eq 'y') {\n  'first'\n} else {\n  'second'\n}\n"


def run_chunks(tmp_path, files):
    snippets = tmp_path / "snippets"
    snippets.mkdir()
    for name, text in files.items():
        (snippets / f"{name}.ps1").write_text(text, encoding="ascii")
    script = tmp_path / "chunks.ps1"
    script.write_text(CHUNKS, encoding="ascii")
    proc = subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script), str(snippets)],
                          capture_output=True, text=True, timeout=60, check=True)
    lines = proc.stdout.splitlines()
    assert sorted(l.split()[1] for l in lines if l.startswith("DONE ")) == sorted(files), proc.stdout + proc.stderr
    return [l for l in lines if l.startswith("ALONE ")]


@pytest.mark.skipif(os.name != "nt", reason="requires Windows PowerShell 5.1")
def test_the_simulation_catches_an_else_on_its_own_line(tmp_path):
    assert run_chunks(tmp_path, {"split": SPLIT, "joined": JOINED}) == ["ALONE split 3"]


@pytest.mark.skipif(os.name != "nt", reason="requires Windows PowerShell 5.1")
def test_no_check_has_an_else_that_runs_alone_when_pasted(tmp_path):
    assert run_chunks(tmp_path, {t["id"]: t["check"] for t in TRAPS}) == []
