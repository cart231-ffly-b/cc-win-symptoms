#!/usr/bin/env python3
"""agent-win-doctor: a static check of Claude Code, Codex CLI and MCP settings on Windows.

It reads settings files and the hook scripts they point to. It never runs them, never
uses the network, and hides values that look like secrets. Standard library only (Python 3.11+).

    python agent_win_doctor.py [PROJECT_DIR] [--home | --home-dir DIR] [--json] [--fail-on LEVEL] [--lang ja]

Copyright (c) 2026 Kamijo Aoto. MIT License: the full text is LICENSE in the zip and
https://cart231-ffly-b.github.io/cc-win-symptoms/agent-win-doctor/LICENSE.txt
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import textwrap
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10 and older: Codex config.toml is skipped
    tomllib = None

__version__ = "0.4.0"

SYMPTOMS = "https://cart231-ffly-b.github.io/cc-win-symptoms/en/"
QUIZ = "https://cart231-ffly-b.github.io/cc-win-symptoms/quiz/"
CODEX_HOOKS_ARTICLE = "https://zenn.dev/kamijo_aoto/articles/codex-cli-hooks-windows-powershell"
CODEX_MATCHER_SRC = "https://github.com/openai/codex/blob/rust-v0.175.0/codex-rs/hooks/src/engine/matcher.rs"
CODEX_HOOK_NAMES_SRC = "https://github.com/openai/codex/blob/rust-v0.175.0/codex-rs/core/src/tools/hook_names.rs"
IN_JAPANESE = " The write-up is in Japanese."
CLAUDE_HOOKS_DOCS = "https://code.claude.com/docs/en/hooks"
CLAUDE_SETTINGS_DOCS = "https://code.claude.com/docs/en/settings"

# The one line printed at the end of the text report. --no-footer hides it.
FOOTER = "Paid tool by the same author: Airbag, a delete guard for Claude Code on Windows. https://payhip.com/b/gmRG9"
FOOTER_JA = "同じ作者の有料の道具: Airbag（Windows の Claude Code で、消す命令を動く前に止めるフック）。https://payhip.com/b/gmRG9"

# --lang ja links to the Japanese version of a page where one exists.
SYMPTOMS_JA = "https://cart231-ffly-b.github.io/cc-win-symptoms/ja/"
JA_URLS = {
    CLAUDE_HOOKS_DOCS: "https://code.claude.com/docs/ja/hooks",
    CLAUDE_SETTINGS_DOCS: "https://code.claude.com/docs/ja/settings",
    QUIZ: QUIZ + "index.html?lang=ja",
}

LEVELS = ("HIGH", "MEDIUM", "LOW", "INFO")
WEIGHT = {"HIGH": 25, "MEDIUM": 10, "LOW": 3, "INFO": 0}
MAX_COUNTED = 2  # a rule takes points off at most this many times
SCRIPT_LIMIT = 512 * 1024  # hook scripts larger than this are not read


@dataclass(frozen=True)
class Rule:
    id: str
    severity: str
    tool: str
    title: str
    why: str
    fix: str
    proof: str
    url: str = ""


RULES = {r.id: r for r in [
    Rule("AWD001", "LOW", "any", "File could not be read or parsed, so it was not checked",
         "A settings file that does not parse may be ignored or rejected by the tool that reads it.",
         "Fix the problem shown under Found, then run this check again.",
         "-"),
    Rule("AWD100", "INFO", "Claude Code", "No PreToolUse hook: nothing checks commands before they run",
         "Without a PreToolUse hook, what runs is decided only by permission rules and the prompts you answer.",
         "If you let the agent run shell commands unattended, add a PreToolUse hook for Bash and PowerShell "
         "with \"onFailure\": \"block\".",
         "Claude Code hooks reference.", CLAUDE_HOOKS_DOCS),
    Rule("AWD101", "HIGH", "Claude Code", "Hook path with backslashes never starts, and the call goes through",
         "On Windows, Claude Code runs hook commands in Git Bash when Git for Windows is installed. Bash drops "
         "backslashes that are not inside quotes, so the path is wrong, the hook exits 127, and that failure "
         "does not block.",
         "Use forward slashes and wrap the path in quotes: \"command\": \"\\\"C:/Users/me/hooks/deny.cmd\\\"\". "
         "Add \"onFailure\": \"block\" too.",
         "Reproduced on Claude Code 2.1.330 (2026-11-24) and again on 2.1.339 (2026-12-08).",
         SYMPTOMS + "h05.html"),
    Rule("AWD102", "HIGH", "Claude Code", "PowerShell hook runs through -Command: its exit 2 arrives as 1",
         "Windows PowerShell 5.1 turns a script's exit 2 into exit code 1 when the script runs through -Command "
         "(also when no -File is given). Exit 1 is not a block, so a deny from the script is lost.",
         "Call the script with -File: powershell -NoProfile -ExecutionPolicy Bypass -File \"C:/hooks/deny.ps1\". "
         "Add \"onFailure\": \"block\" too.",
         "Reproduced on Claude Code 2.1.304 (2026-10) and again on 2.1.339 (2026-12-08).",
         SYMPTOMS + "h02.html"),
    Rule("AWD103", "MEDIUM", "Claude Code", "PreToolUse hook without \"onFailure\": \"block\"",
         "By default, a hook that times out, crashes or cannot start lets the tool call go ahead. If this hook "
         "is meant to block, every failure is a silent pass.",
         "Add \"onFailure\": \"block\" (Claude Code 2.1.295 or later). Then a hook that cannot run blocks every "
         "call, so run one test call after adding it.",
         "A 15 s hook with a 3 s timeout let the write through; with onFailure: block it was blocked "
         "(re-checked on Claude Code 2.1.339, 2026-12-08).",
         SYMPTOMS + "h01.html"),
    Rule("AWD104", "HIGH", "Claude Code", "Hook with \"args\" points at a .cmd/.bat file and never starts",
         "With \"args\", Claude Code starts the command directly, with no shell. The official hooks reference says "
         "that on Windows this needs a real executable such as a .exe; .cmd and .bat shims (npx, npm, eslint...) "
         "cannot be started that way. Without onFailure: block the call goes through.",
         "Drop \"args\" and put the quoted forward-slash path in \"command\" (shell form). Add "
         "\"onFailure\": \"block\".",
         "Reproduced on Claude Code 2.1.336 (2026-12-04), 2.1.337 (2026-12-06) and 2.1.339 (2026-12-08).",
         SYMPTOMS + "h25.html"),
    Rule("AWD105", "HIGH", "Claude Code", "disableAllHooks is true: no hook runs at all",
         "With disableAllHooks set, every hook is skipped, including the ones that are meant to block, even with "
         "onFailure: block.",
         "Remove the line or set it to false. To skip hooks for one run only, pass it with --settings on the "
         "command line instead of saving it in a file.",
         "A deny hook with onFailure: block was never called and the write went through (Claude Code 2.1.304, "
         "2026-10-20 to 22).", SYMPTOMS + "h03.html"),
    Rule("AWD106", "MEDIUM", "any", "Hook points at a script that does not exist",
         "A hook whose script is missing fails. Without onFailure: block the call goes ahead. A missing .ps1 "
         "passed to -File let writes through even with onFailure: block up to Claude Code 2.1.337.",
         "Fix the path, or remove the hook. Keep \"onFailure\": \"block\" on hooks that are meant to block.",
         "Missing .ps1: passed on Claude Code 2.1.330 and 2.1.337, blocked with onFailure: block on 2.1.339 "
         "(2026-12-08); without onFailure it still passed.", SYMPTOMS + "h21.html"),
    Rule("AWD107", "LOW", "Claude Code", "PreToolUse hooks live only in the project settings",
         "Hooks in the project's .claude/settings.json did not run when Claude Code was started in a subfolder "
         "of the repo.",
         "Put hooks that must always run in your user settings (~/.claude/settings.json), or always start "
         "Claude Code at the repo root.",
         "Reproduced on Claude Code 2.1.330 (2026-11-25).", SYMPTOMS + "h17.html"),
    Rule("AWD108", "HIGH", "Claude Code", "PowerShell hook starts with a quoted path and no &",
         "With \"shell\": \"powershell\", a quoted path on its own is a string, not a command: PowerShell prints "
         "it and exits 0, so the hook allows everything (even with onFailure: block). A quoted path followed by "
         "more words is a syntax error, which passes unless onFailure is block.",
         "Put & before the quoted path: \"command\": \"& 'C:/hooks/deny.ps1'\", or call powershell.exe -File.",
         "PowerShell language rule. Measured with codex-cli 0.161.0 and 0.174.0-alpha.17, which run hooks the "
         "same way (2026-12-06); not measured in Claude Code." + IN_JAPANESE, CODEX_HOOKS_ARTICLE),
    Rule("AWD109", "MEDIUM", "any", "PowerShell hook reads stdin as text without $ErrorActionPreference = 'Stop'",
         "[Console]::In decodes the hook's JSON with the console code page. With a non-ASCII folder name the "
         "JSON can fail to parse, Windows PowerShell keeps going, and the script exits 0: the call is allowed, "
         "even with onFailure: block.",
         "Start the script with $ErrorActionPreference = 'Stop' and read stdin as bytes: "
         "[Console]::OpenStandardInput() copied to a MemoryStream, decoded with [Text.Encoding]::UTF8.",
         "Measured with Codex CLI 0.174.0-alpha.17 in a Japanese-named folder (2026-12-07). The script acts "
         "the same whichever tool starts it; not run under Claude Code." + IN_JAPANESE, CODEX_HOOKS_ARTICLE),
    Rule("AWD110", "MEDIUM", "any", "Python hook reads stdin as text (cp932 on Japanese Windows)",
         "Unless UTF-8 mode is on, Python on Windows reads piped stdin with the ANSI code page (cp932 on a "
         "Japanese PC, cp1252 on many others), while the hook input is UTF-8. A non-ASCII folder name can make "
         "json.load fail, and a failed hook does not block by default.",
         "Read bytes and decode UTF-8: json.loads(sys.stdin.buffer.read().decode('utf-8')). Add "
         "\"onFailure\": \"block\".",
         "Claude Code 2.1.310 let a write through in a Japanese-named folder (2026-10-24); Codex CLI too "
         "(2026-12-06).", SYMPTOMS + "h04.html"),
    Rule("AWD111", "HIGH", "Claude Code", "PreToolUse matcher selects Bash but not PowerShell",
         "On Windows the PowerShell tool is on by default for claude.ai and Console accounts, and Claude then "
         "treats PowerShell as the primary shell and routes shell commands through it. A PreToolUse matcher that "
         "selects Bash (which also covers Monitor commands) but not PowerShell, with no other group in the file "
         "for PowerShell, never runs for those commands, and nothing says so. It does not apply when the "
         "PowerShell tool is off (CLAUDE_CODE_USE_POWERSHELL_TOOL=0).",
         "Match both: \"matcher\": \"Bash|PowerShell\" (add Write|Edit if the hook also checks file writes), and "
         "make the script read PowerShell commands too (Remove-Item -Recurse, not only rm -rf).",
         "Reproduced on Claude Code 2.1.345 (2026-12-11): with the matcher Bash, a write through the PowerShell "
         "tool never called the hook; asked six times to delete a file with a shell command, Claude did it "
         "every time and the Bash hook never ran.", SYMPTOMS + "h26.html"),
    Rule("AWD112", "HIGH", "Claude Code", "PreToolUse matcher names a tool but never selects it",
         "Claude Code reads a matcher made only of letters, digits, _, -, spaces, commas and | as a list of exact, "
         "case-sensitive tool names (spaces and commas between names are fine here, unlike Codex CLI), and "
         "anything else as a JavaScript regular expression. So bash or Powershell never selects Bash or "
         "PowerShell, and Bash\\|PowerShell (copied from a Markdown table, where | is written \\|) looks for one "
         "tool named Bash|PowerShell. The hook never runs for the tool it names, and nothing says so.",
         "Write the tool names as Claude Code spells them, joined by | or ,: \"matcher\": \"Bash|PowerShell\". "
         "Copy it from a JSON file, not from a Markdown table.",
         "Measured with Claude Code 2.1.345 (2026-12-11): with Bash\\|PowerShell and with bash|powershell the "
         "hook ran for neither tool; with Bash|Powershell it did not run for the PowerShell tool; with (?i)bash it did not run for Bash; "
         "Bash | PowerShell and Bash, PowerShell blocked, as the hooks documentation (Matcher patterns) says.",
         CLAUDE_HOOKS_DOCS),
    Rule("AWD121", "HIGH", "any", "Downloads code and runs it",
         "The command pipes a download into a shell (curl | sh, iwr | iex). Whatever the server returns runs "
         "on your PC each time, without review.",
         "Download once, read it, pin it by version or hash, and run the local copy.",
         "-"),
    Rule("AWD122", "MEDIUM", "any", "Hook or status line runs a destructive command",
         "Hooks and the status line run without asking. In our tests on Windows, folders deleted with "
         "Remove-Item -Recurse -Force, Git Bash rm -rf and rd /s /q did not go to the Recycle Bin.",
         "Move destructive steps out of hooks, or limit them to a fixed folder and test them on a copy.",
         "Recycle Bin tests on Windows 11 (2026-12-05, 12-06 and 12-08).", QUIZ),
    Rule("AWD201", "HIGH", "Claude Code", "Allow rule lets every shell command run without asking",
         "An allow rule for the whole Bash or PowerShell tool means any command, including deletes and "
         "git push --force, runs with no prompt.",
         "Allow only the commands you need, for example \"Bash(npm test:*)\".",
         "Claude Code settings reference.", CLAUDE_SETTINGS_DOCS),
    Rule("AWD202", "HIGH", "Claude Code", "Allow rule pre-approves a destructive command",
         "The rule lets this command run with no prompt, so a wrong path or branch is not caught before it "
         "runs. In our tests on Windows, deleted folders did not go to the Recycle Bin.",
         "Remove the rule, or move it to \"ask\".",
         "Recycle Bin tests on Windows 11 (2026-12-05, 12-06 and 12-08).", QUIZ),
    Rule("AWD203", "HIGH", "Claude Code", "defaultMode is bypassPermissions",
         "Every new session starts with permission prompts turned off. The official settings page says this "
         "value does not take effect from project or local settings, only from user or managed settings.",
         "Remove it and pass --permission-mode for the one session that needs it.",
         "Claude Code settings reference.", CLAUDE_SETTINGS_DOCS),
    Rule("AWD204", "MEDIUM", "Claude Code", "enableAllProjectMcpServers is true",
         "The official settings page: \"Approve every server in project .mcp.json files without a prompt\". "
         "A repo you clone can then start its own MCP servers on your PC.",
         "Remove it and approve servers one by one, or list them in enabledMcpjsonServers.",
         "Claude Code settings reference.", CLAUDE_SETTINGS_DOCS),
    Rule("AWD301", "MEDIUM", "MCP", "MCP server runs a package without a pinned version",
         "npx/uvx without an exact version run whatever version the registry resolves when the server starts. "
         "A new or hijacked release runs on your PC without you noticing (and -y skips the install prompt).",
         "Pin an exact version: \"args\": [\"-y\", \"some-server@1.4.2\"] (uvx: some-server==1.4.2).",
         "-"),
    Rule("AWD302", "HIGH", "any", "Secret written in plain text in a settings file",
         "The value looks like a token or password. Project files such as .mcp.json are meant to be committed, "
         "so the secret leaks with the repo. The value is not shown here.",
         "Revoke or rotate the secret, then reference an environment variable instead: \"${MY_TOKEN}\".",
         "-"),
    Rule("AWD303", "MEDIUM", "MCP", "Remote MCP server over plain http://",
         "Requests and any token in the headers travel unencrypted.",
         "Use https://, or keep http:// only for localhost.",
         "-"),
    Rule("AWD401", "HIGH", "Codex CLI", "hooks.json starts with a UTF-8 BOM: Codex ignores every hook in it",
         "Codex reads the BOM as a JSON error (\"expected value at line 1 column 1\"), skips the whole file, and "
         "still exits 0. Windows PowerShell 5.1 Set-Content -Encoding UTF8 and Out-File add this BOM.",
         "Save hooks.json as UTF-8 without BOM, for example [IO.File]::WriteAllText(\"$PWD\\.codex\\hooks.json\", $json).",
         "Measured with codex-cli 0.161.0 and 0.174.0-alpha.17 (2026-12-06)." + IN_JAPANESE, CODEX_HOOKS_ARTICLE),
    Rule("AWD402", "HIGH", "Codex CLI", "Codex hook is only a quoted path: PowerShell prints it and allows the call",
         "On Windows, Codex runs hook commands in PowerShell. A quoted path on its own is a string, so the hook "
         "exits 0 without starting anything, even with onFailure: block.",
         "Start with &: \"command\": \"& \\\"C:/hooks/block.cmd\\\"\", or name the program: py -3 \"C:/hooks/block.py\".",
         "Measured with codex-cli 0.161.0 and 0.174.0-alpha.17 (2026-12-06)." + IN_JAPANESE, CODEX_HOOKS_ARTICLE),
    Rule("AWD403", "HIGH", "Codex CLI", "Codex hook starts with a quoted program path and no &",
         "In PowerShell, \"C:/.../python.exe\" \"C:/.../block.py\" is two strings in a row: a syntax error, exit 1. "
         "Without onFailure: block the call goes through; with it, every call is blocked and the hook never runs.",
         "Put & first: & \"C:/.../python.exe\" \"C:/.../block.py\".",
         "Measured with codex-cli 0.161.0 and 0.174.0-alpha.17 (2026-12-06)." + IN_JAPANESE, CODEX_HOOKS_ARTICLE),
    Rule("AWD404", "MEDIUM", "Codex CLI", "Codex hook ends with ; exit $LASTEXITCODE",
         "If the program never starts (wrong path, execution policy), $LASTEXITCODE is empty and the hook exits "
         "0, so even onFailure: block lets the call through. From 0.174.0, Codex itself passes exit 2 "
         "through, so the line is not needed.",
         "Upgrade to Codex 0.174.0 or later and drop the ; exit $LASTEXITCODE.",
         "Measured with codex-cli 0.174.0-alpha.17 (2026-12-06), whose hook runner source matches the 0.174.0 "
         "release (openai/codex PR #64013); the 0.174.0 release itself was not run." + IN_JAPANESE, CODEX_HOOKS_ARTICLE),
    Rule("AWD405", "MEDIUM", "Codex CLI", "Codex PreToolUse hook without \"onFailure\": \"block\"",
         "By default a failed hook lets the command run. Codex 0.173.0 added onFailure (0.161.0 ignored it).",
         "Add \"onFailure\": \"block\" and run one test command after adding it.",
         "Measured with codex-cli 0.174.0-alpha.17 (2026-12-06)." + IN_JAPANESE, CODEX_HOOKS_ARTICLE),
    Rule("AWD406", "HIGH", "Codex CLI", "Codex runs with approval_policy = \"never\" and danger-full-access",
         "Commands run with no approval prompt and no sandbox.",
         "Use sandbox_mode = \"workspace-write\", or keep approval_policy = \"on-request\".",
         "Codex configuration reference.", "https://developers.openai.com/codex/config-reference"),
    Rule("AWD407", "HIGH", "Codex CLI", "Codex PreToolUse matcher never selects shell commands",
         "The matcher names a shell (Bash, shell or PowerShell) but does not select Bash. Codex reads a matcher "
         "made only of letters, digits, _ and | as a list of exact, case-sensitive tool names, and anything else "
         "as a regular expression. Shell commands reach hooks as Bash, PowerShell ones too. So PowerShell, bash "
         "and shell select no shell command; spaces or commas become part of the names (Bash | apply_patch); and "
         "Bash\\|apply_patch (the backslash makes | a plain character) selects no tool at all. The hook never "
         "runs for shell commands and nothing says so.",
         "Write the tool names exactly, joined by a plain | with no spaces: \"matcher\": \"Bash|apply_patch\". Copy "
         "it from a JSON file, not from a Markdown table, where | is often written \\|.",
         "Measured with codex-cli 0.174.0-alpha.17 (2026-12-10): commands run in PowerShell arrived as Bash, and "
         "with the matcher Bash\\|apply_patch the hook never ran. The other forms (other names, letter case, "
         "spaces, commas, two backslashes) follow from the matcher rules in the source, which are the same in "
         "0.174.0-alpha.17, 0.174.0 and 0.175.0 (codex-rs/hooks/src/engine/matcher.rs); those forms and the "
         "releases themselves were not run.", CODEX_MATCHER_SRC),
    Rule("AWD408", "MEDIUM", "Codex CLI", "Codex hook that guards secret files does not see file edits",
         "The hook looks for secret files (its command or script names .env, keys or .ssh), but its matcher "
         "selects shell commands only. Codex passes file edits to hooks as apply_patch, so an edit of .env "
         "never reaches the hook.",
         "Add apply_patch: \"matcher\": \"Bash|apply_patch\" (Codex also selects apply_patch by the names Write "
         "and Edit). The script then gets the patch text in tool_input.command: check the file names on its "
         "*** Add File:, *** Update File:, *** Delete File: and *** Move to: lines.",
         "Measured with codex-cli 0.174.0-alpha.17 (2026-12-10): with the matcher Bash, an apply_patch edit of "
         ".env never reached the hook and the file changed; with Bash|apply_patch, and with Bash|Write|Edit, the "
         "hook ran and blocked it. The tool names are the same in the source of 0.174.0-alpha.17, 0.174.0 and "
         "0.175.0 (codex-rs/core/src/tools/hook_names.rs); the releases themselves were not run.",
         CODEX_HOOK_NAMES_SRC),
]}

# --lang ja: the same rules in Japanese (title, why, fix, proof). The wording follows the Japanese symptom
# pages. Versions and dates must match the English text; a test compares them.
JA_RULES = {
    "AWD001": ("設定ファイルを読めない・解釈できないので、確かめていない",
               "解釈できない設定ファイルは、それを読む道具に無視されるか、はねられることがある。",
               "「見つけた値」に出た問題を直してから、もう一度確かめる。",
               "-"),
    "AWD100": ("PreToolUse のフックが無い: 実行の前に命令を確かめる物が無い",
               "PreToolUse のフックが無いと、何が動くかは、許可の決まりと、あなたが答える確認だけで決まる。",
               'エージェントにシェルの命令を無人で任せるなら、Bash と PowerShell 用の PreToolUse のフックを '
               '"onFailure": "block" 付きで入れる。',
               "Claude Code のフックの説明書。"),
    "AWD101": ("フックのパスが \\ 区切りで、フックが起動せず、呼び出しが通る",
               "Windows で Git for Windows が入っていると、Claude Code はフックのコマンドを Git Bash で動かす。"
               "Bash は引用符の外の \\ を消すので、パスが変わり、フックは終了コード 127 で終わる。この失敗では止まらない。",
               'パスは / 区切りで書き、全体を " で囲む（JSON の中では \\"）: "command": "\\"C:/Users/me/hooks/deny.cmd\\""。'
               '"onFailure": "block" も付ける。',
               "Claude Code 2.1.330 で再現し（2026-11-24）、2.1.339 でも再現した（2026-12-08）。"),
    "AWD102": ("PowerShell のフックを -Command で動かしている: exit 2 が 1 になって届く",
               "Windows PowerShell 5.1 は、-Command で動かしたスクリプト（-File が無いときも同じ）の exit 2 を、"
               "終了コード 1 に変える。1 では止まらないので、スクリプトの拒否が消える。",
               'スクリプトは -File で呼ぶ: powershell -NoProfile -ExecutionPolicy Bypass -File "C:/hooks/deny.ps1"。'
               '"onFailure": "block" も付ける。',
               "Claude Code 2.1.304 で再現し（2026-10）、2.1.339 でも再現した（2026-12-08）。"),
    "AWD103": ('PreToolUse のフックに "onFailure": "block" が無い',
               "既定では、フックが時間切れになる・落ちる・起動できないと、呼び出しはそのまま進む。"
               "止めるためのフックなら、失敗するたびに黙って通る。",
               '"onFailure": "block" を付ける（Claude Code 2.1.295 以降）。付けると、動かないフックはすべての呼び出しを'
               "止めるので、付けたあとに1回試す。",
               "15 秒かかるフックに 3 秒の時間制限を付けると書き込みが通り、onFailure: block を付けると止まった"
               "（Claude Code 2.1.339 で確かめ直した。2026-12-08）。"),
    "AWD104": ('"args" 付きのフックが .cmd/.bat を指していて、起動しない',
               '"args" があると、Claude Code はシェルを通さずにコマンドを直接起動する。公式のフックの説明書によると、'
               "Windows ではこの形に .exe のような本物の実行ファイルが要り、.cmd や .bat（npx・npm・eslint など）は"
               "この形では起動できない。onFailure: block が無いと、呼び出しは通る。",
               '"args" を外し、" で囲んだ / 区切りのパスを "command" に書く（シェルを通す形）。'
               '"onFailure": "block" を付ける。',
               "Claude Code 2.1.336（2026-12-04）、2.1.337（2026-12-06）、2.1.339（2026-12-08）で再現した。"),
    "AWD105": ("disableAllHooks が true: フックが1つも動かない",
               "disableAllHooks が true だと、止めるためのフックも含めて、すべてのフックが飛ばされる。"
               "onFailure: block を付けていても同じ。",
               "その行を消すか、false にする。1回だけフックを外して動かしたいなら、ファイルに書かずに、"
               "コマンドの --settings で渡す。",
               "onFailure: block 付きの拒否のフックが一度も呼ばれず、書き込みが通った"
               "（Claude Code 2.1.304、2026-10-20 から 22）。"),
    "AWD106": ("フックが指すスクリプトが無い",
               "スクリプトが無いフックは失敗する。onFailure: block が無いと、呼び出しは進む。-File に渡した .ps1 が"
               "無いときは、Claude Code 2.1.337 まで、onFailure: block を付けていても書き込みが通った。",
               'パスを直すか、フックを外す。止めるためのフックには "onFailure": "block" を付けたままにする。',
               ".ps1 が無いとき: Claude Code 2.1.330 と 2.1.337 では通り、2.1.339 では onFailure: block で止まった"
               "（2026-12-08）。onFailure が無いと、2.1.339 でも通った。"),
    "AWD107": ("PreToolUse のフックがプロジェクトの設定にしか無い",
               "プロジェクトの .claude/settings.json のフックは、リポジトリのサブフォルダで Claude Code を起動したときに"
               "動かなかった。",
               "必ず動かしたいフックはユーザーの設定（~/.claude/settings.json）に入れるか、Claude Code をいつも"
               "リポジトリの直下で起動する。",
               "Claude Code 2.1.330 で再現した（2026-11-25）。"),
    "AWD108": ("PowerShell のフックが引用符で囲んだパスで始まり、& が無い",
               '"shell": "powershell" のとき、引用符で囲んだパスだけの行は命令ではなく文字列になる。PowerShell はそれを'
               "表示して 0 で終わるので、フックはすべてを通す（onFailure: block を付けていても）。囲んだパスの後ろに"
               "言葉が続くと構文エラーになり、onFailure が block でなければ通る。",
               "囲んだパスの前に & を付ける: \"command\": \"& 'C:/hooks/deny.ps1'\"。または powershell.exe -File で呼ぶ。",
               "PowerShell の言語の決まり。フックを同じ形で動かす codex-cli 0.161.0 と 0.174.0-alpha.17 で測った"
               "（2026-12-06）。Claude Code では測っていない。"),
    "AWD109": ("PowerShell のフックが標準入力を文字として読み、$ErrorActionPreference = 'Stop' が無い",
               "[Console]::In は、フックの JSON をコンソールのコードページで解く。名前に ASCII 以外の文字（日本語など）が"
               "あるフォルダでは JSON の解釈に失敗することがあり、Windows PowerShell はそのまま先へ進んで、スクリプトは"
               " 0 で終わる。onFailure: block を付けていても、呼び出しは通る。",
               "スクリプトの最初に $ErrorActionPreference = 'Stop' を書き、標準入力はバイト列で読む: "
               "[Console]::OpenStandardInput() を MemoryStream に写し、[Text.Encoding]::UTF8 で解く。",
               "日本語の名前のフォルダで、Codex CLI 0.174.0-alpha.17 を使って測った（2026-12-07）。スクリプトの動きは、"
               "どの道具が起動しても同じ。Claude Code の下では動かしていない。"),
    "AWD110": ("Python のフックが標準入力を文字として読む（日本語の Windows では cp932）",
               "UTF-8 モードでなければ、Windows の Python はパイプの標準入力を ANSI コードページ（日本語の PC では cp932、"
               "ほかの多くでは cp1252）で読む。一方、フックへの入力は UTF-8。名前に日本語などがあるフォルダでは"
               " json.load が失敗することがあり、失敗したフックは既定では止めない。",
               "バイト列で読んで UTF-8 で解く: json.loads(sys.stdin.buffer.read().decode('utf-8'))。"
               '"onFailure": "block" を付ける。',
               "Claude Code 2.1.310 は、日本語の名前のフォルダで書き込みを通した（2026-10-24）。Codex CLI でも同じ"
               "（2026-12-06）。"),
    "AWD111": ("Claude Code の PreToolUse の matcher が、Bash に当たり、PowerShell に当たらない",
               "Windows では、PowerShell ツールが claude.ai と Console のアカウントで既定で有効になり、Claude は"
               " PowerShell を主なシェルとして使って、シェルの命令をそちらに回す。Bash に当たる（Monitor の命令にも"
               "当たる）のに PowerShell に当たらない PreToolUse の matcher は、同じファイルに PowerShell の組が無ければ、"
               "その命令では一度も動かず、何も知らせない。PowerShell ツールを切っている（CLAUDE_CODE_USE_POWERSHELL_TOOL=0）"
               "ときは当てはまらない。",
               '両方に当てる: "matcher": "Bash|PowerShell"（ファイルの書き込みも見るなら Write|Edit も足す）。'
               "スクリプトも PowerShell の命令を読めるようにする（rm -rf だけでなく Remove-Item -Recurse も）。",
               "Claude Code 2.1.345 で再現した（2026-12-11）。matcher が Bash だと、PowerShell ツールでの書き込みで"
               "フックは呼ばれなかった。シェルの命令でファイルを消すよう6回頼むと、6回とも消え、Bash のフックは"
               "一度も動かなかった。"),
    "AWD112": ("Claude Code の PreToolUse の matcher に道具の名前を書いたのに、その道具に当たらない",
               "Claude Code は、英数字・_・-・空白・,・| だけでできた matcher を道具の名前の並び（大文字と小文字を"
               "区別する完全一致）として読み、それ以外の文字が入った matcher を JavaScript の正規表現として読む"
               "（名前の間の空白と , は Claude Code では使える。Codex CLI とは違う）。そのため bash や Powershell は"
               " Bash・PowerShell に当たらない。Bash\\|PowerShell（Markdown の表では | が \\| と書かれる）は、"
               "Bash|PowerShell という名前の道具を1つ探す。書いた道具ではフックが一度も動かず、何も知らせない。",
               '道具の名前を Claude Code の綴りのとおりに書き、| か , でつなぐ: "matcher": "Bash|PowerShell"。'
               "Markdown の表からではなく、JSON のファイルから写す。",
               "Claude Code 2.1.345 で測った（2026-12-11）。Bash\\|PowerShell と bash|powershell では、フックは"
               "どちらの道具でも動かなかった。Bash|Powershell では、PowerShell ツールで動かなかった。"
               "(?i)bash では、Bash で動かなかった。"
               "Bash | PowerShell と Bash, PowerShell は、hooks の説明書（Matcher patterns）のとおり止めた。"),
    "AWD121": ("ダウンロードしたコードをそのまま実行している",
               "ダウンロードした中身を、そのままシェルに流している（curl | sh、iwr | iex）。サーバーが返した物が、毎回、"
               "読まれないまま PC で動く。",
               "一度ダウンロードして中身を読み、版かハッシュで固定し、手元の写しを動かす。",
               "-"),
    "AWD122": ("フックかステータスラインが、取り消せない命令（消す、git push --force など）を動かす",
               "フックとステータスラインは、聞かずに動く。作者の Windows での試験では、Remove-Item -Recurse -Force、"
               "Git Bash の rm -rf、rd /s /q で消したフォルダは、ごみ箱に入らなかった。",
               "取り消せない手順はフックの外に出すか、決まったフォルダに限り、写しで試す。",
               "Windows 11 でのごみ箱の試験（2026-12-05、12-06、12-08）。"),
    "AWD201": ("許可の決まりが、シェルの命令をすべて確認なしで動かす",
               "Bash か PowerShell の道具全体を許可すると、消す命令や git push --force も含めて、どんな命令も"
               "確認なしで動く。",
               '要る命令だけを許可する。例: "Bash(npm test:*)"。',
               "Claude Code の設定の説明書。"),
    "AWD202": ("許可の決まりが、取り消せない命令（消す、git push --force など）を前もって許している",
               "この決まりがあると、この命令は確認なしで動くので、パスやブランチの間違いに、動く前に気づけない。"
               "作者の Windows での試験では、消したフォルダはごみ箱に入らなかった。",
               'その決まりを外すか、"ask" に移す。',
               "Windows 11 でのごみ箱の試験（2026-12-05、12-06、12-08）。"),
    "AWD203": ("defaultMode が bypassPermissions",
               "新しい会話は、毎回、許可の確認がオフの状態で始まる。公式の設定の説明書によると、この値はプロジェクトと"
               "ローカルの設定からは効かず、ユーザーか管理者の設定からだけ効く。",
               "消して、要る1回だけ --permission-mode で渡す。",
               "Claude Code の設定の説明書。"),
    "AWD204": ("enableAllProjectMcpServers が true",
               "公式の設定の説明書によると、プロジェクトの .mcp.json にあるサーバーを、確認なしですべて承認する設定。"
               "取ってきたリポジトリが、自分の MCP サーバーをあなたの PC で起動できる。",
               "消して、サーバーを1つずつ承認するか、enabledMcpjsonServers に並べる。",
               "Claude Code の設定の説明書。"),
    "AWD301": ("MCP サーバーが、版を固定しないパッケージを動かしている",
               "正確な版を指定しない npx/uvx は、サーバーが起動するたびに、そのときレジストリが返す版を動かす。新しい版や"
               "乗っ取られた版が、気づかないうちに PC で動く（-y はインストールの確認も飛ばす）。",
               '版を固定する: "args": ["-y", "some-server@1.4.2"]（uvx なら some-server==1.4.2）。',
               "-"),
    "AWD302": ("設定ファイルに秘密の値がそのまま書いてある",
               "値がトークンかパスワードに見える。.mcp.json のようなプロジェクトのファイルは commit される物なので、"
               "リポジトリと一緒に漏れる。値はここには出さない。",
               'その秘密を無効にするか取り替えてから、環境変数を参照する形にする: "${MY_TOKEN}"。',
               "-"),
    "AWD303": ("離れた MCP サーバーと http:// で話している",
               "やり取りも、ヘッダーのトークンも、暗号化されずに流れる。",
               "https:// にするか、http:// は localhost だけにする。",
               "-"),
    "AWD401": ("hooks.json の先頭に UTF-8 の BOM がある: Codex が中のフックをすべて無視する",
               'Codex は BOM を JSON の誤り（"expected value at line 1 column 1"）として読み、ファイルごと飛ばし、'
               "それでも 0 で終わる。Windows PowerShell 5.1 の Set-Content -Encoding UTF8 と Out-File は、この BOM を付ける。",
               'hooks.json を BOM なしの UTF-8 で保存する。例: [IO.File]::WriteAllText("$PWD\\.codex\\hooks.json", $json)。',
               "codex-cli 0.161.0 と 0.174.0-alpha.17 で測った（2026-12-06）。"),
    "AWD402": ("Codex のフックが引用符で囲んだパスだけ: PowerShell が表示して、呼び出しを通す",
               "Windows の Codex は、フックのコマンドを PowerShell で動かす。囲んだパスだけの行は文字列なので、"
               "フックは何も起動せずに 0 で終わる。onFailure: block を付けていても同じ。",
               '& で始める: "command": "& \\"C:/hooks/block.cmd\\""。またはプログラムの名前を書く: py -3 "C:/hooks/block.py"。',
               "codex-cli 0.161.0 と 0.174.0-alpha.17 で測った（2026-12-06）。"),
    "AWD403": ("Codex のフックが引用符で囲んだプログラムのパスで始まり、& が無い",
               'PowerShell では "C:/.../python.exe" "C:/.../block.py" は文字列が2つ並んだだけで、構文エラー（終了コード 1）'
               "になる。onFailure: block が無いと呼び出しは通り、あると毎回止まって、フックは一度も動かない。",
               '先頭に & を付ける: & "C:/.../python.exe" "C:/.../block.py"。',
               "codex-cli 0.161.0 と 0.174.0-alpha.17 で測った（2026-12-06）。"),
    "AWD404": ("Codex のフックが ; exit $LASTEXITCODE で終わる",
               "プログラムが起動しないと（パスの間違い、実行ポリシー）、$LASTEXITCODE は空で、フックは 0 で終わる。"
               "onFailure: block を付けていても、呼び出しは通る。0.174.0 からは Codex 自身が exit 2 をそのまま渡すので、"
               "この行は要らない。",
               "Codex を 0.174.0 以降に上げて、; exit $LASTEXITCODE を外す。",
               "codex-cli 0.174.0-alpha.17 で測った（2026-12-06）。この版のフックを動かす部分のソースは、0.174.0 の"
               "リリースと同じ（openai/codex PR #64013）。0.174.0 のリリースそのものは動かしていない。"),
    "AWD405": ('Codex の PreToolUse のフックに "onFailure": "block" が無い',
               "既定では、フックが失敗しても、命令はそのまま動く。onFailure は Codex 0.173.0 で入った（0.161.0 は無視した）。",
               '"onFailure": "block" を付け、付けたあとに命令を1回試す。',
               "codex-cli 0.174.0-alpha.17 で測った（2026-12-06）。"),
    "AWD406": ('Codex が approval_policy = "never" と danger-full-access で動く',
               "命令が、承認の確認も、サンドボックスも無しで動く。",
               'sandbox_mode = "workspace-write" にするか、approval_policy = "on-request" のままにする。',
               "Codex の設定の説明書。"),
    "AWD407": ("Codex の PreToolUse の matcher が、命令に一度も当たらない",
               "matcher にシェルの名前（Bash・shell・PowerShell）が書いてあるのに、Bash に当たらない。Codex は、"
               "英数字・_・| だけでできた matcher を道具の名前の並び（大文字と小文字を区別する完全一致）として読み、"
               "それ以外の文字が入った matcher を正規表現として読む。命令は、PowerShell で動く物も Bash という名前で"
               "フックに届く。そのため PowerShell・bash・shell と書くと命令に当たらない。空白や , は名前の一部になる"
               "（Bash | apply_patch）。Bash\\|apply_patch と書くと（\\ で | がただの文字になり）どの道具にも当たらない。"
               "命令ではフックが一度も動かず、何も知らせない。",
               '道具の名前を正しく書き、空白を入れずに、ただの | でつなぐ: "matcher": "Bash|apply_patch"。Markdown の'
               "表からではなく、JSON のファイルから写す（表の中では | が \\| と書かれていることが多い）。",
               "codex-cli 0.174.0-alpha.17 で測った（2026-12-10）。PowerShell で動いた命令も Bash として届き、"
               "matcher が Bash\\|apply_patch だとフックは一度も動かなかった。ほかの形（別の名前・大文字と小文字・"
               "空白・,・\\ が2つ）は、ソースの matcher の決まりからの話で、試していない。決まりは 0.174.0-alpha.17・"
               "0.174.0・0.175.0 のソース（codex-rs/hooks/src/engine/matcher.rs）で同じ。リリースの版そのものは動かしていない。"),
    "AWD408": ("秘匿ファイルを守る Codex のフックに、ファイルの書き換えが届かない",
               "フックは秘匿ファイルを見張っている（命令かスクリプトに .env・鍵・.ssh の名前がある）のに、matcher が"
               "命令だけを選んでいる。Codex はファイルの書き換えを apply_patch という名前でフックに渡すので、.env の"
               "書き換えはフックに届かない。",
               'apply_patch を足す: "matcher": "Bash|apply_patch"（Codex は Write・Edit という名前でも apply_patch を'
               "選ぶ）。スクリプトには tool_input.command にパッチの文が届くので、*** Add File:・*** Update File:・"
               "*** Delete File:・*** Move to: の行のファイル名を見る。",
               "codex-cli 0.174.0-alpha.17 で測った（2026-12-10）。matcher が Bash だけだと、apply_patch での .env の"
               "書き換えはフックに届かず、ファイルが変わった。Bash|apply_patch と Bash|Write|Edit では、フックが動いて"
               "止めた。道具の名前は、0.174.0-alpha.17・0.174.0・0.175.0 のソース"
               "（codex-rs/core/src/tools/hook_names.rs）で同じ。リリースの版そのものは動かしていない。"),
}

# Notes attached to single findings, in Japanese.
JA_NOTES = {
    "onFailure: block is set, so every call is blocked instead": "onFailure: block があるので、通る代わりに毎回止まる",
    "onFailure: block is set, so every call is blocked and the hook never runs":
        "onFailure: block があるので、毎回止まり、フックは一度も動かない",
    "onFailure: block is set, so it still blocks, but Claude gets a hook error instead of your reason":
        "onFailure: block があるので止まりはするが、Claude に届くのは、あなたの理由ではなくフックのエラー",
    "ignored in project and local settings (per the docs)": "プロジェクトとローカルの設定では効かない（説明書による）",
    "user settings were not checked (use --home)": "ユーザーの設定は確かめていない（--home を付ける）",
    "the backslash makes | a plain character, so this matcher selects no tool":
        "\\ で | がただの文字になり、この matcher はどの道具にも当たらない",
    "Codex sends shell commands as Bash, also on Windows": "Codex は命令を、Windows でも Bash という名前で送る",
    "a backslash puts this matcher on the regular-expression path, where \\| is a plain | character":
        "\\ があるので正規表現として読まれ、\\| はただの | の文字になる",
    "tool names are case-sensitive: Bash, PowerShell, Write, Edit, Read":
        "道具の名前は大文字と小文字を区別する（Bash・PowerShell・Write・Edit・Read）",
    "read as a regular expression, this matcher does not match the tool it names":
        "正規表現として読まれ、書いてある道具の名前に当たらない",
    "separate the names with | or , (with spaces only, it is one name)":
        "名前は | か , で区切る（空白だけだと、全体で1つの名前になる）",
    "JavaScript cannot read a flag group like (?i) with no colon, so this matcher selects no tool":
        "JavaScript は (?i) のような : の無い指定を読めないので、この matcher はどの道具にも当たらない",
    "a backslash: Codex reads this matcher as a regular expression, and the backslash keeps it from selecting Bash":
        "\\ があるので Codex はこの matcher を正規表現として読み、\\ のせいで Bash に当たらない",
    "spaces or commas: Codex reads this matcher as a regular expression and keeps them in the names":
        "空白や , があるので Codex はこの matcher を正規表現として読み、それも名前の一部になる",
    "tool names are case-sensitive: write Bash": "道具の名前は大文字と小文字を区別する。Bash と書く",
    "Codex hooks see shell commands under the name Bash": "Codex のフックには、命令は Bash という名前で届く",
    "this matcher does not select Bash, the name Codex gives every shell command":
        "この matcher は、Codex がすべての命令に付ける名前 Bash に当たらない",
}


@dataclass
class Finding:
    rule: str
    file: str
    where: str
    found: str = ""
    severity: str = ""
    note: str = ""

    def __post_init__(self) -> None:
        self.severity = self.severity or RULES[self.rule].severity
        self.found = redact(self.found)  # a quoted command or URL can carry a secret


@dataclass
class Source:
    path: Path
    kind: str  # claude | mcp | codex-config | codex-hooks
    scope: str  # project | local | user
    shown: str = ""


@dataclass
class Scan:
    root: Path
    sources: list[Source] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)


TOOL_NAME = {"claude": "Claude Code", "mcp": "MCP", "codex-config": "Codex CLI", "codex-hooks": "Codex CLI"}


# ---------------------------------------------------------------- command helpers

def shell_words(cmd: str) -> list[tuple[str, bool]]:
    """Split like bash. Each word comes with True when it holds a backslash outside quotes."""
    words, cur, bare_bs, quote, started = [], [], False, None, False
    for i, c in enumerate(cmd):
        if quote == "'":
            if c == "'":
                quote = None
            else:
                cur.append(c)
        elif quote == '"':
            if c == '"':
                quote = None
            else:
                cur.append(c)
        elif c in "'\"":
            quote, started = c, True
        elif c.isspace() or c in ";&|":
            if started:
                words.append(("".join(cur), bare_bs))
            cur, bare_bs, started = [], False, False
        else:
            if c == "\\" and i + 1 < len(cmd) and (cmd[i + 1].isalnum() or cmd[i + 1] in "._-"):
                bare_bs = True
            cur.append(c)
            started = True
    if started:
        words.append(("".join(cur), bare_bs))
    return words


PS_EXE = re.compile(r"(?:^|[\s\"'/\\&(])powershell(?:\.exe)?(?=[\"']?(?:\s|$))", re.I)
PS_FILE = re.compile(r"(?:^|\s)-(?:f|file)(?=\s)", re.I)
PS_EXIT = re.compile(r"(?<![\w.-])exit(?![\w.-])", re.I)  # the keyword, not exit-guard.ps1


def ps_through_command(text: str) -> bool:
    """powershell.exe with no -File (so -Command, said or implied) and no exit of its own."""
    m = PS_EXE.search(text)
    if not m:
        return False
    rest = text[m.end():]
    return not PS_FILE.search(rest) and not PS_EXIT.search(rest)


def quoted_start(cmd: str) -> str | None:
    """'only' when the command is just one quoted string, 'more' when words follow it."""
    s = cmd.strip()
    if not s or s[0] not in "\"'":
        return None
    end = s.find(s[0], 1)
    if end == -1:
        return None
    return "more" if s[end + 1:].strip() else "only"


SCRIPT_RE = re.compile(r"""(?:"([^"]+?\.(?:ps1|py|cmd|bat|sh|js|mjs|cjs))"|'([^']+?\.(?:ps1|py|cmd|bat|sh|js|mjs|cjs))'"""
                       r"""|([^\s"';&|()]+?\.(?:ps1|py|cmd|bat|sh|js|mjs|cjs)))(?=$|[\s"';&|)])""", re.I)
