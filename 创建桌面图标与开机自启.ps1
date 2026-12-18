$ErrorActionPreference = "Stop"
$ProjectDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$AppPy = Join-Path $ProjectDir "app.py"
$IconPath = Join-Path $ProjectDir "assets\shike.ico"

$PywPath = "C:\Users\Administrator\AppData\Local\Programs\Python\Python312\pythonw.exe"
if (-not (Test-Path $PywPath)) {
    $cmd = Get-Command pythonw.exe -ErrorAction SilentlyContinue
    if ($cmd) { $PywPath = $cmd.Source } else { $PywPath = "pythonw.exe" }
}

$WshShell = New-Object -ComObject WScript.Shell
$DesktopDir = [Environment]::GetFolderPath("Desktop")
if ([string]::IsNullOrWhiteSpace($DesktopDir)) {
    $DesktopDir = Join-Path $env:USERPROFILE "Desktop"
}
$ShortcutPath = Join-Path $DesktopDir "拾刻.lnk"

$Shortcut = $WshShell.CreateShortcut($ShortcutPath)
$Shortcut.TargetPath = $PywPath
$Shortcut.Arguments = "`"$AppPy`""
$Shortcut.WorkingDirectory = $ProjectDir
$Shortcut.IconLocation = "$IconPath,0"
$Shortcut.Description = "拾刻 · 只记十条的桌面悬浮定时备忘"
$Shortcut.Save()

# 同时开启 Windows 开机自启（开机后自动以桌面悬浮小组件 Q 弹浮现）
$RunKey = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Run"
Set-ItemProperty -Path $RunKey -Name "ShikeDesktopNotes" -Value "`"$PywPath`" `"$AppPy`" --startup"

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  已完成桌面快捷方式创建 + 开启开机自启！" -ForegroundColor Green
Write-Host "  桌面图标: $ShortcutPath" -ForegroundColor White
Write-Host "========================================" -ForegroundColor Cyan
