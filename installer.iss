; =============================================================
;  拾刻 (SHIKE) 2.0 · Windows 安装包脚本 (Inno Setup 6)
;  免管理员权限安装 · 桌面图标 · 开机自启 · 自带卸载
; =============================================================

#define MyAppName "拾刻"
#define MyAppNameEn "Shike"
#define MyAppVersion "2.0.0"
#define MyAppPublisher "拾刻 SHIKE"
#define MyAppExeName "Shike.exe"

[Setup]
AppId={{8E6A3C1B-5F2D-4C7A-9B1E-5A1CE0000020}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\{#MyAppNameEn}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
; 默认只给当前用户安装，朋友电脑不需要管理员权限
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=installer_output
OutputBaseFilename=拾刻_Setup_v{#MyAppVersion}
SetupIconFile=assets\shike.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName} · 桌面定时备忘
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=force
RestartApplications=no

[Languages]
Name: "chs"; MessagesFile: "ChineseSimplified.isl"

[Tasks]
Name: "desktopicon"; Description: "在桌面创建「拾刻」图标"; GroupDescription: "附加选项："
Name: "autostart"; Description: "开机自动启动（每次开电脑自动浮现在桌面右上角）"; GroupDescription: "附加选项："

[Files]
Source: "dist\Shike\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\卸载 {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "ShikeDesktopNotes"; ValueData: """{app}\{#MyAppExeName}"" --startup"; Flags: uninsdeletevalue; Tasks: autostart

[Run]
Filename: "{app}\{#MyAppExeName}"; Parameters: "--widget"; Description: "立即启动拾刻"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{cmd}"; Parameters: "/C taskkill /IM {#MyAppExeName} /F"; Flags: runhidden; RunOnceId: "KillShike"

[UninstallDelete]
Type: filesandordirs; Name: "{app}"

[Code]
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  // 卸载时同时清理开机自启项（即使用户是在程序里手动开启的）
  if CurUninstallStep = usPostUninstall then
    RegDeleteValue(HKEY_CURRENT_USER, 'Software\Microsoft\Windows\CurrentVersion\Run', 'ShikeDesktopNotes');
end;
