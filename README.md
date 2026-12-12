# Antigravity 2.0 简体中文一键汉化工具

为 Windows 版 **Google Antigravity 2.0**（已实测适配 `v2.40.0` 及后续自动更新版本）提供无侵入、可逆的简体中文界面汉化。

## 汉化范围

1. **Hub 前端 React 界面（实时 DOM 汉化）**：通过 `dist/preload.js` 注入 React-safe 翻译引擎，内置 **1,487 条精准中文词条 + 47 条动态模式规则**，覆盖左侧边栏、对话管理、项目/工作区、Settings 全量设置项、权限审批、MCP 服务器、Skills/Rules/Plugins/Hooks、子智能体、后台任务、自动化、终端/Git 变更面板、内置浏览器与 PDF 预览工具栏。
2. **Electron 壳层界面**：汉化应用菜单、系统托盘、窗口控制提示及 WSL 初始化页面。
3. **安全保护**：不修改 `language_server.exe` 与 `Antigravity.exe`；翻译引擎自动跳过代码块、终端、编辑器、输入框内容与 Markdown 对话正文，且不增删任何 React DOM 节点。

## 使用方法

### 1. 应用汉化
克隆本仓库后，直接双击运行 [一键汉化.bat](./一键汉化.bat)（或在 PowerShell 中运行 `./apply_zh_patch.ps1`）：
- 自动基于本机当前安装的官方 `app.asar` 现场构建汉化补丁并校验 V8 语法；
- 自动关闭当前运行中的 Antigravity 并等待文件锁释放；
- 自动备份当前版本官方原版到 `resources\app.asar.orig.<版本>.<哈希>.bak`；
- 应用汉化补丁并自动重新启动 Antigravity。

### 2. 界面内热切换中英文
在 Antigravity 界面中按 **`Ctrl + Alt + L`** 或 **`Alt + Shift + L`**，可随时在「简体中文」与「English 原版」之间即时切换（自动记住偏好）。

### 3. 一键还原官方英文原版
双击运行 [一键还原英文原版.bat](./一键还原英文原版.bat)（或在 PowerShell 中运行 `./restore_official.ps1`），即可无损恢复官方原版 `app.asar` 并重启。

### 4. Antigravity 官方更新后
官方自动更新会覆盖 `app.asar`。重新双击 [一键汉化.bat](./一键汉化.bat) 即可——脚本按 `app.asar` SHA-256 哈希自动检测更新，并调用 `patch_electron.py` 为新版本现场重新生成匹配补丁。

### 5. 自定义补充词条
直接编辑 `dict_zh.json`，然后运行 `python3 patch_electron.py` 重新构建补丁，再运行 `一键汉化.bat`。
