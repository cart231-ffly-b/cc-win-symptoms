#!/usr/bin/env python3
"""agent-win-doctor: a static check of Claude Code, Codex CLI and MCP settings on Windows.

It reads settings files and the hook scripts they point to. It never runs them, never
uses the network, and hides values that look like secrets. Standard library only (Python 3.11+).

    python agent_win_doctor.py [PROJECT_DIR] [--home | --home-dir DIR] [--json] [--fail-on LEVEL]

Copyright (c) 2026 Kamijo Aoto. MIT License: the full text is LICENSE in the zip and
https://cart231-ffly-b.github.io/cc-win-symptoms/agent-win-doctor/LICENSE.txt
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import textwrap
from dataclasses import dataclass, field
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10 and older: Codex config.toml is skipped
    tomllib = None

__version__ = "0.1.0"

SYMPTOMS = "https://cart231-ffly-b.github.io/cc-win-symptoms/en/"
QUIZ = "https://cart231-ffly-b.github.io/cc-win-symptoms/quiz/"
CODEX_HOOKS_ARTICLE = "https://zenn.dev/kamijo_aoto/articles/codex-cli-hooks-windows-powershell"
IN_JAPANESE = " The write-up is in Japanese."
CLAUDE_HOOKS_DOCS = "https://code.claude.com/docs/en/hooks"
CLAUDE_SETTINGS_DOCS = "https://code.claude.com/docs/en/settings"

# The one line printed at the end of the text report. --no-footer hides it.
FOOTER = "Paid tool by the same author: Airbag, a delete guard for Claude Code on Windows. https://payhip.com/b/gmRG9"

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
]}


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
    ("& C:/h/g.ps1", "python C:/h/g.py") or a path with spaces ("C:/Users/John Doe/g.py")."""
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


def check_codex_hooks(scan: Scan, src: Source, hooks: object, home: Path | None) -> None:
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


def render(scan: Scan, footer: bool = True) -> str:
    d = as_dict(scan)
    lines = [f"agent-win-doctor {__version__} - static check of Claude Code, Codex CLI and MCP settings on Windows",
             "Nothing was run and nothing was sent. Values that look like secrets are hidden.",
             f"Folder: {scan.root}"]
    if not scan.sources:
        lines += ["No settings found. Looked for .claude/settings.json, .claude/settings.local.json, .mcp.json,",
                  ".codex/config.toml and .codex/hooks.json (add --home to check your user settings too)."]
        return "\n".join(lines) + "\n"
    lines.append("Files:")
    for f in d["files"]:
        lines.append(f"  {f['path']:<34} {f['tool']} ({f['scope']})")
    c = d["counts"]
    lines += ["", f"Score: {d['score']}/100 ({d['grade']})   HIGH {c['HIGH']} | MEDIUM {c['MEDIUM']} | "
                  f"LOW {c['LOW']} | INFO {c['INFO']}"]
    if not scan.findings:
        lines.append("No problems found by the static rules.")
    for n, f in enumerate(d["findings"], 1):
        lines += ["", f"{n}. [{f['severity']}] {f['rule']} {f['title']}"]
        lines += wrap("File:", f"{f['file']}  >  {f['where']}")
        if f["found"]:
            lines += wrap("Found:", f["found"])
        if f["note"]:
            lines += wrap("Note:", f["note"])
        lines += wrap("Why:", f["why"]) + wrap("Fix:", f["fix"])
        proof = f["proof"] if f["proof"] != "-" else ""
        if proof or f["url"]:
            lines += wrap("Proof:", " ".join(x for x in (proof, f["url"]) if x))
    if any(f["url"].startswith(SYMPTOMS) for f in d["findings"]):
        lines += ["", "To reproduce the hook problems on your own PC, see " + SYMPTOMS]
    if footer:
        lines += ["--", FOOTER]
    return "\n".join(lines) + "\n"


def list_rules() -> str:
    out = []
    for r in RULES.values():
        out.append(f"{r.id}  {r.severity:<6}  {r.tool:<11}  {r.title}")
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
    ap.add_argument("--list-rules", action="store_true", help="list the rules and exit")
    ap.add_argument("--version", action="version", version=f"agent-win-doctor {__version__}")
    args = ap.parse_args(argv)
    if args.list_rules:
        sys.stdout.write(list_rules())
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
        sys.stdout.write(render(scan, footer=not args.no_footer))
    if args.fail_on != "never":
        limit = LEVELS.index(args.fail_on.upper())
        if any(LEVELS.index(f.severity) <= limit for f in scan.findings):
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
