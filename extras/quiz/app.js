(function () {
  "use strict";

  var DATA = window.QUIZ_DATA;
  var CONFIG = window.QUIZ_CONFIG || {};
  var QS = DATA.questions;

  var UI = {
    en: {
      langSwitch: "日本語",
      eyebrow: "Windows × Claude Code",
      title: "Will Claude Code block this?",
      lead: "7 questions about the hooks that are supposed to stop Claude on Windows. Every answer is a real run on a Windows 11 PC, not a guess.",
      setupNote: "Unless a question says otherwise: Windows 11, Git for Windows installed, a PreToolUse hook that should stop the tool call.",
      start: "Start",
      progress: function (i, n) { return "Question " + i + " of " + n; },
      correct: "Correct.",
      wrong: "Not quite.",
      why: "Why",
      tested: "Tested",
      source: "Source",
      fix: "Fix",
      more: "Full write-up with a 30-second check",
      next: "Next question",
      results: "See my score",
      scoreTitle: "Your score",
      score: function (s, n) { return s + " / " + n; },
      band: [
        "It's natural to expect a guard to guard. Start with the list below.",
        "Several of these fail without an error. The list below is worth 5 minutes.",
        "Good. Check the ones you missed below.",
        "Perfect. You know where Windows guards leak."
      ],
      checkTitle: "Check these on your PC now",
      missed: "You missed this one",
      goTitle: "Go further",
      symptoms: "Free: one page per silent Windows failure, each with a 30-second check you can paste",
      book: "The Windows × Claude Code book (Zenn, in Japanese; chapters 0 to 4 free, the full book paid)",
      airbag: "Airbag for Claude Code on Windows (paid): blocks deletes of your home folder or the project's contents and force pushes to main before they run, and asks you first about other risky commands",
      soon: "coming soon",
      demo: "See what it answered for 10 real Windows commands",
      copy: "Copy my result",
      copied: "Copied.",
      copyFallback: "Copy this text:",
      again: "Try again",
      share: function (s, n) { return "I got " + s + "/" + n + " on \"Will Claude Code block this?\": 7 real tests of Claude Code hooks on Windows."; },
      footer: "Tested on the author's PC: Windows 11, Windows PowerShell 5.1.26100, Git for Windows 2.56.0, Claude Code 2.1.330 to 2.1.337 (November to December 2026). Each answer shows its version and date; EVIDENCE.md, next to this page in the source, lists every run. Your setup may behave differently. Not affiliated with Anthropic or Microsoft. This page sends nothing anywhere."
    },
    ja: {
      langSwitch: "English",
      eyebrow: "Windows × Claude Code",
      title: "この命令、Windows の Claude Code で止まる？",
      lead: "Windows で Claude を止めるはずのフックについて、7問です。答えは全部、Windows 11 の PC で実際に動かした結果です。推測ではありません。",
      setupNote: "問題に書いていない限り: Windows 11、Git for Windows あり、ツールの呼び出しを止めるはずの PreToolUse フックあり。",
      start: "はじめる",
      progress: function (i, n) { return n + "問中 " + i + "問目"; },
      correct: "正解。",
      wrong: "ちがいます。",
      why: "なぜ",
      tested: "試した版と日付",
      source: "根拠",
      fix: "直し方",
      more: "詳しい説明と、30秒で確かめるコード",
      next: "次の問題へ",
      results: "結果を見る",
      scoreTitle: "あなたの点数",
      score: function (s, n) { return n + "問中 " + s + "問正解"; },
      band: [
        "「関所なら止まるはず」と思うのは自然です。下の一覧から始めてください。",
        "いくつかは、エラーを出さずに素通りします。下の一覧を5分だけ見てください。",
        "よくできました。外した問題を下で確かめてください。",
        "全問正解。Windows の関所がどこで漏れるかを分かっています。"
      ],
      checkTitle: "今すぐ自分の PC で確かめること",
      missed: "外した問題",
      goTitle: "もっと知る・直す",
      symptoms: "無料: Windows で黙って壊れる症状を1つ1ページに。貼るだけで30秒で確かめられるコード付き",
      book: "Windows × Claude Code の本（Zenn。0〜4章は無料、全章は有料）",
      airbag: "Airbag for Claude Code on Windows（有料）: ホームフォルダやプロジェクトの中身を消す命令と、main への強制 push を、動く前に止める。ほかの危ない命令は先に聞く",
      soon: "準備中",
      demo: "Windows の10個の命令への本物の答えを見る",
      copy: "結果をコピー",
      copied: "コピーしました。",
      copyFallback: "この文をコピーしてください:",
      again: "もう一度",
      share: function (s, n) { return "「この命令、Windows の Claude Code で止まる？」" + n + "問中" + s + "問正解。Windows で Claude Code のフックを実際に試した7問です。"; },
      footer: "作者の PC で試しました: Windows 11、Windows PowerShell 5.1.26100、Git for Windows 2.56.0、Claude Code 2.1.330〜2.1.337（2026年11月〜12月）。答えごとに版と日付を出しています。全部の試しの一覧は、ソースのこのページの隣にある EVIDENCE.md にあります。環境が違うと結果も違うことがあります。Anthropic・Microsoft とは関係ありません。このページはどこにも何も送りません。"
    }
  };

  var state = { lang: pickLang(), screen: "start", index: 0, answers: [] };
  var renderCount = 0; // a copy that finishes after a re-render must not touch the new screen

  function pickLang() {
    var m = /[?&]lang=(en|ja)\b/.exec(window.location.search);
    if (m) return m[1];
    try {
      var saved = window.localStorage.getItem("ccquiz-lang");
      if (saved === "en" || saved === "ja") return saved;
    } catch (e) { /* storage can be blocked on file:// */ }
    return "en"; // English first, whatever the browser language
  }

  function el(tag, attrs, children) {
    var node = document.createElement(tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (k) {
        if (k === "text") node.textContent = attrs[k];
        else if (k === "class") node.className = attrs[k];
        else if (k.indexOf("on") === 0) node.addEventListener(k.slice(2), attrs[k]);
        else node.setAttribute(k, attrs[k]);
      });
    }
    (children || []).forEach(function (c) { if (c) node.appendChild(c); });
    return node;
  }

  function link(href, text) {
    return el("a", { href: href, text: text, target: "_blank", rel: "noopener noreferrer" });
  }

  function t() { return UI[state.lang]; }

  function score() {
    var s = 0;
    state.answers.forEach(function (a, i) { if (a === QS[i].answer) s += 1; });
    return s;
  }

  function codeBlocks(list) {
    return list.map(function (c) {
      return el("figure", { class: "code" }, [
        el("figcaption", { text: c.label }),
        el("pre", { tabindex: "0" }, [el("code", { text: c.text })])
      ]);
    });
  }

  function render() {
    renderCount += 1;
    document.documentElement.lang = state.lang;
    document.title = t().title;
    var langBtn = document.getElementById("lang");
    langBtn.textContent = t().langSwitch;
    langBtn.setAttribute("lang", state.lang === "en" ? "ja" : "en");
    document.getElementById("footer").textContent = t().footer;
    var main = document.getElementById("main");
    main.textContent = "";
    if (state.screen === "start") main.appendChild(renderStart());
    else if (state.screen === "question") main.appendChild(renderQuestion());
    else main.appendChild(renderResults());
  }

  function renderStart() {
    return el("section", { class: "card start" }, [
      el("p", { class: "eyebrow", text: t().eyebrow }),
      el("h1", { text: t().title }),
      el("p", { class: "lead", text: t().lead }),
      el("p", { class: "note", text: t().setupNote }),
      el("button", { class: "primary", type: "button", id: "start", text: t().start, onclick: function () {
        state.screen = "question"; state.index = 0; state.answers = []; render(); focusMain();
      } })
    ]);
  }

  function renderDots() {
    var wrap = el("ol", { class: "dots", "aria-hidden": "true" });
    QS.forEach(function (q, i) {
      var cls = "dot";
      if (i === state.index) cls += " now";
      if (state.answers[i] !== undefined) cls += state.answers[i] === q.answer ? " ok" : " ng";
      wrap.appendChild(el("li", { class: cls }));
    });
    return wrap;
  }

  function renderQuestion() {
    var q = QS[state.index];
    var L = q[state.lang];
    var answered = state.answers[state.index] !== undefined;
    var section = el("section", { class: "card question", "data-q": q.id }, [
      el("p", { class: "progress", text: t().progress(state.index + 1, QS.length) }),
      renderDots(),
      el("h2", { text: L.title }),
      el("p", { class: "setup", text: L.setup })
    ]);
    codeBlocks(q.code).forEach(function (n) { section.appendChild(n); });
    section.appendChild(el("p", { class: "ask", text: L.question }));

    var choices = el("div", { class: "choices", role: "group", "aria-label": L.question });
    DATA.choiceSets[q.choices].forEach(function (c) {
      var cls = "choice";
      if (answered) {
        if (c.id === q.answer) cls += " right";
        if (c.id === state.answers[state.index] && c.id !== q.answer) cls += " picked-wrong";
      }
      var b = el("button", { class: cls, type: "button", "data-choice": c.id, text: c[state.lang], onclick: function () {
        if (state.answers[state.index] !== undefined) return;
        state.answers[state.index] = c.id;
        render();
        var v = document.getElementById("verdict");
        if (v) v.focus();
      } });
      if (answered) b.disabled = true;
      choices.appendChild(b);
    });
    section.appendChild(choices);

    if (answered) section.appendChild(renderFeedback(q, L));
    return section;
  }

  function renderFeedback(q, L) {
    var right = state.answers[state.index] === q.answer;
    var box = el("div", { class: "feedback " + (right ? "is-right" : "is-wrong"), id: "feedback" }, [
      el("p", { class: "verdict", id: "verdict", tabindex: "-1" }, [
        el("strong", { text: right ? t().correct : t().wrong }),
        document.createTextNode(" " + L.outcome)
      ])
    ]);
    box.appendChild(el("h3", { text: t().why }));
    box.appendChild(el("p", { text: L.why }));
    box.appendChild(el("h3", { text: t().tested }));
    box.appendChild(el("p", { class: "tested", text: L.tested }));
    box.appendChild(el("h3", { text: t().source }));
    if (L.quote) {
      var bq = el("blockquote", { lang: "en" }, [el("p", { text: L.quote })]);
      box.appendChild(bq);
      if (L.quoteJa && state.lang === "ja") box.appendChild(el("p", { class: "gloss", text: L.quoteJa }));
    }
    box.appendChild(el("p", { class: "src" }, [link(q.quoteUrl, L.quoteSrc)]));
    box.appendChild(el("h3", { text: t().fix }));
    box.appendChild(el("p", { text: L.fix }));
    if (L.fixCode) codeBlocks([{ label: "settings.json", text: L.fixCode }]).forEach(function (n) { box.appendChild(n); });
    if (q.page && CONFIG.symptomsBase) {
      box.appendChild(el("p", { class: "more" }, [link(CONFIG.symptomsBase + state.lang + "/" + q.page + ".html", t().more)]));
    }
    var last = state.index === QS.length - 1;
    box.appendChild(el("button", { class: "primary", type: "button", id: "next", text: last ? t().results : t().next, onclick: function () {
      if (last) state.screen = "results"; else state.index += 1;
      render(); focusMain();
    } }));
    return box;
  }

  function bandText(s, n) {
    if (s === n) return t().band[3];
    if (s >= n - 2) return t().band[2];
    if (s >= 3) return t().band[1];
    return t().band[0];
  }

  function shareText() {
    var s = score();
    var text = t().share(s, QS.length);
    if (CONFIG.siteUrl) text += " " + CONFIG.siteUrl + "?lang=" + state.lang;
    return text;
  }

  function renderResults() {
    var s = score();
    var section = el("section", { class: "card results" }, [
      el("p", { class: "eyebrow", text: t().scoreTitle }),
      el("p", { class: "score", id: "score", text: t().score(s, QS.length) }),
      renderDots(),
      el("p", { class: "band", text: bandText(s, QS.length) })
    ]);

    // Checklist: missed first, each item once.
    var missedKeys = [];
    var okKeys = [];
    QS.forEach(function (q, i) {
      var key = q.check;
      var miss = state.answers[i] !== q.answer;
      if (miss && missedKeys.indexOf(key) < 0) missedKeys.push(key);
    });
    QS.forEach(function (q) {
      if (missedKeys.indexOf(q.check) < 0 && okKeys.indexOf(q.check) < 0) okKeys.push(q.check);
    });
    var list = el("ul", { class: "checks", id: "checks" });
    missedKeys.concat(okKeys).forEach(function (key) {
      var miss = missedKeys.indexOf(key) >= 0;
      var li = el("li", { class: miss ? "miss" : "" }, [el("span", { text: DATA.checks[key][state.lang] })]);
      if (miss) li.insertBefore(el("span", { class: "tag", text: t().missed }), li.firstChild);
      list.appendChild(li);
    });
    section.appendChild(el("h2", { text: t().checkTitle }));
    section.appendChild(list);

    var go = el("ol", { class: "go", id: "go" });
    if (CONFIG.symptomsBase) go.appendChild(el("li", null, [link(CONFIG.symptomsBase + state.lang + "/index.html", t().symptoms)]));
    if (CONFIG.bookUrl) go.appendChild(el("li", null, [link(CONFIG.bookUrl, t().book)]));
    var airbag = CONFIG.airbagUrl
      ? el("li", { id: "go-airbag" }, [link(CONFIG.airbagUrl, t().airbag)])
      : el("li", { id: "go-airbag", class: "soon" }, [el("span", { text: t().airbag }), el("span", { class: "tag", text: t().soon })]);
    if (CONFIG.demoUrl) airbag.appendChild(el("p", { class: "sub" }, [link(CONFIG.demoUrl + "?lang=" + state.lang, t().demo)]));
    go.appendChild(airbag);
    section.appendChild(el("h2", { text: t().goTitle }));
    section.appendChild(go);

    var status = el("p", { class: "copy-status", id: "copy-status", role: "status" });
    var row = el("div", { class: "row" }, [
      el("button", { class: "primary", type: "button", id: "copy", text: t().copy, onclick: function () { copyResult(status); } }),
      el("button", { class: "ghost", type: "button", id: "again", text: t().again, onclick: function () {
        state.screen = "question"; state.index = 0; state.answers = []; render(); focusMain();
      } })
    ]);
    section.appendChild(row);
    section.appendChild(status);
    return section;
  }

  function copyResult(status) {
    var text = shareText();
    var run = renderCount;
    function current() { return run === renderCount && status.isConnected; }
    function done() {
      if (!current()) return;
      status.textContent = t().copied;
      status.setAttribute("data-copied", text);
    }
    function fallback() {
      if (!current()) return;
      // No async clipboard (file:// in some browsers): select the text in a box, then try the old copy command.
      var area = el("textarea", { class: "copy-area", readonly: "readonly", rows: "3", "aria-label": t().copyFallback });
      area.value = text;
      var label = el("span", { text: t().copyFallback });
      status.textContent = "";
      status.appendChild(label);
      status.appendChild(area);
      area.focus();
      area.select();
      var ok = false;
      try { ok = document.execCommand("copy"); } catch (e) { ok = false; }
      if (ok) { label.textContent = t().copied; status.setAttribute("data-copied", text); }
    }
    var clip = navigator.clipboard;
    if (!clip || typeof clip.writeText !== "function" || !window.isSecureContext) { fallback(); return; }
    var pending;
    try { pending = clip.writeText(text); } catch (e) { fallback(); return; }
    Promise.resolve(pending).then(done, fallback);
  }

  function focusMain() {
    var h = document.querySelector("#main h1, #main h2, #main .score");
    if (h) { h.setAttribute("tabindex", "-1"); h.focus(); }
    window.scrollTo(0, 0);
  }

  document.getElementById("lang").addEventListener("click", function () {
    state.lang = state.lang === "en" ? "ja" : "en";
    try { window.localStorage.setItem("ccquiz-lang", state.lang); } catch (e) { /* ignore */ }
    try { var u = new URL(window.location.href); u.searchParams.set("lang", state.lang); window.history.replaceState(null, "", u.toString()); } catch (e) { /* ignore */ }
    render();
  });

  render();
})();
