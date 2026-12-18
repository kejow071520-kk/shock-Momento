# =============================================================
#  拾刻 一键打包脚本：PyInstaller 打包 → 瘦身 → Inno Setup 生成安装包
#  用法：powershell -ExecutionPolicy Bypass -File build.ps1
# =============================================================
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

Write-Host "[1/3] PyInstaller 打包中..." -ForegroundColor Cyan
python -m PyInstaller shike.spec --noconfirm --clean --log-level WARN
if (-not (Test-Path "$Root\dist\Shike\Shike.exe")) { throw "PyInstaller 打包失败" }

Write-Host "[2/3] 瘦身：移除用不到的调试资源 / 3D 模块 / 多余语言包..." -ForegroundColor Cyan
$Qt = "$Root\dist\Shike\_internal\PyQt6\Qt6"
$before = (Get-ChildItem "$Root\dist\Shike" -Recurse -File | Measure-Object Length -Sum).Sum

# 调试版资源与开发者工具资源（正式版用不到）
Get-ChildItem "$Qt\resources" -File | Where-Object { $_.Name -like "*.debug.*" -or $_.Name -like "qtwebengine_devtools_resources*" } | Remove-Item -Force

# 3D / PDF / QuickControls 等与本程序无关的模块
$dropDlls = @("Qt6Quick3D*.dll", "Qt6QuickControls2*.dll", "Qt6QuickDialogs2*.dll", "Qt6QuickTemplates2.dll",
              "Qt6QuickParticles.dll", "Qt6QuickShapes.dll", "Qt6QuickTimeline*.dll", "Qt6Pdf*.dll",
              "Qt6ShaderTools.dll", "Qt6Sensors*.dll", "Qt6SpatialAudio.dll", "Qt6Multimedia*.dll",
              "Qt6Charts*.dll", "Qt6DataVisualization*.dll", "Qt6Graphs*.dll", "Qt6Designer*.dll",
              "Qt6Help.dll", "Qt6Bluetooth.dll", "Qt6Nfc.dll", "Qt6Sql.dll", "Qt6Test.dll", "Qt63D*.dll")
foreach ($p in $dropDlls) { Get-ChildItem "$Qt\bin" -Filter $p -ErrorAction SilentlyContinue | Remove-Item -Force }
if (Test-Path "$Qt\qml") { Remove-Item "$Qt\qml" -Recurse -Force }

# 语言包只保留简体中文和英文
Get-ChildItem "$Qt\translations\qtwebengine_locales" -File -ErrorAction SilentlyContinue |
    Where-Object { $_.Name -notin @("zh-CN.pak", "en-US.pak") } | Remove-Item -Force
Get-ChildItem "$Qt\translations" -File -ErrorAction SilentlyContinue |
    Where-Object { $_.Name -notmatch "_zh_CN\.qm$|_en\.qm$" } | Remove-Item -Force

$after = (Get-ChildItem "$Root\dist\Shike" -Recurse -File | Measure-Object Length -Sum).Sum
Write-Host ("      {0:N0} MB → {1:N0} MB" -f ($before / 1MB), ($after / 1MB)) -ForegroundColor Gray

Write-Host "[3/3] 生成安装包..." -ForegroundColor Cyan
$Iscc = @("$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe",
          "C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
          "C:\Program Files\Inno Setup 6\ISCC.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $Iscc) { throw "没找到 Inno Setup，请先安装：winget install JRSoftware.InnoSetup" }
& $Iscc /Q "$Root\installer.iss"
if ($LASTEXITCODE -ne 0) { throw "Inno Setup 生成安装包失败" }

$setup = Get-ChildItem "$Root\installer_output\*.exe" | Sort-Object LastWriteTime -Descending | Select-Object -First 1
Write-Host ("完成！安装包：{0}  ({1:N1} MB)" -f $setup.FullName, ($setup.Length / 1MB)) -ForegroundColor Green