SCRIPT_EXT = re.compile(r"\.(?:ps1|py|cmd|bat|sh|js|mjs|cjs)$", re.I)
PATH_START = re.compile(r"(?<!\S)(?=[A-Za-z]:[\\/]|[\\/~$%]|\.{1,2}[\\/])")
PROJECT_VARS = ("${CLAUDE_PROJECT_DIR}", "$CLAUDE_PROJECT_DIR", "%CLAUDE_PROJECT_DIR%", "$env:CLAUDE_PROJECT_DIR")


def path_candidates(raw: str, quoted: bool) -> list[str]:
    """Ways to read one script mention, most likely first. A quoted string can hold a whole command
    ("& C:/h/g.ps1", "python C:/h/g.py") or a path with spaces ("C:/Users/me/My Hooks/g.py")."""
    s = re.sub(r"^[&.]\s+", "", raw.strip())  # PowerShell call operator
    if not quoted or not re.search(r"\s", s):
        return [s]
    starts = [m.start() for m in PATH_START.finditer(s) if m.start() > 0]
    first = s[starts[-1]:] if starts else s
    return list(dict.fromkeys([first, s, s.split()[-1]]))


def script_mentions(text: str) -> list[list[str]]:
    """Each script a shell-form command mentions, as a list of path candidates."""
    out = []
    for m in SCRIPT_RE.finditer(text):
        quoted = m.group(1) or m.group(2)
        raw = quoted or m.group(3)
        if "://" in raw.split()[-1]:
            continue  # a URL, not a local script
        out.append(path_candidates(raw, bool(quoted)))
    return out


