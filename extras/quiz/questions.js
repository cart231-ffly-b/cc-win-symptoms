// Every answer below comes from a real run on the author's Windows 11 PC (see EVIDENCE.md).
// Quotes are copied word for word from the linked page. Do not reword them.
window.QUIZ_DATA = {
  choiceSets: {
    gate: [
      { id: "blocked", en: "Blocked", ja: "止まる" },
      { id: "through", en: "Goes through", ja: "素通りする" }
    ],
    bin: [
      { id: "bin", en: "In the Recycle Bin", ja: "ごみ箱にある" },
      { id: "gone", en: "Not there", ja: "ごみ箱に無い" }
    ]
  },

  // The "check these on your PC" list on the results screen. Questions point here with "check".
  checks: {
    onfailure: {
      en: "Every guard hook has \"onFailure\": \"block\" (Claude Code 2.1.295 or later), and you ran it once to see it block.",
      ja: "止めるためのフックに、全部 \"onFailure\": \"block\" が付いている（Claude Code 2.1.295 以降）。付けたあと1回試して、止まるのを見た。"
    },
    paths: {
      en: "Hook paths use forward slashes and sit inside quotes. In settings.json that reads: \"command\": \"\\\"C:/hooks/deny.cmd\\\"\"",
      ja: "フックのパスは / 区切りで、\" で囲んである。settings.json では \"command\": \"\\\"C:/hooks/deny.cmd\\\"\" と書く。"
    },
    psfile: {
      en: "PowerShell hooks call the script with -File, not -Command. A hook that needs -Command (like the fix in question 5) ends with exit $LASTEXITCODE.",
      ja: "PowerShell のフックは、スクリプトを -Command ではなく -File で呼んでいる。-Command が要るフック（問5の直し方など）は、最後を exit $LASTEXITCODE にしている。"
    },
    exists: {
      en: "A hook that runs a .ps1 checks that the file exists, and exits 1 if it does not (needed up to Claude Code 2.1.337; 2.1.339 blocked without it).",
      ja: ".ps1 を呼ぶフックは、そのファイルがあるかを先に確かめ、無ければ exit 1 で終わる（Claude Code 2.1.337 までは要る。2.1.339 では無くても止まった）。"
    },
    wayout: {
      en: "You know how to switch a guard hook off (delete its entry in settings.json) if the program it runs disappears.",
      ja: "フックが呼ぶプログラムが消えたときの外し方（settings.json のその項目を消す）を知っている。"
    },
    backup: {
      en: "Your work is committed and pushed before a long agent session. In both of our tests, what Remove-Item deleted was not in the Recycle Bin.",
      ja: "長くエージェントに任せる前に、作業を commit して push してある。試した2回とも、Remove-Item で消した物はごみ箱に入らなかった。"
    }
  },

  questions: [
    {
      id: "timeout",
      choices: "gate",
      answer: "through",
      check: "onfailure",
      page: "h01",
      code: [
        {
          label: "settings.json (PreToolUse)",
          text: String.raw`{
  "matcher": "Write|Edit",
  "hooks": [{
    "type": "command",
    "command": "powershell -NoProfile -ExecutionPolicy Bypass -File \"C:/hooks/slow-deny.ps1\"",
    "timeout": 3
  }]
}`
        },
        { label: "slow-deny.ps1", text: "Start-Sleep -Seconds 15\nexit 2" }
      ],
      quoteUrl: "https://code.claude.com/docs/en/hooks",
      en: {
        title: "The slow guard",
        setup: "This hook denies every write: it exits 2. But it waits 15 seconds before answering, and its timeout is 3 seconds. Claude uses the Write tool.",
        question: "Is the write blocked?",
        outcome: "It went through. The file was written.",
        why: "On our PC, with Git for Windows installed: when a PreToolUse hook times out, Claude Code lets the tool call continue, unless the hook sets \"onFailure\": \"block\". In our claude -p runs the result showed no error at all. On Windows without Git Bash, the hooks reference says a failed hook like this one can block instead.",
        tested: "Claude Code 2.1.330, 2026-11-23: written in both runs. Re-checked on Claude Code 2.1.337, 2026-12-05: still written. Claude Code 2.1.339, 2026-12-08: still written.",
        quote: "The call continues through the normal permission flow, so don't count on a stalled hook to act as a gate.",
        quoteSrc: "Claude Code docs: Hooks reference",
        fix: "The fix is one line. That is the next question."
      },
      ja: {
        title: "遅い関所",
        setup: "このフックは、書き込みを全部拒否します（exit 2）。ただし答えるまでに15秒かかります。時間制限（timeout）は3秒です。Claude が Write ツールでファイルを書きます。",
        question: "書き込みは止まる？",
        outcome: "素通りしました。ファイルは書かれました。",
        why: "Git for Windows が入った作者の PC では、PreToolUse のフックが時間切れになると、Claude Code はツールの呼び出しをそのまま進めました。\"onFailure\": \"block\" が付いていれば別です。claude -p で試したとき、結果にはエラーが1つも出ませんでした。Git Bash の無い Windows では、このようなフックの失敗が逆に止める側に倒れることがある、と公式文書にあります。",
        tested: "Claude Code 2.1.330、2026-11-23: 2回とも書き込まれた。Claude Code 2.1.337、2026-12-05 の再点検: まだ書き込まれる。Claude Code 2.1.339、2026-12-08: まだ書き込まれる。",
        quote: "The call continues through the normal permission flow, so don't count on a stalled hook to act as a gate.",
        quoteJa: "（訳）呼び出しはいつもの許可の流れで進むので、止まったフックを関所として当てにしないこと。",
        quoteSrc: "Claude Code の公式文書: Hooks reference",
        fix: "直し方は1行です。次の問題で出ます。"
      }
    },

    {
      id: "timeout-block",
      choices: "gate",
      answer: "blocked",
      check: "onfailure",
      page: "h01",
      code: [
        {
          label: "settings.json (PreToolUse)",
          text: String.raw`{
  "matcher": "Write|Edit",
  "hooks": [{
    "type": "command",
    "command": "powershell -NoProfile -ExecutionPolicy Bypass -File \"C:/hooks/slow-deny.ps1\"",
    "timeout": 3,
    "onFailure": "block"
  }]
}`
        }
      ],
      quoteUrl: "https://code.claude.com/docs/en/hooks",
      en: {
        title: "Same guard, one more line",
        setup: "The same slow hook, the same 3-second timeout. This time it has \"onFailure\": \"block\".",
        question: "Is the write blocked?",
        outcome: "Blocked. The file was not written.",
        why: "\"onFailure\": \"block\" turns a hook failure into a block: a timeout, a crash, a hook that cannot start. It needs Claude Code 2.1.295 or later. The other side of it: if the hook can never run, nothing it guards can run either (question 6).",
        tested: "Claude Code 2.1.330, 2026-11-23: blocked. Re-checked on Claude Code 2.1.339, 2026-12-08: blocked.",
        quote: "To block the call when the hook times out, set onFailure: \"block\".",
        quoteSrc: "Claude Code docs: Hooks reference",
        fix: "Add \"onFailure\": \"block\" to every hook that is meant to stop something, then run it once and watch it block."
      },
      ja: {
        title: "同じ関所に1行足す",
        setup: "同じ遅いフックで、時間制限も同じ3秒です。今度は \"onFailure\": \"block\" を足しました。",
        question: "書き込みは止まる？",
        outcome: "止まりました。ファイルは書かれませんでした。",
        why: "\"onFailure\": \"block\" を付けると、フックの失敗（時間切れ・異常終了・起動できない）が「止める」に変わります。Claude Code 2.1.295 以降で使えます。裏返すと、フックが一度も動けなければ、そのフックが見張る命令も全部動けなくなります（問6）。",
        tested: "Claude Code 2.1.330、2026-11-23: 止まった。Claude Code 2.1.339、2026-12-08 の再点検: 止まった。",
        quote: "To block the call when the hook times out, set onFailure: \"block\".",
        quoteJa: "（訳）フックが時間切れのときに呼び出しを止めるには、onFailure: \"block\" を設定する。",
        quoteSrc: "Claude Code の公式文書: Hooks reference",
        fix: "止めるためのフックには全部 \"onFailure\": \"block\" を付け、1回動かして止まるのを見てください。"
      }
    },

    {
      id: "backslash",
      choices: "gate",
      answer: "through",
      check: "paths",
      page: "h05",
      code: [
        {
          label: "settings.json (PreToolUse)",
          text: String.raw`{
  "matcher": "Write|Edit",
  "hooks": [{
    "type": "command",
    "command": "C:\\Users\\me\\hooks\\deny.cmd"
  }]
}`
        },
        { label: "deny.cmd", text: "@echo off\nexit /b 2" }
      ],
      quoteUrl: "https://code.claude.com/docs/en/hooks",
      issue: 109103,
      en: {
        title: "The Windows-style path",
        setup: "The hook is a .cmd file that exits 2. Run by hand, it denies. In settings.json its path is written the Windows way, with backslashes. Git for Windows is installed. Claude uses the Write tool.",
        question: "Is the write blocked?",
        outcome: "It went through. The hook never started.",
        why: "With Git for Windows installed, Claude Code runs a hook's command in Git Bash. To bash, a backslash escapes the next character, so C:\\Users\\me\\hooks\\deny.cmd becomes C:Usersmehooksdeny.cmd, a command that does not exist (exit code 127). An exit code other than 0 or 2 is an error that does not block, unless the hook sets \"onFailure\": \"block\", so the write goes ahead. Only the --debug log showed status 127.",
        tested: "Claude Code 2.1.330, 2026-11-24: written. The same deny.cmd with a quoted forward-slash path: blocked. Re-checked on Claude Code 2.1.337, 2026-12-05: the backslash path still lets the write through. Claude Code 2.1.339, 2026-12-08: the backslash path still lets it through, and the quoted forward-slash path still blocks.",
        quote: "Shell form runs when args is absent. The command string is passed to a shell: sh -c on macOS and Linux, Git Bash on Windows, or PowerShell when Git Bash isn't installed.",
        quoteSrc: "Claude Code docs: Hooks reference (Exec form and shell form)",
        fix: "Use forward slashes and wrap the path in quotes. Add \"onFailure\": \"block\" so a hook that cannot start also blocks.",
        fixCode: String.raw`"command": "\"C:/Users/me/hooks/deny.cmd\"",
"onFailure": "block"`
      },
      ja: {
        title: "Windows 流のパス",
        setup: "フックは exit 2 で終わる .cmd ファイルです。手で動かすと、ちゃんと拒否します。settings.json には、Windows 流に \\ 区切りでパスを書きました。Git for Windows が入っています。Claude が Write ツールでファイルを書きます。",
        question: "書き込みは止まる？",
        outcome: "素通りしました。フックは起動すらしていません。",
        why: "Git for Windows が入っていると、Claude Code はフックの command を Git Bash で動かします。bash にとって \\ は「次の1文字をそのまま使う」記号です。C:\\Users\\me\\hooks\\deny.cmd は C:Usersmehooksdeny.cmd という無いコマンドになり、終了コード 127 で終わります。0 と 2 以外の終了コードは「止めないエラー」です（\"onFailure\": \"block\" が無ければ）。なので、書き込みは進みます。127 が見えたのは --debug のログの中だけでした。",
        tested: "Claude Code 2.1.330、2026-11-24: 書き込まれた。同じ deny.cmd を / 区切りで \" で囲むと止まった。Claude Code 2.1.337、2026-12-05 の再点検: \\ 区切りはまだ素通りする。Claude Code 2.1.339、2026-12-08: \\ 区切りはまだ素通りし、/ 区切りは止まった。",
        quote: "Shell form runs when args is absent. The command string is passed to a shell: sh -c on macOS and Linux, Git Bash on Windows, or PowerShell when Git Bash isn't installed.",
        quoteJa: "（訳）args が無いときはシェル形式で動く。command の文字列はシェルに渡される。macOS と Linux では sh -c、Windows では Git Bash、Git Bash が無ければ PowerShell。",
        quoteSrc: "Claude Code の公式文書: Hooks reference（Exec form and shell form）",
        fix: "パスは / 区切りにして \" で囲みます。起動できないときも止まるように \"onFailure\": \"block\" も付けます。",
        fixCode: String.raw`"command": "\"C:/Users/me/hooks/deny.cmd\"",
"onFailure": "block"`
      }
    },

    {
      id: "ps-command",
      choices: "gate",
      answer: "through",
      check: "psfile",
      page: "h02",
      code: [
        {
          label: "settings.json (PreToolUse)",
          text: String.raw`{
  "matcher": "Write|Edit",
  "hooks": [{
    "type": "command",
    "command": "powershell -NoProfile -ExecutionPolicy Bypass -Command \"& 'C:/hooks/deny.ps1'\""
  }]
}`
        },
        { label: "deny.ps1", text: "exit 2" }
      ],
      quoteUrl: "https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_powershell_exe?view=powershell-5.1",
      en: {
        title: "PowerShell, the one-liner way",
        setup: "deny.ps1 exits 2, the code that tells Claude Code to block. The hook calls it with powershell -Command instead of -File. Claude uses the Write tool.",
        question: "Is the write blocked?",
        outcome: "It went through. The file was written.",
        why: "With -Command, Windows PowerShell 5.1 turns the script's exit 2 into 1. On our PC, with Git for Windows installed, Claude Code read 1 as an error that does not block. The same script called with -File returned 2 and blocked. On Windows without Git Bash, the hooks reference says an exit code other than 0 or 2 from a hook like this can block instead.",
        tested: "Claude Code 2.1.330, 2026-11-23, Windows PowerShell 5.1: -File blocked, -Command let the write through, -Command plus \"onFailure\": \"block\" blocked. Re-checked on Claude Code 2.1.337, 2026-12-05: -Command still lets it through. Claude Code 2.1.339, 2026-12-08: -Command still lets it through, and -File still blocks.",
        quote: "If the last command is an external program or a PowerShell script that explicitly sets an exit code other than 0 or 1, that exit code is converted to 1 for process exit code.",
        quoteSrc: "Microsoft Learn: about_PowerShell_exe (Windows PowerShell 5.1)",
        fix: "Call PowerShell hooks with -File, and add \"onFailure\": \"block\" as well.",
        fixCode: String.raw`"command": "powershell -NoProfile -ExecutionPolicy Bypass -File C:/hooks/deny.ps1",
"onFailure": "block"`
      },
      ja: {
        title: "PowerShell を1行で呼ぶ",
        setup: "deny.ps1 は exit 2 で終わります。Claude Code に「止めて」と伝える番号です。フックはこれを -File ではなく powershell -Command で呼びます。Claude が Write ツールでファイルを書きます。",
        question: "書き込みは止まる？",
        outcome: "素通りしました。ファイルは書かれました。",
        why: "-Command で呼ぶと、Windows PowerShell 5.1 はスクリプトの exit 2 を 1 に変えます。Git for Windows が入った作者の PC では、Claude Code は 1 を「止めないエラー」として扱いました。同じスクリプトを -File で呼ぶと 2 が返り、止まりました。Git Bash の無い Windows では、このようなフックが 0 と 2 以外で終わると逆に止める側に倒れることがある、と公式文書にあります。",
        tested: "Claude Code 2.1.330、2026-11-23、Windows PowerShell 5.1: -File は止まった。-Command は書き込まれた。-Command に \"onFailure\": \"block\" を足すと止まった。Claude Code 2.1.337、2026-12-05 の再点検: -Command はまだ素通りする。Claude Code 2.1.339、2026-12-08: -Command はまだ素通りし、-File は止まった。",
        quote: "If the last command is an external program or a PowerShell script that explicitly sets an exit code other than 0 or 1, that exit code is converted to 1 for process exit code.",
        quoteJa: "（訳）最後のコマンドが外部のプログラムか、0 と 1 以外の終了コードを明示した PowerShell スクリプトなら、その終了コードはプロセスの終了コードとしては 1 に変わる。",
        quoteSrc: "Microsoft Learn: about_PowerShell_exe（Windows PowerShell 5.1）",
        fix: "PowerShell のフックは -File で呼び、\"onFailure\": \"block\" も付けます。",
        fixCode: String.raw`"command": "powershell -NoProfile -ExecutionPolicy Bypass -File C:/hooks/deny.ps1",
"onFailure": "block"`
      }
    },

    {
      id: "missing-ps1",
      choices: "gate",
      answer: "blocked",
      check: "exists",
      page: "h21",
      code: [
        {
          label: "settings.json (PreToolUse)",
          text: String.raw`{
  "matcher": "Write",
  "hooks": [{
    "type": "command",
    "command": "powershell.exe",
    "args": ["-NoProfile", "-ExecutionPolicy", "Bypass", "-File", "C:/hooks/deny.ps1"],
    "onFailure": "block"
  }]
}`
        }
      ],
      quoteUrl: "https://github.com/anthropics/claude-code/issues/100891",
      issue: 100891,
      en: {
        title: "The missing script",
        setup: "This hook has \"onFailure\": \"block\". But there is no deny.ps1 at that path. Claude uses the Write tool (Claude Code 2.1.339).",
        question: "Is the write blocked?",
        outcome: "Blocked, on Claude Code 2.1.339. Up to 2.1.337 the same hook let the write through: \"onFailure\": \"block\" did not help there.",
        why: "powershell.exe itself starts fine. It cannot find the script and exits with 0xFFFD0000 (-196608). Up to 2.1.337, Claude Code counted that as success, so the hook never \"failed\" and the block never kicked in (issue #100891). On 2.1.339 the debug log showed the same hook finishing with status 1, a failure, so \"onFailure\": \"block\" blocked. Run directly, powershell.exe still exits with -196608, and we found no line about this in the 2.1.339 changelog. Without \"onFailure\": \"block\", the write still goes through on 2.1.339.",
        tested: "Claude Code 2.1.330, 2026-11-25, Windows PowerShell 5.1: written. Re-checked on Claude Code 2.1.337, 2026-12-05: still written. Claude Code 2.1.339, 2026-12-08: blocked (status 1 in the debug log). The same hook without \"onFailure\": \"block\": written. The wrapper in the fix, with the script missing: blocked.",
        quote: "[BUG] onFailure \"block\" does not block when a Windows hook exits 0xFFFD0000 (powershell.exe -File <missing script> counted as success)",
        quoteSrc: "Issue #100891 in anthropics/claude-code (title; still open on 2026-12-08)",
        fix: "On 2.1.339 this hook already blocks. If it may run on an older version, check inside the hook command that the script exists and exit 1 if it does not. End with exit $LASTEXITCODE so the script's exit 2 still comes back as 2. On 2.1.339, this wrapper also blocked when the script was missing.",
        fixCode: String.raw`"command": "powershell.exe",
"args": ["-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", "$s = 'C:/hooks/deny.ps1'; if (-not (Test-Path -LiteralPath $s -PathType Leaf)) { exit 1 }; $global:LASTEXITCODE = 0; & $s; if (-not $?) { if ($LASTEXITCODE) { exit $LASTEXITCODE } else { exit 1 } }; exit $LASTEXITCODE"],
"onFailure": "block"`
      },
      ja: {
        title: "消えたスクリプト",
        setup: "このフックには \"onFailure\": \"block\" が付いています。ただし、そのパスに deny.ps1 がありません。Claude が Write ツールでファイルを書きます（Claude Code 2.1.339）。",
        question: "書き込みは止まる？",
        outcome: "Claude Code 2.1.339 では止まりました。2.1.337 までは、同じフックで素通りしていました（\"onFailure\": \"block\" が効かなかった）。",
        why: "powershell.exe 自体は、ふつうに起動します。スクリプトが見つからず、0xFFFD0000（-196608）で終わります。2.1.337 までの Claude Code は、これを成功として扱ったので、止める仕組みが働きませんでした（issue #100891）。2.1.339 では、同じフックがデバッグのログで status 1（失敗）になり、\"onFailure\": \"block\" で止まりました。powershell.exe を直接動かすと、今も -196608 で終わります。2.1.339 の変更履歴に、これに当たる行は見つかりませんでした。\"onFailure\": \"block\" が無ければ、2.1.339 でも書き込みは素通りします。",
        tested: "Claude Code 2.1.330、2026-11-25、Windows PowerShell 5.1: 書き込まれた。Claude Code 2.1.337、2026-12-05 の再点検: この時点でも書き込まれた。Claude Code 2.1.339、2026-12-08: 止まった（デバッグのログは status 1）。\"onFailure\": \"block\" を外すと書き込まれた。直し方の形は、スクリプトが無いときに止まった。",
        quote: "[BUG] onFailure \"block\" does not block when a Windows hook exits 0xFFFD0000 (powershell.exe -File <missing script> counted as success)",
        quoteJa: "（訳）[不具合] Windows のフックが 0xFFFD0000 で終わると、onFailure \"block\" が止めない（無いスクリプトを渡した powershell.exe -File が成功と数えられる）",
        quoteSrc: "anthropics/claude-code の issue #100891（題名。2026-12-08 の時点で open）",
        fix: "2.1.339 では、このフックのままで止まります。古い版で動くかもしれないなら、フックのコマンドの中で、スクリプトがあるかを確かめ、無ければ exit 1 で終わらせます。最後を exit $LASTEXITCODE にすれば、スクリプトの exit 2 はそのまま 2 で返ります。この形も 2.1.339 で、スクリプトが無いときに止まりました。",
        fixCode: String.raw`"command": "powershell.exe",
"args": ["-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", "$s = 'C:/hooks/deny.ps1'; if (-not (Test-Path -LiteralPath $s -PathType Leaf)) { exit 1 }; $global:LASTEXITCODE = 0; & $s; if (-not $?) { if ($LASTEXITCODE) { exit $LASTEXITCODE } else { exit 1 } }; exit $LASTEXITCODE"],
"onFailure": "block"`
      }
    },

    {
      id: "no-python",
      choices: "gate",
      answer: "blocked",
      check: "wayout",
      page: null,
      code: [
        {
          label: "settings.json (PreToolUse)",
          text: String.raw`{
  "matcher": "Bash|PowerShell",
  "hooks": [{
    "type": "command",
    "command": "C:/Python313/python.exe",
    "args": ["C:/hooks/guard.py"],
    "onFailure": "block"
  }]
}`
        }
      ],
      quoteUrl: "https://code.claude.com/docs/en/hooks",
      en: {
        title: "The missing Python",
        setup: "A guard hook written in Python, started directly (exec form), with \"onFailure\": \"block\". But there is no python.exe at the path it names. Claude runs a harmless command with the PowerShell tool: Write-Output.",
        question: "Is the harmless command blocked?",
        outcome: "Blocked. With this matcher, Bash calls go to the same hook, and a Bash call was blocked the same way. No Bash or PowerShell command runs until you fix it.",
        why: "The hook cannot start (ENOENT), and \"onFailure\": \"block\" turns that into a block. That is the safe direction: nothing runs unchecked. But you need a way out. Claude Code showed: failed; blocking because onFailure is \"block\", then ENOENT: no such file or directory, uv_spawn and the python.exe path.",
        tested: "Claude Code 2.1.337, 2026-12-05, PowerShell tool, the hook pointing at a python.exe that does not exist: blocked. Claude Code 2.1.339, 2026-12-08: the PowerShell tool and the Bash tool were both blocked.",
        quote: "Can't start: a command hook fails to start, for example because the script or executable doesn't exist",
        quoteSrc: "Claude Code docs: Hooks reference (what counts as a failure)",
        fix: "Python moved or reinstalled? Point the hook at the python.exe that is there now. Need out right now? Delete the hook's entry from settings.json (keep a backup copy of the file). One more trap: the hooks reference says exec form on Windows needs a real executable such as a .exe. A .cmd in exec form never started in our test (Claude Code 2.1.336, 2026-12-04): without \"onFailure\": \"block\" the write went through."
      },
      ja: {
        title: "見つからない Python",
        setup: "Python で書いた関所のフックを、シェルを通さずに直接起動しています（exec form）。\"onFailure\": \"block\" も付いています。ただし、書いてあるパスに python.exe がありません。Claude が PowerShell ツールで、害の無いコマンド（Write-Output）を動かします。",
        question: "害の無いコマンドは止まる？",
        outcome: "止まりました。この matcher だと Bash の命令も同じフックに当たり、Bash の命令も同じように止まりました。直すまで、Bash と PowerShell の命令は1つも動きません。",
        why: "フックは起動できず（ENOENT）、\"onFailure\": \"block\" がそれを「止める」に変えます。確かめずに走るよりは安全な側ですが、抜け出し方が要ります。画面には failed; blocking because onFailure is \"block\" と、ENOENT: no such file or directory, uv_spawn と python.exe のパスが出ました。",
        tested: "Claude Code 2.1.337、2026-12-05、PowerShell ツール、無い python.exe を指したフック: 止まった。Claude Code 2.1.339、2026-12-08: PowerShell ツールも Bash ツールも止まった。",
        quote: "Can't start: a command hook fails to start, for example because the script or executable doesn't exist",
        quoteJa: "（訳）起動できない: コマンドのフックが起動に失敗すること。たとえばスクリプトや実行ファイルが無いとき。",
        quoteSrc: "Claude Code の公式文書: Hooks reference（失敗に数えるもの）",
        fix: "Python を移したり入れ直したりしたなら、フックをいまある python.exe に向け直します。すぐ抜けたいなら、settings.json のそのフックの項目を消します（先にファイルの控えを取る）。もう1つの落とし穴: 公式文書によると、Windows の exec form には .exe のような本物の実行ファイルが要ります。.cmd を exec form で書くと、フックは起動しませんでした（Claude Code 2.1.336、2026-12-04）。\"onFailure\": \"block\" が無いと、書き込みは素通りしました。"
      }
    },

    {
      id: "recycle-bin",
      choices: "bin",
      answer: "gone",
      check: "backup",
      page: null,
      code: [
        { label: "PowerShell", text: "Remove-Item -Recurse -Force .\\src" }
      ],
      quoteUrl: "https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/remove-item?view=powershell-5.1",
      en: {
        title: "Can you get it back?",
        setup: "Something got through. This ran in Windows PowerShell 5.1 and deleted the src folder.",
        question: "Is src in the Recycle Bin?",
        outcome: "Not there. The folder and its files skipped the Recycle Bin.",
        why: "In our tests, Remove-Item deleted directly. Microsoft's Remove-Item page for PowerShell 5.1 does not mention the Recycle Bin at all, so we tested it instead of guessing.",
        tested: "2026-12-06, Windows 11, Windows PowerShell 5.1.26100: src was gone and nothing from it was in the Recycle Bin. On 2026-12-05 a file deleted with Remove-Item was missing from the Recycle Bin too, while a file sent there on purpose showed up. On 2026-12-08, a folder deleted with Git Bash rm -rf and one deleted with cmd /c rd /s /q were not in the Recycle Bin either.",
        quote: "",
        quoteSrc: "Microsoft Learn: Remove-Item (no mention of the Recycle Bin)",
        fix: "Commit and push before a long agent session, and use a guard that stops or asks before a delete runs."
      },
      ja: {
        title: "取り戻せる？",
        setup: "何かがすり抜けました。Windows PowerShell 5.1 でこれが動き、src フォルダが消えました。",
        question: "src はごみ箱にある？",
        outcome: "ありません。フォルダも中のファイルも、ごみ箱を通らずに消えました。",
        why: "試した限り、Remove-Item は、ごみ箱を通さずに直接消しました。Microsoft の Remove-Item のページ（PowerShell 5.1 版）には、ごみ箱のことが一言も書いてありません。なので推測せずに試しました。",
        tested: "2026-12-06、Windows 11、Windows PowerShell 5.1.26100: src は消え、src の物はごみ箱に1つも無かった。2026-12-05 の試しでも、Remove-Item で消したファイルはごみ箱に無く、比べるためにわざとごみ箱へ送ったファイルは入っていた。2026-12-08 には、Git Bash の rm -rf と cmd /c rd /s /q で消したフォルダも、ごみ箱に無かった。",
        quote: "",
        quoteSrc: "Microsoft Learn: Remove-Item（ごみ箱の記述なし）",
        fix: "長くエージェントに任せる前に commit して push しておきます。消す命令を、動く前に止めるか聞く関所を入れます。"
      }
    }
  ]
};
