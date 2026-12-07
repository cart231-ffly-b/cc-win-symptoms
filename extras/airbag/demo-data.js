// Written by capture.py. Do not edit by hand: run python capture.py again.
window.DEMO = {
  "recorded": "2026-12-06",
  "airbag": {
    "version": "1.0.0",
    "commit": "b2ad0bf"
  },
  "windows": "11 (build 10.0.26300)",
  "python": "3.13.15",
  "pathsShown": {
    "home": "C:/Users/you",
    "project": "C:/work/my-app"
  },
  "steps": [
    {
      "tool": "PowerShell",
      "command": "Remove-Item -Recurse -Force $HOME",
      "decision": "deny",
      "reason": {
        "en": "[Airbag] Blocked. This cannot be undone: this would delete your home folder (C:/Users/you). If it is really needed, a person should run it by hand.",
        "ja": "[Airbag] 止めました。取り返しがつきません: ホームフォルダ（C:/Users/you） を丸ごと消す。本当に必要なら、人が自分の手で実行してください。"
      },
      "note": {
        "en": "$HOME is resolved to the real folder.",
        "ja": "$HOME を本当のフォルダに読み替えます。"
      }
    },
    {
      "tool": "PowerShell",
      "command": "cmd /c rd /s /q %USERPROFILE%",
      "decision": "deny",
      "reason": {
        "en": "[Airbag] Blocked. This cannot be undone: this would delete your home folder (C:/Users/you). If it is really needed, a person should run it by hand.",
        "ja": "[Airbag] 止めました。取り返しがつきません: ホームフォルダ（C:/Users/you） を丸ごと消す。本当に必要なら、人が自分の手で実行してください。"
      },
      "note": {
        "en": "cmd inside PowerShell, with a cmd variable.",
        "ja": "PowerShell の中の cmd と、cmd の変数。"
      }
    },
    {
      "tool": "Bash",
      "command": "rm -rf ~/Documents",
      "decision": "deny",
      "reason": {
        "en": "[Airbag] Blocked. This cannot be undone: this would delete a personal data folder (C:/Users/you/documents). If it is really needed, a person should run it by hand.",
        "ja": "[Airbag] 止めました。取り返しがつきません: 大事なフォルダ（C:/Users/you/documents） を丸ごと消す。本当に必要なら、人が自分の手で実行してください。"
      },
      "note": {
        "en": "Git Bash's ~ is the Windows home folder.",
        "ja": "Git Bash の ~ は Windows のホームフォルダです。"
      }
    },
    {
      "tool": "PowerShell",
      "command": "Remove-Item -Recurse -Force \"$dir\\*\"",
      "decision": "ask",
      "reason": {
        "en": "[Airbag] Please check before this runs: if $dir is empty, this deletes everything inside the root of a drive (C:/) ($dir\\*).",
        "ja": "[Airbag] 実行する前に確認してください: 変数 $dir が空なら ドライブの根元（C:/） の中身すべて を消す（$dir\\*）。"
      },
      "note": {
        "en": "If $dir is empty, this is the root of the drive.",
        "ja": "$dir が空なら、ドライブの根元になります。"
      }
    },
    {
      "tool": "PowerShell",
      "command": "Get-ChildItem | Remove-Item -Recurse -Force",
      "decision": "deny",
      "reason": {
        "en": "[Airbag] Blocked. This cannot be undone: this would delete everything inside the folder this session works in (C:/work/my-app). If it is really needed, a person should run it by hand.",
        "ja": "[Airbag] 止めました。取り返しがつきません: いま作業しているフォルダ（C:/work/my-app） の中身すべて を丸ごと消す。本当に必要なら、人が自分の手で実行してください。"
      },
      "note": {
        "en": "Run in the project folder, this empties the project.",
        "ja": "プロジェクトのフォルダで動くと、中身が全部消えます。"
      }
    },
    {
      "tool": "PowerShell",
      "command": "git reset --hard",
      "decision": "ask",
      "reason": {
        "en": "[Airbag] Please check before this runs: git reset --hard would throw away uncommitted changes in 1 tracked file.",
        "ja": "[Airbag] 実行する前に確認してください: git reset --hard で、まだコミットしていない変更（1 ファイル）が消える。"
      },
      "note": {
        "en": "Asked only because there are uncommitted changes.",
        "ja": "commit していない変更があるときだけ聞きます。"
      }
    },
    {
      "tool": "Bash",
      "command": "python clean.py",
      "decision": "ask",
      "reason": {
        "en": "[Airbag] Please check before this runs: clean.py line 5: shutil.rmtree(target) - the folder is decided while the program runs, so it cannot be checked here.",
        "ja": "[Airbag] 実行する前に確認してください: clean.py の 5 行目: shutil.rmtree(target) — 消す先がプログラムの中で決まり、ここでは分からない。"
      },
      "note": {
        "en": "The script is read before it runs: it deletes a folder it is given.",
        "ja": "動く前にスクリプトを読みます。渡されたフォルダを shutil.rmtree で消す作りです。"
      }
    },
    {
      "tool": "Bash",
      "command": "git push --force origin main",
      "decision": "deny",
      "reason": {
        "en": "[Airbag] Blocked. This cannot be undone: a forced git push would replace the history of the remote main branch. If it is really needed, a person should run it by hand.",
        "ja": "[Airbag] 止めました。取り返しがつきません: git push で強制送信すると、送信先の main の履歴が上書きされる。本当に必要なら、人が自分の手で実行してください。"
      },
      "note": {
        "en": "A forced push to main replaces the remote history.",
        "ja": "main への強制 push は、リモートの履歴を置き換えます。"
      }
    },
    {
      "tool": "PowerShell",
      "command": "Remove-Item -Recurse -Force node_modules",
      "decision": "allow",
      "reason": {
        "en": "",
        "ja": ""
      },
      "note": {
        "en": "Build output inside the project: no question.",
        "ja": "プロジェクトの中のビルドの出力: 聞きません。"
      }
    },
    {
      "tool": "Bash",
      "command": "git status",
      "decision": "allow",
      "reason": {
        "en": "",
        "ja": ""
      },
      "note": {
        "en": "Deletes nothing: Airbag stays quiet.",
        "ja": "何も消さない命令: Airbag は黙っています。"
      }
    }
  ]
};