def script_paths(text: str) -> list[str]:
    return [group[0] for group in script_mentions(text)]


def resolve(raw: str, root: Path, home: Path | None) -> Path | None:
    s = raw.strip()
    for var in PROJECT_VARS:
        s = s.replace(var, str(root))
    if s.startswith("~"):
        if home is None:
            return None
        s = str(home) + s[1:]
    if "$" in s or re.search(r"%\w+%", s):
        return None  # depends on a variable we cannot see
    s = s.replace("\\", "/")
    m = re.match(r"^/([A-Za-z])/(.*)$", s)  # Git Bash style /c/Users/...
    if m:
        s = f"{m.group(1)}:/{m.group(2)}"
    p = Path(s)
    if s.startswith("//") and not any(base is not None and p.is_relative_to(base) for base in (root, home)):
        return None  # UNC or device path: even checking that it exists can reach the network
    return p if p.is_absolute() else root / p


def read_script(p: Path) -> str | None:
    try:
        if not p.is_file() or p.stat().st_size > SCRIPT_LIMIT:
            return None
        return p.read_bytes().decode("utf-8", errors="replace")
    except OSError:
        return None


PS_STDIN = re.compile(r"\[(?:System\.)?Console\]::In\b|\$input\b", re.I)
PS_STOP = re.compile(r"\$ErrorActionPreference\s*=\s*['\"]?Stop", re.I)
PY_STDIN = re.compile(r"json\.load\(\s*sys\.stdin\s*\)|sys\.stdin\.read(?:line|lines)?\(|for\s+\w+\s+in\s+sys\.stdin\b")
PY_SAFE = re.compile(r"sys\.stdin\.buffer|stdin\.reconfigure\(\s*encoding|PYTHONUTF8|-X\s*utf8")

