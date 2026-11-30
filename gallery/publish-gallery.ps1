# CCDoctor.ps1 を PowerShell Gallery に出す。API キーは画面に出さずに聞き、どこにも保存しない。
# 使い方: powershell -NoProfile -ExecutionPolicy Bypass -File gallery/publish-gallery.ps1
$ErrorActionPreference = 'Stop'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$script = Join-Path $PSScriptRoot 'CCDoctor.ps1'

$info = Test-ScriptFileInfo -Path $script
Write-Host ("出すもの: {0} {1}（作者 {2}）" -f $info.Name, $info.Version, $info.Author)

$sec = Read-Host -AsSecureString 'PowerShell Gallery の API キーを貼って Enter（文字は表示されません）'
$ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec)
try { $key = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr) }
finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr) }
if ([string]::IsNullOrWhiteSpace($key)) {
    Write-Host 'キーが空なので、何も出さずに終わります。'
    exit 1
}

Write-Host '出しています。「NuGet を入れますか」と聞かれたら Y で進めてください。'
try {
    Publish-Script -Path $script -NuGetApiKey $key.Trim()
} catch {
    Write-Host ('出せませんでした: ' + $_.Exception.Message)
    exit 1
} finally {
    $key = $null
}
Write-Host ('出しました: https://www.powershellgallery.com/packages/{0}/{1}' -f $info.Name, $info.Version)
exit 0
