// hook-builder: turns a script path into one PreToolUse hook entry that does not fail open on Windows.
// Pure functions only, so the same file runs in the page and in the tests (node).
// The forms come from measurements: see README.md "Where the forms come from".
(function (root) {
  "use strict";

  var KINDS = { ".ps1": "ps1", ".py": "py", ".cmd": "batch", ".bat": "batch", ".exe": "exe" };
  // Codex sends file edits to hooks as tool_name "apply_patch" (measured with 0.174.0-alpha.17 on 2026-12-10).
  var DEFAULT_MATCHER = { claude: "Bash|PowerShell|Write|Edit", codex: "Bash|apply_patch" };

  // Returns {errors: [...]} or {path, kind, warnings: [...]}. Messages are keys; the page translates them.
  function normalizePath(raw) {
    var warnings = [];
    var s = String(raw == null ? "" : raw).trim();
    if (s.length >= 2 && ((s[0] === '"' && s[s.length - 1] === '"') || (s[0] === "'" && s[s.length - 1] === "'"))) {
      s = s.slice(1, -1).trim();
      warnings.push("quotes_removed");
    }
    if (!s) return { errors: ["path_empty"] };
    if (s.indexOf("\\") !== -1) {
      s = s.replace(/\\/g, "/");
      warnings.push("backslashes_converted");
    }
    if (/^\/\//.test(s)) return { errors: ["path_network"] };
    if (!/^[A-Za-z]:\//.test(s)) return { errors: ["path_not_absolute"] };
    if (/[\x00-\x1f"`$%]/.test(s)) return { errors: ["path_bad_char"] };
    s = s.replace(/\/{2,}/g, "/");
    var dot = s.lastIndexOf(".");
    var ext = dot > s.lastIndexOf("/") ? s.slice(dot).toLowerCase() : "";
    var kind = KINDS[ext];
    if (!kind) return { errors: ["path_bad_ext"] };
    return { path: s, kind: kind, warnings: warnings };
  }

  function commandFor(tool, kind, path) {
    var q = '"' + path + '"';
    if (kind === "ps1") return "powershell -NoProfile -ExecutionPolicy Bypass -File " + q;
    if (kind === "py") return "py -3 " + q;
    // .cmd/.bat/.exe: Claude Code runs the command in Git Bash, where a quoted path starts the program.
    // Codex runs it in PowerShell, where a quoted path alone is only a string: it needs the call operator &.
    return tool === "codex" ? "& " + q : q;
  }

  function cleanMatcher(tool, matcher) {
    var m = String(matcher == null ? "" : matcher).trim();
    return m || DEFAULT_MATCHER[tool];
  }

  // Claude Code (hooks docs, Matcher patterns): letters, digits, _, -, spaces, commas and | make a list of exact,
  // case-sensitive names split on | or , ; anything else is an unanchored JavaScript regex, the same engine as here.
  var CLAUDE_EXACT = /^[A-Za-z0-9_\- ,|]+$/;
  var CLAUDE_TOOLS = ["Bash", "PowerShell", "Write", "Edit", "MultiEdit", "Read", "NotebookEdit"];
  // Codex (matcher.rs): only letters, digits, _ and | make an exact list; anything else is a regex. Shell commands
  // arrive as Bash, also on Windows.
  var CODEX_EXACT = /^[A-Za-z0-9_|]+$/;

  function names(m, split) {
    return m.split(split).map(function (x) { return x.trim(); });
  }

  function regexTest(m, name) {
    try { return new RegExp(m).test(name); } catch (e) { return false; }
  }

  function claudeSelects(m, name) {
    if (m === "" || m === "*") return true;
    if (CLAUDE_EXACT.test(m)) return names(m, /[|,]/).indexOf(name) !== -1;
    return regexTest(m, name);
  }

  function codexSelects(m, name) {
    if (m === "" || m === "*") return true;
    if (CODEX_EXACT.test(m)) return m.split("|").indexOf(name) !== -1;
    return regexTest(m, name);
  }

  // Warnings for a matcher the person typed. The Claude Code forms were measured with 2.1.345 (2026-12-11).
  function matcherWarnings(tool, m) {
    if (m === "" || m === "*") return [];
    if (tool === "codex") {
      return !codexSelects(m, "Bash") && /\b(?:bash|shell|powershell|pwsh)\b/i.test(m) ? ["codex_matcher_no_bash"] : [];
    }
    var exact = CLAUDE_EXACT.test(m);
    if (!exact) {
      try { new RegExp(m); } catch (e) { return ["matcher_unreadable"]; }
    }
    // A negative lookaround names a tool on purpose, to leave it out.
    var named = /\(\?<?!/.test(m) ? [] : CLAUDE_TOOLS.filter(function (t) { return new RegExp("\\b" + t + "\\b", "i").test(m); });
    var missed = named.filter(function (t) { return !claudeSelects(m, t); });
    if (missed.length) {
      if (m.indexOf("\\") !== -1) return ["matcher_backslash"];
      if (!exact) return ["matcher_regex_missed"];
      var lower = names(m, /[|,]/).map(function (x) { return x.toLowerCase(); });
      return [missed.some(function (t) { return lower.indexOf(t.toLowerCase()) !== -1; }) ? "matcher_case" : "matcher_separator"];
    }
    return claudeSelects(m, "Bash") && !claudeSelects(m, "PowerShell") ? ["matcher_no_powershell"] : [];
  }

  // opts: {tool: "claude"|"codex", path, matcher, timeout}
  function build(opts) {
    var tool = opts && opts.tool === "codex" ? "codex" : "claude";
    var p = normalizePath(opts && opts.path);
    if (p.errors) return { ok: false, tool: tool, errors: p.errors, warnings: [] };
    var hook = { type: "command", command: commandFor(tool, p.kind, p.path) };
    if (tool === "claude") {
      var t = Number(opts.timeout);
      hook.timeout = Number.isFinite(t) && t >= 1 && t <= 600 ? Math.round(t) : 30;
    }
    hook.onFailure = "block";
    var matcher = cleanMatcher(tool, opts.matcher);
    var settings = { hooks: { PreToolUse: [{ matcher: matcher, hooks: [hook] }] } };
    var notes = ["onfailure_" + tool];
    if (tool === "codex") notes.push("codex_trust", "codex_apply_patch", "codex_version", "codex_no_bom");
    if (tool === "claude") notes.push("claude_user_settings");
    if (p.kind === "ps1" || p.kind === "py") notes.push("stdin_" + p.kind);
    if (p.kind === "py") notes.push("py_launcher");
    if (tool === "claude" && p.kind === "batch") notes.push("claude_no_args");
    notes.push("test_once");
    return {
      ok: true, tool: tool, kind: p.kind, path: p.path, command: hook.command,
      text: JSON.stringify(settings, null, 2) + "\n",
      file: tool === "claude" ? "%USERPROFILE%/.claude/settings.json" : ".codex/hooks.json",
      warnings: p.warnings.concat(matcherWarnings(tool, matcher)), notes: notes, errors: []
    };
  }

  var api = { build: build, normalizePath: normalizePath, commandFor: commandFor, KINDS: KINDS, DEFAULT_MATCHER: DEFAULT_MATCHER,
              matcherWarnings: matcherWarnings };
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.HookBuilder = api;
})(this);