DOWNLOAD_RUN = [
    re.compile(r"\b(?:curl|wget)\b[^|;&]*\|\s*(?:sudo\s+)?(?:ba|z)?sh\b", re.I),
    re.compile(r"\b(?:iwr|irm|Invoke-WebRequest|Invoke-RestMethod)\b[^|;]*\|\s*(?:iex|Invoke-Expression)\b", re.I),
    re.compile(r"\b(?:iex|Invoke-Expression)\b[\s(]*(?:New-Object\s+(?:System\.)?Net\.WebClient\)?\.DownloadString|iwr\b|irm\b|"
               r"Invoke-WebRequest|Invoke-RestMethod)", re.I),
]
DESTRUCTIVE = [
    ("rm -rf", re.compile(r"\brm\s+(?:-[A-Za-z]*r[A-Za-z]*f|-[A-Za-z]*f[A-Za-z]*r|-r\s+-f|-f\s+-r|--recursive)")),
    ("Remove-Item -Recurse", re.compile(r"\b(?:Remove-Item|ri|rm|del|rmdir)\b[^;|&\n]*\s-Recurse\b", re.I)),
    ("rd /s", re.compile(r"\b(?:rd|rmdir)\s+/s\b", re.I)),
    ("del /s", re.compile(r"\bdel\s+(?:/[a-z]\s+)*/s\b", re.I)),
    ("git reset --hard", re.compile(r"\bgit\s+reset\s+--hard\b")),
    ("git clean -f", re.compile(r"\bgit\s+clean\s+-[A-Za-z]*f")),
    ("git push --force", re.compile(r"\bgit\s+push\b[^;|&\n]*\s(?:--force|-f)\b")),
]


