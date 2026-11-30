# PowerShell Gallery への公開

1. リポジトリのルートで `python build.py` を実行します（`gallery/CCDoctor.ps1` が作り直されます）。
2. <https://www.powershellgallery.com/account/apikeys> で API キーを作ります。Scopes は「Push new packages and package versions」、Glob Pattern は `CCDoctor` にします。
3. 次を実行し、聞かれたら API キーを貼ります。キーは画面に表示されず、保存もされません。

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File gallery/publish-gallery.ps1
```

Windows PowerShell 5.1 に付いている PowerShellGet 1.0.0.1 では、初回に NuGet を入れるかを聞かれます。Y で進めます。

## 公開後のインストールと実行

```powershell
Install-Script CCDoctor
CCDoctor.ps1
```
