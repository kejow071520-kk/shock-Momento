# 拾刻 (SHIKE 2.0) · Windows 桌面定时备忘插件

只记十条，件件算数。青绿主色 + 点击荧光绿 Q 弹反馈，支持桌面悬浮、开机自启与到点窗口物理震动。

## 下载安装

安装包发布在本仓库的 **Releases** 页面：**[下载 Shike_Setup_v2.0.0.exe](https://github.com/kejow071520-kk/shock-Momento/releases/download/v2.0.0/Shike_Setup_v2.0.0.exe)**（约 88 MB，对方电脑**不需要装 Python**）。

- 双击安装，全中文向导，**不需要管理员权限**
- 安装时可勾选「桌面图标」「开机自动启动」
- 卸载：开始菜单 →「卸载 拾刻」，或 Windows 设置 → 应用
- 每个人的记录存在自己电脑的 `%APPDATA%\Shike` 里；出问题时可以看这里的 `crash.log`

### 修改代码后重新打包

```powershell
powershell -ExecutionPolicy Bypass -File build.ps1
```

生成好的安装包在 `installer_output\拾刻_Setup_v2.0.0.exe`。

需要：Python + PyQt6 + PyInstaller，以及 Inno Setup 6（`winget install JRSoftware.InnoSetup`）。
版本号在 `installer.iss` 的 `MyAppVersion` 里改。

## 快速使用

1. **放到桌面 + 开启开机自启（推荐）**
   双击运行 `一键放到桌面.bat`：
   - 自动在 Windows 桌面创建带专属青绿色立体图标的 **「拾刻」** 快捷方式
   - 自动开启 Windows 开机自启（每次开机在右上角 Q 弹浮现桌面悬浮挂件）
   - 立刻启动插件

2. **直接无黑框启动**
   双击 `启动拾刻.vbs` 即可直接运行（无命令行黑框）。

## 核心功能

- **桌面悬浮小组件**：点击顶栏「悬浮挂件」收起为常驻桌面卡片，可自由拖动位置，**双击挂件任意处**立刻 Q 弹展开主记录面板。
- **严格 10 条记录限制**：本地自动保存至 `data/shike_data.json`，满 10 条后须先删除旧记录才能新增。
- **定时提醒 + 窗口物理震动**：支持快捷设定（1分后 / 15分后 / 1小时后 / 今晚21:00 / 自定义）；到点自动将窗口拉到最前、高频物理震动窗口并播放清脆铃声，可一键「推迟 5 分钟」。
- **开机自启与托盘常驻**：在界面右上角「偏好设置」或右下角系统托盘右键菜单中，可随时开关「开机自动启动」「桌面置顶」「提示音」。