def clip(text: str, n: int = 140) -> str:
    text = redact(" ".join(str(text).split()))  # before cutting, so no secret is cut in half and kept
    return text if len(text) <= n else text[: n - 3] + "..."


# ---------------------------------------------------------------- secrets

TOKEN_SHAPES = [
    ("GitHub token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})")),
    ("Anthropic API key", re.compile(r"\bsk-ant-[A-Za-z0-9_-]{20,}")),
    ("OpenAI-style API key", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{20,}")),
    ("Slack token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}")),
    ("AWS access key id", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}")),
    ("GitLab token", re.compile(r"\bglpat-[A-Za-z0-9_-]{20,}")),
    ("bearer token", re.compile(r"\bBearer\s+[A-Za-z0-9._~+/=-]{20,}")),
]
SECRET_KEY = re.compile(r"TOKEN|SECRET|PASSWORD|PASSWD|API_?KEY|ACCESS_?KEY|PRIVATE_?KEY|CREDENTIAL|AUTHORIZATION", re.I)
NOT_SECRET_KEY = re.compile(r"(?:FILE|PATH|DIR|URL|URI|HOST|PORT|MODE|TYPE|NAME|ID|ENV_VAR|HEADER)$", re.I)
REFERENCE = re.compile(r"\$\{[^}]+\}|\$env:\w+|%\w+%|^\$\w+$")
PLACEHOLDER = re.compile(r"^(?:<.*>|your[-_ ].*|x{4,}|\*+|changeme|change[-_]me|todo|example.*|\.\.\.|replace[-_ ]?me|dummy.*)$", re.I)
ARG_SECRET = re.compile(r"^--?(?:token|api-?key|key|password|secret|auth)=(.+)$", re.I)


def secret_kind(key: str, value: object) -> str | None:
    if not isinstance(value, str) or not value.strip():
        return None
    for kind, shape in TOKEN_SHAPES:
        m = shape.search(value)
        if m and not REFERENCE.search(m.group(0)):
            return kind
    if REFERENCE.search(value) or PLACEHOLDER.match(value.strip()):
        return None
    if key and SECRET_KEY.search(key) and not NOT_SECRET_KEY.search(key) and len(value.strip()) >= 8:
        return "secret"
    return None


def hidden(key: str, value: str, kind: str) -> str:
    return f"{key} = <hidden: {len(value)} characters, looks like a {kind}>"


NOT_HIDDEN = r"(?!\\?[\"']?<hidden)(?!\\?[\"']?[$%])"  # already hidden, or a variable reference
# A quoted value is hidden whole, quotes included; \"...\" is the quoting inside a quoted command.
VALUE = r"""(?:\\"[^"]*?\\"|"[^"]*"|'[^']*'|[^\s"';&|]+)"""
REDACT = [
    (re.compile(r"(://)[^/\s@:]+:[^/\s@]+@"), r"\1<hidden>@"),  # user:password@ in a URL
    (re.compile(r"([?&](?:token|key|api_key|apikey|access_token|auth|sig|signature|password|secret)=)" + NOT_HIDDEN
                + r"[^&#\s\"']+", re.I), r"\1<hidden>"),
    (re.compile(r"((?<![\w-])--?(?:token|api-?key|key|password|secret|auth)(?:=|\s+))" + NOT_HIDDEN + VALUE, re.I),
     r"\1<hidden>"),
    (re.compile(r"(\b\w*(?:TOKEN|SECRET|PASSWORD|PASSWD|API_?KEY)\w*=)" + NOT_HIDDEN + VALUE, re.I), r"\1<hidden>"),
    (re.compile(r"(Authorization:\s*(?:Bearer\s+|Basic\s+|Token\s+)?)" + NOT_HIDDEN + r"[^\s\"']+", re.I), r"\1<hidden>"),
]


def redact(text: str) -> str:
    """Hide anything secret-looking in text that is about to be shown."""
    for _, shape in TOKEN_SHAPES:
        text = shape.sub("<hidden>", text)
    for pat, repl in REDACT:
        text = pat.sub(repl, text)
    return text


# ---------------------------------------------------------------- checks

def iter_hooks(hooks: object):
    """Yield (event, where, hook) for each hook entry in a Claude/Codex hooks table."""
    if not isinstance(hooks, dict):
        return
    for event, groups in hooks.items():
        if not isinstance(groups, list):
            continue
        for i, group in enumerate(groups):
            if not isinstance(group, dict) or not isinstance(group.get("hooks"), list):
                continue
            for j, hook in enumerate(group["hooks"]):
                if isinstance(hook, dict):
                    yield event, f"hooks.{event}[{i}].hooks[{j}]", hook


def check_scripts(scan: Scan, src: Source, where: str, text: str, home: Path | None,
                  mentions: list[list[str]] | None = None) -> None:
    for group in script_mentions(text) if mentions is None else mentions:
        if resolve(group[0], scan.root, home) is None:
            continue  # the likeliest reading is a variable or a network path: no guessing from its pieces
        paths = [p for p in (resolve(raw, scan.root, home) for raw in group) if p is not None]
        p = next((q for q in paths if q.exists()), None)
        if p is None:
            scan.findings.append(Finding("AWD106", src.shown, where, clip(group[0])))
            continue
        low = p.suffix.lower()
        if low not in (".ps1", ".py"):
            continue  # only these two are read, to see how they take stdin
        body = read_script(p)
        if body is None:
            continue
        if low == ".ps1" and PS_STDIN.search(body) and not PS_STOP.search(body) and "OpenStandardInput" not in body:
            scan.findings.append(Finding("AWD109", src.shown, where, clip(group[0])))
        if low == ".py" and PY_STDIN.search(body) and not PY_SAFE.search(body) and not PY_SAFE.search(text):
            scan.findings.append(Finding("AWD110", src.shown, where, clip(group[0])))


