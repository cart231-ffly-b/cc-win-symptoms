(function () {
  "use strict";

  var CONFIG = window.DEMO_CONFIG || {};
  var DATA = window.DEMO;
  var STEPS = DATA.steps;
  var params = new URLSearchParams(window.location.search);
  var FAST = params.get("fast") === "1"; // tests: no waiting
  var REDUCED = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var TYPE_MS = FAST ? 0 : 28, AFTER_CMD_MS = FAST ? 0 : 450, AFTER_ANSWER_MS = FAST ? 0 : 1500;

  var UI = {
    en: {
      other: "日本語", otherLang: "ja",
      eyebrow: "Airbag for Claude Code on Windows",
      title: function (n) { return "What Airbag did with " + n + " Windows commands"; },
      lead: "Each line is a command Claude might run in PowerShell or Git Bash, and Airbag's real answer, recorded from the hook itself.",
      play: "▶ Play", pause: "❚❚ Pause", replay: "↻ Replay", all: "Show all",
      label: { deny: "BLOCKED", ask: "ASKS YOU", allow: "RUNS" },
      quiet: "No message: the command runs as usual.",
      summary: function (n, c) { return n + " commands: " + c.deny + " blocked, " + c.ask + " asked about, " + c.allow + " let through with no question."; },
      get: "Get Airbag for Claude Code on Windows (paid)", soon: "Airbag for Claude Code on Windows (paid): coming soon",
      steps: "Commands and answers",
      quiz: "Try the 7-question quiz: will Claude Code's hooks block it on Windows?",
      footer: function (d) {
        return "Recorded " + d.recorded + " on Windows " + d.windows + " with Airbag " + d.airbag.version + " (" + d.airbag.commit + ") and Python " + d.python +
          ". These are the hook's own answers to JSON in the form Claude Code sends before a Bash or PowerShell call. The commands were not run and nothing was deleted. " +
          "In the messages, the home folder is shown as " + d.pathsShown.home + " and the project as " + d.pathsShown.project + ". Not affiliated with Anthropic or Microsoft.";
      }
    },
    ja: {
      other: "English", otherLang: "en",
      eyebrow: "Airbag for Claude Code on Windows",
      title: function (n) { return "Airbag は Windows の" + n + "個の命令をどう判定したか"; },
      lead: "Claude が PowerShell や Git Bash で動かしそうな命令と、それに対する Airbag の本物の答えです。フックそのものから記録しました。",
      play: "▶ 再生", pause: "❚❚ 一時停止", replay: "↻ もう一度", all: "全部表示",
      label: { deny: "止めた", ask: "聞く", allow: "通す" },
      quiet: "何も出ません。命令はいつもどおり動きます。",
      summary: function (n, c) { return n + "個の命令: 止めた " + c.deny + "・聞いた " + c.ask + "・黙って通した " + c.allow; },
      get: "Airbag for Claude Code on Windows（有料）を手に入れる", soon: "Airbag for Claude Code on Windows（有料）: 準備中",
      steps: "命令と答え",
      quiz: "7問のクイズ: Windows の Claude Code のフックは止めるか？",
      footer: function (d) {
        return d.recorded + " に記録: Windows " + d.windows + "、Airbag " + d.airbag.version + "（" + d.airbag.commit + "）、Python " + d.python +
          "。Claude Code が Bash・PowerShell の呼び出しの前に送るのと同じ形の JSON に、フックが返した答えそのものです。命令は動かしておらず、何も消していません。" +
          "メッセージの中のホームフォルダは " + d.pathsShown.home + "、プロジェクトは " + d.pathsShown.project + " と書き換えています。Anthropic・Microsoft とは関係ありません。";
      }
    }
  };

  var state = { lang: pickLang(), shown: 0, typing: -1, typed: 0, answered: false, playing: false, run: 0 };

  function pickLang() {
    var p = params.get("lang");
    if (p === "en" || p === "ja") return p;
    try {
      var s = window.localStorage.getItem("airbag-demo-lang");
      if (s === "en" || s === "ja") return s;
    } catch (e) { /* storage can be blocked on file:// */ }
    return "en";
  }

  function t() { return UI[state.lang]; }

  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined) n.textContent = text;
    return n;
  }

  function link(href, text, id) {
    var a = el("a", "", text);
    a.href = href;
    a.id = id;
    a.target = "_blank";
    a.rel = "noopener noreferrer";
    return a;
  }

  function stepNode(s, typedLen, withAnswer, typing) {
    var li = el("li", "step" + (withAnswer ? " " + s.decision : ""));
    li.setAttribute("data-decision", s.decision);
    var cmd = el("div", "cmd");
    cmd.appendChild(el("span", "tool", s.tool + " ▸"));
    var code = el("code", typing ? "cursor" : "", s.command.slice(0, typedLen));
    code.setAttribute("lang", "en");
    cmd.appendChild(code);
    li.appendChild(cmd);
    if (withAnswer) {
      var v = el("div", "verdict");
      v.appendChild(el("span", "badge", t().label[s.decision]));
      v.appendChild(el("span", "reason", s.reason[state.lang] || t().quiet));
      li.appendChild(v);
      li.appendChild(el("div", "note", s.note[state.lang]));
    }
    return li;
  }

  function counts() {
    var c = { deny: 0, ask: 0, allow: 0 };
    STEPS.forEach(function (s) { c[s.decision] += 1; });
    return c;
  }

  function render() {
    var T = t();
    document.getElementById("steps").setAttribute("aria-label", T.steps);
    document.documentElement.lang = state.lang;
    document.title = T.title(STEPS.length);
    var lang = document.getElementById("lang");
    lang.textContent = T.other;
    lang.setAttribute("lang", T.otherLang);
    document.getElementById("eyebrow").textContent = T.eyebrow;
    document.getElementById("title").textContent = T.title(STEPS.length);
    document.getElementById("lead").textContent = T.lead;
    var done = state.shown >= STEPS.length;
    document.getElementById("play").textContent = state.playing ? T.pause : (done ? T.replay : T.play);
    document.getElementById("all").textContent = T.all;
    document.getElementById("all").disabled = done;

    var list = document.getElementById("steps");
    list.textContent = "";
    for (var i = 0; i < state.shown; i++) list.appendChild(stepNode(STEPS[i], STEPS[i].command.length, true, false));
    if (state.typing >= 0 && state.typing === state.shown && state.typing < STEPS.length) {
      list.appendChild(stepNode(STEPS[state.typing], state.typed, state.answered, !state.answered));
    }
    document.getElementById("summary").textContent = done ? T.summary(STEPS.length, counts()) : "";

    var cta = document.getElementById("cta");
    cta.textContent = "";
    if (CONFIG.airbagUrl) cta.appendChild(link(CONFIG.airbagUrl, T.get, "get"));
    else cta.appendChild(el("span", "soon", T.soon));
    if (CONFIG.quizUrl) {
      cta.appendChild(document.createElement("br"));
      cta.appendChild(link(CONFIG.quizUrl + "?lang=" + state.lang, T.quiz, "quiz"));
    }
    document.getElementById("footer").textContent = T.footer(DATA);
  }

  function later(run, ms, fn) {
    // Every wait checks that no newer play/pause/show-all has started since.
    if (ms === 0) { Promise.resolve().then(function () { if (run === state.run) fn(); }); return; }
    setTimeout(function () { if (run === state.run) fn(); }, ms);
  }

  function playFrom(index) {
    state.run += 1;
    var run = state.run;
    state.playing = true;
    state.shown = index;
    function step() {
      if (state.shown >= STEPS.length) { state.playing = false; state.typing = -1; render(); return; }
      state.typing = state.shown; state.typed = 0; state.answered = false;
      typeNext();
    }
    function typeNext() {
      var s = STEPS[state.typing];
      if (state.typed < s.command.length) {
        state.typed = FAST ? s.command.length : state.typed + 1;
        render();
        later(run, TYPE_MS, typeNext);
        return;
      }
      later(run, AFTER_CMD_MS, function () {
        state.answered = true; render();
        later(run, AFTER_ANSWER_MS, function () { state.shown += 1; state.typing = -1; step(); });
      });
    }
    step();
  }

  function stop() { state.run += 1; state.playing = false; state.typing = -1; }

  function showAll() { stop(); state.shown = STEPS.length; render(); }

  document.getElementById("play").addEventListener("click", function () {
    if (state.playing) { stop(); render(); return; }
    playFrom(state.shown >= STEPS.length ? 0 : state.shown);
  });
  document.getElementById("all").addEventListener("click", showAll);
  document.getElementById("lang").addEventListener("click", function () {
    state.lang = state.lang === "en" ? "ja" : "en";
    try { window.localStorage.setItem("airbag-demo-lang", state.lang); } catch (e) { /* ignore */ }
    try { var u = new URL(window.location.href); u.searchParams.set("lang", state.lang); window.history.replaceState(null, "", u.toString()); } catch (e) { /* ignore */ }
    render();
  });

  if (REDUCED && !FAST) showAll();
  else playFrom(0);
})();
