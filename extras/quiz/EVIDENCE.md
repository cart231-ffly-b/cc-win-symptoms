# Evidence for every answer

Each answer in the quiz is a result of running Claude Code on the author's PC, not a reading of the docs. This file says where each one comes from.

**Machine:** Windows 11 (10.0.26300), Windows PowerShell 5.1.26100.9818, Git for Windows 2.56.0, Python 3.13.

**Re-check on 2026-12-05:** the author's daily check runs the "30-second check" of each public symptom page against the installed Claude Code. On 2026-12-05 (Claude Code 2.1.337) h01, h02, h05 and h21 still reproduced. Those checks cover questions 1, 3 and 4 without `onFailure`, and question 5 with `onFailure: "block"`. Question 2 and the `onFailure` result in question 4 were tested once, on 2.1.330.

**Git Bash:** every run had Git for Windows installed, so shell-form hooks ran in Git Bash. The hooks reference says that on Windows without Git Bash a failed shell-form `PreToolUse` hook with `onFailure` unset can block instead, so questions 1 and 4 may turn out differently there.

**`onFailure` version:** the hooks reference says of `onFailure` "Requires Claude Code v2.1.295 or later", and the Claude Code changelog lists "Added `onFailure: "block"` for command and HTTP hooks" under 2.1.295 (both read on 2026-12-07). The quiz's "2.1.295 or later" comes from there; the runs themselves used 2.1.330 to 2.1.337.

**Quotes:** `python tools/check_quotes.py` downloads each source and checks that every quote appears word for word, after removing Markdown formatting. Last run: 2026-12-06, all found.

| # | Question | Answer | First tested | Re-checked | Public write-up | Quote from |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Hook times out (3 s), answers after 15 s | Goes through | Claude Code 2.1.330, 2026-11-23 (written twice) | 2.1.337, 2026-12-05 | [h01](https://cart231-ffly-b.github.io/cc-win-symptoms/en/h01.html) | [Hooks reference](https://code.claude.com/docs/en/hooks) |
| 2 | Same, with `onFailure: "block"` | Blocked | 2.1.330, 2026-11-23 | not re-run | [h01](https://cart231-ffly-b.github.io/cc-win-symptoms/en/h01.html) | [Hooks reference](https://code.claude.com/docs/en/hooks) |
| 3 | Backslash path to a `.cmd` (shell form, Git Bash) | Goes through (exit 127 in the debug log). Control: the same `deny.cmd` with a quoted forward-slash path blocked | 2.1.330, 2026-11-24 | 2.1.337, 2026-12-05 | [h05](https://cart231-ffly-b.github.io/cc-win-symptoms/en/h05.html), [issue #109103](https://github.com/anthropics/claude-code/issues/109103) | [Hooks reference, Exec form and shell form](https://code.claude.com/docs/en/hooks) |
| 4 | PowerShell hook called with `-Command` | Goes through (2 becomes 1). Controls: the same script with `-File` blocked; `-Command` plus `onFailure: "block"` blocked | 2.1.330, 2026-11-23 | 2.1.337, 2026-12-05 | [h02](https://cart231-ffly-b.github.io/cc-win-symptoms/en/h02.html) | [about_PowerShell_exe (5.1), -Command section](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_powershell_exe?view=powershell-5.1) |
| 5 | `powershell.exe -File` a missing script, with `onFailure: "block"` | Goes through (exit 0xFFFD0000 counted as success) | 2.1.330, 2026-11-25 | 2.1.337, 2026-12-05 | [h21](https://cart231-ffly-b.github.io/cc-win-symptoms/en/h21.html) | [issue #100891](https://github.com/anthropics/claude-code/issues/100891) (title; open on 2026-12-06) |
| 6 | Exec-form hook whose `python.exe` does not exist, with `onFailure: "block"` | Blocked (`failed; blocking because onFailure is "block"`, `ENOENT ... uv_spawn`) | 2.1.337, 2026-12-05 (one PowerShell tool call; Bash calls not run) | | | [Hooks reference, what counts as a failure](https://code.claude.com/docs/en/hooks) |
| 6 (note) | A `.cmd` in exec form (`"args": []`) | Hook never starts; goes through without `onFailure`, blocked with it (`spawn ... EINVAL`) | 2.1.336, 2026-12-04 | | [Zenn article (Japanese)](https://zenn.dev/kamijo_aoto/articles/claude-code-hook-windows-path-127) | |
| 7 | `Remove-Item -Recurse -Force .\src` | Not in the Recycle Bin | Windows PowerShell 5.1.26100, 2026-12-06 (folder); 2026-12-05 (one file, plus a control file sent to the Recycle Bin on purpose, which did show up) | | | [Remove-Item, PowerShell 5.1](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/remove-item?view=powershell-5.1) does not mention the Recycle Bin (checked by `tools/check_quotes.py` against the 5.1 source) |

## What the code samples change

The settings in the quiz are the tested settings with the folder replaced by `C:/hooks/` or `C:/Users/me/`. Small differences:

- Q1, Q2: the tested `slow-deny.ps1` also wrote a marker file and printed `denied` to stderr before `exit 2`.
- Q3: the tested `deny.cmd` also read its input (`more > nul`) and wrote a marker file.
- Q5 fix: the exit codes of the fix command were measured directly with `powershell.exe` (Windows PowerShell 5.1.26100.9818, exec form, 2026-12-07), not through Claude Code: missing script 1, a script that exits 2 gave 2, a script that exits 0 gave 0, a script that throws gave 1. For comparison, `-Command "& 'deny2.ps1'"` gave 1 and `-File` with a missing script gave 0xFFFD0000. Claude Code reads 2 as a block, and with `onFailure: "block"` other unexpected exit codes block too (changelog 2.1.295: "a hook that can't start, times out, or exits with an unexpected code blocks the action").
- Q5: the tested script path was under `${CLAUDE_PROJECT_DIR}/.claude/hooks/` and the script was never there, and the hook had `"timeout": 30`.
- Q6: the tested `command` was a `python.exe` path that never existed. The quiz says only that the file is not there. Bash calls were not run; the quiz says they are expected to stop because the matcher covers them. The `.exe` rule is from the hooks reference ("On Windows, exec form requires `command` to resolve to a real executable such as a `.exe`"); the `.cmd` result is the 2026-12-04 run in the table.
- Q7: the 2026-12-06 run deleted a folder named `src` holding two text files. Only `Remove-Item` was tested; Git Bash `rm -rf` and `cmd /c rd /s` were not.

All runs used `claude -p` with `--settings` or a project `.claude/settings.json`, except where the table says otherwise.