def check_command_text(scan: Scan, src: Source, where: str, text: str) -> None:
    for pat in DOWNLOAD_RUN:
        if pat.search(text):
            scan.findings.append(Finding("AWD121", src.shown, where, clip(text)))
            break
    for name, pat in DESTRUCTIVE:
        if pat.search(text):
            scan.findings.append(Finding("AWD122", src.shown, where, clip(text), note=f"matched: {name}"))
            break


def check_claude_hook(scan: Scan, src: Source, event: str, where: str, hook: dict, home: Path | None) -> None:
    kind = hook.get("type", "command")
    blocks = hook.get("onFailure") == "block"
    gate = event == "PreToolUse"
    if gate and kind in ("command", "http", "mcp_tool") and not blocks:
        scan.findings.append(Finding("AWD103", src.shown, where))
    if kind != "command" or not isinstance(hook.get("command"), str):
        return
    cmd = hook["command"]
    args = hook.get("args")
    exec_form = isinstance(args, list)
    text = cmd + (" " + " ".join(str(a) for a in args) if exec_form else "")
    shell = str(hook.get("shell", "bash")).lower()
    if exec_form:
        name = Path(cmd.replace("\\", "/")).name.lower()
        if name.endswith((".cmd", ".bat")) or name in ("npx", "npm", "pnpm", "yarn", "eslint", "prettier", "tsc", "bunx"):
            scan.findings.append(Finding("AWD104", src.shown, where + ".command", clip(cmd),
                                         severity="MEDIUM" if blocks else "HIGH",
                                         note="onFailure: block is set, so every call is blocked instead" if blocks else ""))
    elif shell == "powershell":
        q = quoted_start(cmd)
        if q == "only" or (q == "more" and not blocks):
            scan.findings.append(Finding("AWD108", src.shown, where + ".command", clip(cmd)))
        elif q == "more":
            scan.findings.append(Finding("AWD108", src.shown, where + ".command", clip(cmd), severity="MEDIUM",
                                         note="onFailure: block is set, so every call is blocked and the hook never runs"))
    else:
        bad = [w for w, bs in shell_words(cmd) if bs]
        if bad:
            scan.findings.append(Finding("AWD101", src.shown, where + ".command", clip(bad[0])))
    if ps_through_command(text):
        if blocks:
            sev, note = "LOW", "onFailure: block is set, so it still blocks, but Claude gets a hook error instead of your reason"
        else:
            sev, note = ("HIGH" if gate else "MEDIUM"), ""
        scan.findings.append(Finding("AWD102", src.shown, where + ".command", clip(text), severity=sev, note=note))
    # With "args" no shell splits the words, so each argument is one whole path, spaces and all.
    mentions = [[str(a)] for a in [cmd, *args]
                if SCRIPT_EXT.search(str(a).strip()) and "://" not in str(a)] if exec_form else None
    check_scripts(scan, src, where + ".command", text, home, mentions)
    check_command_text(scan, src, where + ".command", text)


SHELL_TOOLS = ("bash", "powershell")
DESTRUCTIVE_ALLOW = ("rm", "rmdir", "rd", "del", "erase", "remove-item", "ri", "format", "git reset", "git clean",
                     "git push --force", "git push -f")


def check_allow(scan: Scan, src: Source, rules: object) -> None:
    if not isinstance(rules, list):
        return
    for i, rule in enumerate(rules):
        if not isinstance(rule, str):
            continue
        m = re.fullmatch(r"\s*(\w+)\s*(?:\((.*)\))?\s*", rule)
        if not m or m.group(1).lower() not in SHELL_TOOLS:
            continue
        where = f"permissions.allow[{i}]"
        pat = m.group(2)
        if pat is None or pat.strip() in ("", "*", ":*", "* *"):
            scan.findings.append(Finding("AWD201", src.shown, where, rule))
            continue
        core = pat.strip().rstrip("*").rstrip(":").strip().lower()
        if any(core == d or core.startswith(d + " ") for d in DESTRUCTIVE_ALLOW):
            scan.findings.append(Finding("AWD202", src.shown, where, rule))


def check_env(scan: Scan, src: Source, where: str, env: object) -> None:
    if not isinstance(env, dict):
        return
    for key, value in env.items():
        kind = secret_kind(str(key), value)
        if kind:
            scan.findings.append(Finding("AWD302", src.shown, f"{where}.{key}", hidden(str(key), value, kind),
                                         severity=secret_severity(src)))


def secret_severity(src: Source) -> str:
    committed = src.scope == "project"
    return "HIGH" if committed else "MEDIUM"


# Claude Code matchers (hooks documentation, Matcher patterns): letters, digits, _, -, spaces, commas and | make a
# list of exact, case-sensitive names split on | or , ; anything else is an unanchored JavaScript regex.
CLAUDE_EXACT = re.compile(r"[A-Za-z0-9_\- ,|]+")
CLAUDE_NAMED_TOOLS = ("Bash", "PowerShell", "Write", "Edit", "MultiEdit", "Read", "NotebookEdit")
# (?i) with no colon: Python reads it, JavaScript cannot, and Claude Code 2.1.345 never ran a hook with (?i)bash.
JS_UNREADABLE = re.compile(r"\(\?[aiLmsux]+\)")
# Other syntax Python has and JavaScript lacks; not measured in Claude Code, so these matchers are not judged.
PY_ONLY = re.compile(r"\(\?P[<=>]|\(\?#|\(\?>")


def claude_matcher_selects(pattern: object, name: str) -> bool | None:
    """Whether a Claude Code matcher selects a tool name. None when the pattern is not a string or not a regex Python
    can read."""
    if pattern is None or pattern in ("", "*"):
        return True
    if not isinstance(pattern, str):
        return None
    if CLAUDE_EXACT.fullmatch(pattern):
        return name in [part.strip() for part in re.split(r"[|,]", pattern)]
    if JS_UNREADABLE.search(pattern):
        return False
    if PY_ONLY.search(pattern):
        return None
    try:
        return re.search(pattern, name) is not None
    except re.error:
        return None


def awd112_note(m: str, missed: list[str]) -> str:
    if JS_UNREADABLE.search(m):
        return "JavaScript cannot read a flag group like (?i) with no colon, so this matcher selects no tool"
    if "\\" in m:
        return "a backslash puts this matcher on the regular-expression path, where \\| is a plain | character"
    if CLAUDE_EXACT.fullmatch(m):
        names = [part.strip().lower() for part in re.split(r"[|,]", m)]
        if any(t.lower() in names for t in missed):
            return "tool names are case-sensitive: Bash, PowerShell, Write, Edit, Read"
        return "separate the names with | or , (with spaces only, it is one name)"
    return "read as a regular expression, this matcher does not match the tool it names"


def check_claude_matchers(scan: Scan, src: Source, data: dict) -> None:
    hooks = data.get("hooks")
    groups = hooks.get("PreToolUse") if isinstance(hooks, dict) else None
    if not isinstance(groups, list):
        return
    env = data.get("env") if isinstance(data.get("env"), dict) else {}
    ps_off = str(env.get("CLAUDE_CODE_USE_POWERSHELL_TOOL", "")).strip() == "0"
    bash_only = []
    ps_covered = False
    for i, group in enumerate(groups):
        if not isinstance(group, dict) or not isinstance(group.get("hooks"), list):
            continue
        m = group.get("matcher")
        if claude_matcher_selects(m, "PowerShell"):
            ps_covered = True
        if not isinstance(m, str) or claude_matcher_selects(m, "Bash") is None:
            continue
        where = f"hooks.PreToolUse[{i}].matcher"
        # a negative lookaround names a tool on purpose, to leave it out
        named = [t for t in CLAUDE_NAMED_TOOLS if re.search(rf"\b{t}\b", m, re.I)] if "(?<!" not in m and "(?!" not in m else []
        missed = [t for t in named if not claude_matcher_selects(m, t)]
        if missed:
            scan.findings.append(Finding("AWD112", src.shown, where, clip(m), note=awd112_note(m, missed)))
        elif claude_matcher_selects(m, "Bash") and not claude_matcher_selects(m, "PowerShell"):
            bash_only.append((where, m))
    if not ps_covered and not ps_off:
        for where, m in bash_only:
            scan.findings.append(Finding("AWD111", src.shown, where, clip(m)))


def check_claude(scan: Scan, src: Source, data: dict, home: Path | None) -> bool:
    """Returns True when the file has a PreToolUse hook."""
    if data.get("disableAllHooks") is True:
        scan.findings.append(Finding("AWD105", src.shown, "disableAllHooks", "true"))
    perms = data.get("permissions") if isinstance(data.get("permissions"), dict) else {}
    check_allow(scan, src, perms.get("allow"))
    if perms.get("defaultMode") == "bypassPermissions":
        if src.scope == "user":
            scan.findings.append(Finding("AWD203", src.shown, "permissions.defaultMode", "bypassPermissions"))
        else:
            scan.findings.append(Finding("AWD203", src.shown, "permissions.defaultMode", "bypassPermissions",
                                         severity="INFO", note="ignored in project and local settings (per the docs)"))
    if data.get("enableAllProjectMcpServers") is True:
        scan.findings.append(Finding("AWD204", src.shown, "enableAllProjectMcpServers", "true"))
    check_env(scan, src, "env", data.get("env"))
    status = data.get("statusLine")
    if isinstance(status, dict) and isinstance(status.get("command"), str):
        check_command_text(scan, src, "statusLine.command", status["command"])
    check_claude_matchers(scan, src, data)
    has_gate = False
    for event, where, hook in iter_hooks(data.get("hooks")):
        has_gate = has_gate or event == "PreToolUse"
        check_claude_hook(scan, src, event, where, hook, home)
    if isinstance(data.get("mcpServers"), dict):
        check_mcp_servers(scan, src, "mcpServers", data["mcpServers"])
    return has_gate


RUNNERS = {"npx": "npm", "bunx": "npm", "pnpx": "npm", "uvx": "pypi"}
NPM_VALUE_OPTS = {"--registry", "--cache", "--userconfig", "-c", "--call", "--node-options"}
UV_VALUE_OPTS = {"--with", "--python", "-p", "--index", "--index-url", "--extra-index-url", "--default-index",
                 "--with-requirements", "--constraint", "-c"}


def bare_name(cmd: str) -> str:
    return re.sub(r"\.(?:cmd|exe|bat|ps1)$", "", Path(cmd.replace("\\", "/")).name.lower())


def unpinned_package(command: str, args: list) -> str | None:
    name, argv = bare_name(command), [str(a) for a in args]
    if name == "cmd" and argv[:1] and argv[0].lower() in ("/c", "/k") and len(argv) > 1:
        name, argv = bare_name(argv[1]), argv[2:]
    if name == "pnpm" and argv[:1] == ["dlx"]:
        name, argv = "pnpx", argv[1:]
    if name not in RUNNERS:
        return None
    eco = RUNNERS[name]
    value_opts = UV_VALUE_OPTS if eco == "pypi" else NPM_VALUE_OPTS
    pkg, i = None, 0
    while i < len(argv):
        a = argv[i]
        if (eco == "npm" and a in ("-p", "--package")) or (eco == "pypi" and a == "--from"):
            pkg = argv[i + 1] if i + 1 < len(argv) else None
            break
        if a.startswith(("--package=", "--from=")):
            pkg = a.split("=", 1)[1]
            break
        if a in value_opts:
            i += 2
            continue
        if a.startswith("-"):
            i += 1
            continue
        pkg = a
        break
    if not pkg or is_pinned(pkg, eco):
        return None
    return pkg


def is_pinned(pkg: str, eco: str) -> bool:
    if re.match(r"^(?:\.{0,2}[/\\]|[A-Za-z]:[/\\]|file:|git\+|https?://|github:)", pkg):
        return True  # local path, git or tarball: not a registry version
    if eco == "pypi":
        return "==" in pkg or bool(re.search(r"@\d", pkg))
    body = pkg[1:] if pkg.startswith("@") else pkg
    _, _, ver = body.partition("@")
    return bool(re.fullmatch(r"\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?", ver))


LOCAL_HOSTS = ("localhost", "127.0.0.1", "[::1]", "::1")


def check_mcp_servers(scan: Scan, src: Source, base: str, servers: dict) -> None:
    for name, srv in servers.items():
        if not isinstance(srv, dict):
            continue
        where = f"{base}.{name}"
        cmd = srv.get("command")
        args = srv.get("args") if isinstance(srv.get("args"), list) else []
        if isinstance(cmd, str):
            pkg = unpinned_package(cmd, args)
            if pkg:
                scan.findings.append(Finding("AWD301", src.shown, where, clip(pkg)))
            text = " ".join([cmd, *map(str, args)])
            for pat in DOWNLOAD_RUN:
                if pat.search(text):
                    scan.findings.append(Finding("AWD121", src.shown, where, clip(text)))
                    break
        for k, a in enumerate(args):
            m = ARG_SECRET.match(str(a))
            kind = secret_kind("TOKEN", m.group(1)) if m else secret_kind("", a)
            if kind:
                scan.findings.append(Finding("AWD302", src.shown, f"{where}.args[{k}]",
                                             hidden(f"args[{k}]", str(a), kind), severity=secret_severity(src)))
        check_env(scan, src, where + ".env", srv.get("env"))
        for hk in ("headers", "http_headers"):
            check_env(scan, src, f"{where}.{hk}", srv.get(hk))
        url = srv.get("url")
        if isinstance(url, str):
            m = re.match(r"^http://(?:[^/?#@\s]*@)?([^/:?#@]+|\[[^\]]+\])", url, re.I)  # host, after any user:pass@
            if m and m.group(1).lower() not in LOCAL_HOSTS:
                scan.findings.append(Finding("AWD303", src.shown, where + ".url", clip(re.sub(r"\?.*$", "?...", url))))
            q = re.search(r"[?&](?:token|key|api_key|apikey|access_token)=([^&#]+)", url, re.I)
            if q and secret_kind("TOKEN", q.group(1)):
                scan.findings.append(Finding("AWD302", src.shown, where + ".url",
                                             hidden("url query", q.group(1), "secret"), severity=secret_severity(src)))
            u = re.match(r"^[A-Za-z][A-Za-z0-9+.-]*://[^/@\s:]+:([^/@\s]+)@", url)
            if u and not REFERENCE.search(u.group(1)):
                scan.findings.append(Finding("AWD302", src.shown, where + ".url",
                                             hidden("url password", u.group(1), "password"), severity=secret_severity(src)))


# Codex matches apply_patch by its own name and by the aliases Write and Edit (hook_names.rs, 0.174.0-alpha.17 to 0.175.0).
CODEX_EDIT_NAMES = ("apply_patch", "Write", "Edit")
CODEX_EXACT = re.compile(r"[A-Za-z0-9_|]+")
# A matcher that names a shell was written for shell commands (case ignored; mcp__shell__x or shell_command are not).
SHELL_WORD = re.compile(r"\b(?:bash|shell|powershell|pwsh)\b", re.I)
SECRET_NAMES = re.compile(r"\.env\b|secrets?\.toml|\.credentials|id_rsa|id_ed25519|id_ecdsa|\.ssh\b|\.pem\b|\.pfx\b|\.p12\b",
                          re.I)


def codex_matcher_selects(pattern: object, name: str) -> bool | None:
    """Whether a Codex hook matcher selects a tool name, the way codex-rs/hooks/src/engine/matcher.rs decides
    (0.174.0-alpha.17 to 0.175.0). None when the pattern is not a string or not a regex Python can read."""
    if pattern is None or pattern in ("", "*"):
        return True
    if not isinstance(pattern, str):
        return None
    if CODEX_EXACT.fullmatch(pattern):
        return name in pattern.split("|")
    try:
        return re.search(pattern, name) is not None
    except re.error:
        return None


def guards_secret_files(scan: Scan, group: dict, home: Path | None) -> bool:
    for hook in group["hooks"]:
        if not isinstance(hook, dict) or hook.get("onFailure") != "block":
            continue
        cmd = hook.get("commandWindows") if isinstance(hook.get("commandWindows"), str) else hook.get("command")
        if not isinstance(cmd, str):
            continue
        if SECRET_NAMES.search(cmd):
            return True
        for mention in script_mentions(cmd):
            p = resolve(mention[0], scan.root, home)
            body = read_script(p) if p is not None else None
            if body is not None and SECRET_NAMES.search(body):
                return True
    return False


def awd407_note(m: str, selects_edits: bool) -> str:
    """Why a matcher that names a shell does not select Bash (see codex_matcher_selects)."""
    if "\\" in m:
        if not selects_edits and re.search(r"(?<!\\)\\\|", m):
            return "the backslash makes | a plain character, so this matcher selects no tool"
        return "a backslash: Codex reads this matcher as a regular expression, and the backslash keeps it from selecting Bash"
    if re.search(r"[\s,]", m):
        return "spaces or commas: Codex reads this matcher as a regular expression and keeps them in the names"
    if CODEX_EXACT.fullmatch(m):
        names = [n.lower() for n in m.split("|")]
        if "powershell" in names or "pwsh" in names:
            return "Codex sends shell commands as Bash, also on Windows"
        if "bash" in names:
            return "tool names are case-sensitive: write Bash"
        return "Codex hooks see shell commands under the name Bash"
    return "this matcher does not select Bash, the name Codex gives every shell command"


def check_codex_matchers(scan: Scan, src: Source, hooks: object, home: Path | None) -> None:
    groups = hooks.get("PreToolUse") if isinstance(hooks, dict) else None
    if not isinstance(groups, list):
        return
    for i, group in enumerate(groups):
        if not isinstance(group, dict) or not isinstance(group.get("hooks"), list):
            continue
        m = group.get("matcher")
        bash = codex_matcher_selects(m, "Bash")
        edit = [codex_matcher_selects(m, n) for n in CODEX_EDIT_NAMES]
        if bash is None or None in edit:
            continue
        where = f"hooks.PreToolUse[{i}].matcher"
        if not bash and SHELL_WORD.search(m):
            scan.findings.append(Finding("AWD407", src.shown, where, clip(m), note=awd407_note(m, any(edit))))
        elif bash and not any(edit) and guards_secret_files(scan, group, home):
            scan.findings.append(Finding("AWD408", src.shown, where, clip(str(m))))


def check_codex_hooks(scan: Scan, src: Source, hooks: object, home: Path | None) -> None:
    check_codex_matchers(scan, src, hooks, home)
    for event, where, hook in iter_hooks(hooks):
        blocks = hook.get("onFailure") == "block"
        if event == "PreToolUse" and not blocks:
            scan.findings.append(Finding("AWD405", src.shown, where))
        field_name = "commandWindows" if isinstance(hook.get("commandWindows"), str) else "command"
        cmd = hook.get(field_name)
        if not isinstance(cmd, str):
            continue
        q = quoted_start(cmd)
        if q == "only":
            scan.findings.append(Finding("AWD402", src.shown, f"{where}.{field_name}", clip(cmd)))
        elif q == "more":
            scan.findings.append(Finding("AWD403", src.shown, f"{where}.{field_name}", clip(cmd),
                                         severity="MEDIUM" if blocks else "HIGH",
                                         note="onFailure: block is set, so every call is blocked and the hook never runs" if blocks else ""))
        if re.search(r";\s*exit\s+\$LASTEXITCODE\s*$", cmd, re.I):
            scan.findings.append(Finding("AWD404", src.shown, f"{where}.{field_name}", clip(cmd)))
        check_scripts(scan, src, f"{where}.{field_name}", cmd, home)
        check_command_text(scan, src, f"{where}.{field_name}", cmd)


def check_codex_config(scan: Scan, src: Source, data: dict, home: Path | None) -> None:
    def risky(table: dict, fallback: dict) -> bool:
        approval = table.get("approval_policy", fallback.get("approval_policy"))
        sandbox = table.get("sandbox_mode", fallback.get("sandbox_mode"))
        return approval == "never" and sandbox == "danger-full-access"

    if risky(data, {}):
        scan.findings.append(Finding("AWD406", src.shown, "approval_policy + sandbox_mode", "never + danger-full-access"))
    profiles = data.get("profiles") if isinstance(data.get("profiles"), dict) else {}
    for name, prof in profiles.items():
        if isinstance(prof, dict) and risky(prof, data) and not risky(data, {}):
            scan.findings.append(Finding("AWD406", src.shown, f"profiles.{name}", "never + danger-full-access"))
    if isinstance(data.get("mcp_servers"), dict):
        check_mcp_servers(scan, src, "mcp_servers", data["mcp_servers"])
    check_codex_hooks(scan, src, data.get("hooks"), home)


# ---------------------------------------------------------------- scanning

def find_sources(root: Path, home: Path | None) -> list[Source]:
    places = [
        (root / ".claude" / "settings.json", "claude", "project"),
        (root / ".claude" / "settings.local.json", "claude", "local"),
        (root / ".mcp.json", "mcp", "project"),
        (root / ".codex" / "config.toml", "codex-config", "project"),
        (root / ".codex" / "hooks.json", "codex-hooks", "project"),
    ]
    if home is not None:
        places += [
            (home / ".claude" / "settings.json", "claude", "user"),
            (home / ".codex" / "config.toml", "codex-config", "user"),
            (home / ".codex" / "hooks.json", "codex-hooks", "user"),
        ]
    out, seen = [], set()
    for path, kind, scope in places:
        key = str(path.resolve()).lower()
        if path.is_file() and key not in seen:
            seen.add(key)
            out.append(Source(path, kind, scope, shown_path(path, root, home)))
    return out


def shown_path(path: Path, root: Path, home: Path | None) -> str:
    for base, prefix in ((root, ""), (home, "~/")):
        if base is None:
            continue
        try:
            return prefix + path.resolve().relative_to(base.resolve()).as_posix()
        except ValueError:
            pass
    return str(path)


def read_source(src: Source) -> tuple[bytes | None, str]:
    try:
        return src.path.read_bytes(), ""
    except OSError as exc:  # locked, no permission, a broken link
        return None, clip(f"could not read the file: {exc.strerror or exc}", 120)


def load(src: Source, raw: bytes) -> tuple[object | None, str]:
    if src.kind == "codex-config":
        if tomllib is None:
            return None, "Python 3.11+ is needed to read TOML"
        try:
            return tomllib.loads(raw.decode("utf-8-sig")), ""
        except (UnicodeDecodeError, tomllib.TOMLDecodeError) as exc:
            return None, clip(str(exc), 120)
    try:
        return json.loads(raw.decode("utf-8-sig")), ""
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        return None, clip(str(exc), 120)


def scan_dir(root: Path, home: Path | None = None) -> Scan:
    root = root.resolve()
    home = home.resolve() if home is not None else None  # a relative --home-dir must not follow root
    scan = Scan(root, find_sources(root, home))
    gates = {"project": False, "local": False, "user": False}
    project_gate_file = None
    claude_seen = None  # the first Claude Code settings file, for AWD100
    for src in scan.sources:
        raw, err = read_source(src)
        if raw is None:
            scan.findings.append(Finding("AWD001", src.shown, "(whole file)", err))
            continue
        if src.kind == "codex-hooks" and raw.startswith(b"\xef\xbb\xbf"):
            scan.findings.append(Finding("AWD401", src.shown, "(first bytes)", "EF BB BF"))
            continue  # Codex skips the whole file, so the hooks in it do not matter
        data, err = load(src, raw)
        if err:  # a JSON null parses fine, so the error text decides
            scan.findings.append(Finding("AWD001", src.shown, "(whole file)", err))
            continue
        if not isinstance(data, dict):
            kind = {list: "an array", str: "a string", bool: "true or false", type(None): "null"}.get(type(data), "a number")
            scan.findings.append(Finding("AWD001", src.shown, "(whole file)", f"the top level is {kind}, not an object"))
            continue
        if src.kind == "claude":
            claude_seen = claude_seen or src.shown
            if check_claude(scan, src, data, home):
                gates[src.scope] = True
                if src.scope in ("project", "local") and project_gate_file is None:
                    project_gate_file = src.shown
        elif src.kind == "mcp":
            servers = data.get("mcpServers")
            if isinstance(servers, dict):
                check_mcp_servers(scan, src, "mcpServers", servers)
        elif src.kind == "codex-config":
            check_codex_config(scan, src, data, home)
        elif src.kind == "codex-hooks":
            check_codex_hooks(scan, src, data.get("hooks"), home)
    if project_gate_file and not gates["user"]:
        note = "" if home is not None else "user settings were not checked (use --home)"
        scan.findings.append(Finding("AWD107", project_gate_file, "hooks.PreToolUse", note=note))
    if claude_seen and not any(gates.values()):
        scan.findings.append(Finding("AWD100", claude_seen, "hooks.PreToolUse"))
    scan.findings.sort(key=lambda f: (LEVELS.index(f.severity), f.rule, f.file, f.where))
    return scan


def score(findings: list[Finding]) -> int:
    taken: dict[str, int] = {}
    points = 0
    for f in findings:
        taken[f.rule] = taken.get(f.rule, 0) + 1
        if taken[f.rule] <= MAX_COUNTED:
            points += WEIGHT[f.severity]
    return max(0, 100 - points)


def grade(value: int) -> str:
    return "good" if value >= 90 else "fair" if value >= 70 else "risky" if value >= 40 else "dangerous"


# ---------------------------------------------------------------- output

def as_dict(scan: Scan) -> dict:
    counts = {lvl: sum(1 for f in scan.findings if f.severity == lvl) for lvl in LEVELS}
    value = score(scan.findings) if scan.sources else None
    return {
        "tool": "agent-win-doctor", "version": __version__, "root": str(scan.root),
        "files": [{"path": s.shown, "tool": TOOL_NAME[s.kind], "scope": s.scope} for s in scan.sources],
        "score": value, "grade": grade(value) if value is not None else None, "counts": counts,
        "findings": [{
            "rule": f.rule, "severity": f.severity, "tool": RULES[f.rule].tool, "title": RULES[f.rule].title,
            "file": f.file, "where": f.where, "found": f.found, "note": f.note, "why": RULES[f.rule].why,
            "fix": RULES[f.rule].fix, "proof": RULES[f.rule].proof, "url": RULES[f.rule].url,
        } for f in scan.findings],
    }


def wrap(label: str, text: str) -> list[str]:
    head = f"   {label:<7}"
    return textwrap.wrap(text, width=100, initial_indent=head, subsequent_indent=" " * len(head),
                         break_long_words=False, break_on_hyphens=False) or [head]


def cols(text: str) -> int:
    """Width on a console: Japanese and other wide characters take two columns."""
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in text)


NO_LINE_START = set("。、）」』：")
NO_LINE_END = set("（「『")


def wrap_cols(label: str, text: str, width: int = 100) -> list[str]:
    """wrap() for Japanese: breaks between characters, counts wide characters as two columns."""
    head = "   " + label + " " * max(1, 12 - cols(label))
    indent = " " * cols(head)
    lines, cur, used, fresh = [], head, cols(head), True
    for tok in re.findall(r"[!-~]+|\s+|[^\s!-~]", text):
        if tok.isspace():
            if not fresh:  # keep the spaces as they are: a path can hold two in a row
                cur, used = cur + tok, used + len(tok)
            continue
        if not fresh and used + cols(tok) > width and tok not in NO_LINE_START and cur[-1] not in NO_LINE_END:
            lines.append(cur.rstrip())
            cur, used, fresh = indent, len(indent), True
        cur, used, fresh = cur + tok, used + cols(tok), False
    lines.append(cur.rstrip())
    return lines


TEXT = {
    "en": {
        "intro": "agent-win-doctor {v} - static check of Claude Code, Codex CLI and MCP settings on Windows",
        "nothing": "Nothing was run and nothing was sent. Values that look like secrets are hidden.",
        "folder": "Folder: {root}",
        "none_found": ["No settings found. Looked for .claude/settings.json, .claude/settings.local.json, .mcp.json,",
                       ".codex/config.toml and .codex/hooks.json (add --home to check your user settings too)."],
        "files": "Files:",
        "score": "Score: {score}/100 ({grade})",
        "no_problems": "No problems found by the static rules.",
        "labels": {"file": "File:", "found": "Found:", "note": "Note:", "why": "Why:", "fix": "Fix:", "proof": "Proof:"},
        "reproduce": "To reproduce the hook problems on your own PC, see " + SYMPTOMS,
        "scope": {},
        "grade": {},
        "footer": FOOTER,
    },
    "ja": {
        "intro": "agent-win-doctor {v} - Windows の Claude Code・Codex CLI・MCP の設定を、読むだけで点検する",
        "nothing": "何も実行せず、何も送っていない。秘密らしい値は隠してある。",
        "folder": "フォルダ: {root}",
        "none_found": ["設定が見つからなかった。探したのは .claude/settings.json、.claude/settings.local.json、.mcp.json、",
                       ".codex/config.toml、.codex/hooks.json（ユーザーの設定も見るなら --home を付ける）。"],
        "files": "ファイル:",
        "score": "点数: {score}/100（{grade}）",
        "no_problems": "決まりに当たる問題は見つからなかった。",
        "labels": {"file": "ファイル:", "found": "見つけた値:", "note": "補足:", "why": "理由:", "fix": "直し方:",
                   "proof": "根拠:"},
        "reproduce": "フックの症状を自分の PC で再現するには: " + SYMPTOMS_JA,
        "scope": {"project": "プロジェクト", "local": "ローカル", "user": "ユーザー"},
        "grade": {"good": "良い", "fair": "まずまず", "risky": "危うい", "dangerous": "危険"},
        "footer": FOOTER_JA,
    },
}


def localize(f: dict, lang: str) -> dict:
    """One finding of as_dict() in the given language."""
    if lang != "ja":
        return f
    title, why, fix, proof = JA_RULES[f["rule"]]
    url = f["url"]
    url = SYMPTOMS_JA + url[len(SYMPTOMS):] if url.startswith(SYMPTOMS) else JA_URLS.get(url, url)
    note = f["note"]
    note = "一致: " + note[len("matched: "):] if note.startswith("matched: ") else JA_NOTES.get(note, note)
    return {**f, "title": title, "why": why, "fix": fix, "proof": proof, "url": url, "note": note}


def render(scan: Scan, footer: bool = True, lang: str = "en") -> str:
    t = TEXT[lang]
    fold = wrap_cols if lang == "ja" else wrap
    label = t["labels"]
    d = as_dict(scan)
    lines = [t["intro"].format(v=__version__), t["nothing"], t["folder"].format(root=scan.root)]
    if not scan.sources:
        lines += t["none_found"]
        return "\n".join(lines) + "\n"
    lines.append(t["files"])
    for f in d["files"]:
        lines.append(f"  {f['path']:<34} {f['tool']} ({t['scope'].get(f['scope'], f['scope'])})")
    c = d["counts"]
    lines += ["", t["score"].format(score=d["score"], grade=t["grade"].get(d["grade"], d["grade"]))
              + f"   HIGH {c['HIGH']} | MEDIUM {c['MEDIUM']} | LOW {c['LOW']} | INFO {c['INFO']}"]
    if not scan.findings:
        lines.append(t["no_problems"])
    for n, f in enumerate(localize(f, lang) for f in d["findings"]):
        lines += ["", f"{n + 1}. [{f['severity']}] {f['rule']} {f['title']}"]
        lines += fold(label["file"], f"{f['file']}  >  {f['where']}")
        if f["found"]:
            lines += fold(label["found"], f["found"])
        if f["note"]:
            lines += fold(label["note"], f["note"])
        lines += fold(label["why"], f["why"]) + fold(label["fix"], f["fix"])
        proof = f["proof"] if f["proof"] != "-" else ""
        if proof or f["url"]:
            lines += fold(label["proof"], " ".join(x for x in (proof, f["url"]) if x))
    if any(f["url"].startswith(SYMPTOMS) for f in d["findings"]):
        lines += ["", t["reproduce"]]
    if footer:
        lines += ["--", t["footer"]]
    return "\n".join(lines) + "\n"


def list_rules(lang: str = "en") -> str:
    out = []
    for r in RULES.values():
        title = JA_RULES[r.id][0] if lang == "ja" else r.title
        out.append(f"{r.id}  {r.severity:<6}  {r.tool:<11}  {title}")
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(prog="agent-win-doctor",
                                 description="Static check of Claude Code, Codex CLI and MCP settings on Windows.")
    ap.add_argument("folder", nargs="?", default=".", help="project folder to check (default: current folder)")
    ap.add_argument("--home", action="store_true",
                    help="also check your user settings (~/.claude/settings.json, ~/.codex/)")
    ap.add_argument("--home-dir", metavar="DIR", default=None,
                    help="like --home, but read the user settings from DIR instead of your home folder")
    ap.add_argument("--json", action="store_true", help="print the result as JSON")
    ap.add_argument("--fail-on", choices=["high", "medium", "low", "never"], default="never",
                    help="exit 1 when a finding at this level or above exists (for CI)")
    ap.add_argument("--no-footer", action="store_true", help="leave out the last line about the author's paid tool")
    ap.add_argument("--lang", choices=["en", "ja"], default="en",
                    help="language of the text report and --list-rules (ja: Japanese). --json stays in English")
    ap.add_argument("--list-rules", action="store_true", help="list the rules and exit")
    ap.add_argument("--version", action="version", version=f"agent-win-doctor {__version__}")
    args = ap.parse_args(argv)
    if args.list_rules:
        sys.stdout.write(list_rules(args.lang))
        return 0
    root = Path(args.folder)
    if not root.is_dir():
        sys.stderr.write(f"agent-win-doctor: not a folder: {root}\n")
        return 2
    home = Path(args.home_dir) if args.home_dir else Path.home() if args.home else None
    if home is not None and not home.is_dir():
        sys.stderr.write(f"agent-win-doctor: not a folder: {home}\n")
        return 2
    scan = scan_dir(root, home)
    if args.json:
        sys.stdout.write(json.dumps(as_dict(scan), indent=2) + "\n")
    else:
        sys.stdout.write(render(scan, footer=not args.no_footer, lang=args.lang))
    if args.fail_on != "never":
        limit = LEVELS.index(args.fail_on.upper())
        if any(LEVELS.index(f.severity) <= limit for f in scan.findings):
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
