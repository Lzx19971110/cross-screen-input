# 跨屏输入

手机当无线麦克风，电脑任意输入框光标处直接出字。

不需要额外买麦克风，手机和电脑在同一个 Wi-Fi 下，手机点一下按钮、对着手机说话，文字就出现在电脑光标处。无账号、无遥测、无中继服务器，代码全部可读，只把音频发给 DeepSeek 官方语音识别接口换文字。

## 功能

- 手机浏览器大圆按钮触发（可添加到主屏幕，像一个 App 图标）
- 电脑热键 `Alt+S` 触发
- 屏幕底部红绿灯浮标：红灯待命，绿灯听写中
- 自动断句、转写，自动粘贴到当前前台输入框并回车（`--no-enter` 可只粘贴不回车）
- 一次听一句，说完自动回待命

## 流程

```
手机 MicYou App（Wi-Fi）
  → 电脑 MicYou 服务写入虚拟麦克风 Steam Streaming Microphone
  → voice_type.py 录默认麦克风（16k 单声道）
  → EnergyVAD 断句（开口 90ms 开始，静音 1.5s 结束，单句最长 110s）
  → DeepSeek ASR 转文字
  → 剪贴板粘贴到当前前台输入框 + 回车
  → 红绿灯回红灯待命
```

触发方式：

```
手机按钮 / 主屏幕图标 → HTTP :8765 ─┐
电脑按 Alt+S ───────────────────────┴→ 走上面同一条流程
```

## 文件

- `voice_type.py`：主程序（热键、手机按钮网页、红绿灯浮标、粘贴回车）
- `voice_mcp.py`：录音、断句调用、读取 DeepSeek Key
- `local_vad.py`：Energy VAD 断句
- `local_stt.py`：DeepSeek ASR 转写
- `手机语音按钮.html`：手机按钮页（改成电脑 IP 后可发给手机打开）
- `icon.png`：手机图标
- `requirements.txt`：Python 依赖
- `install.ps1`：Windows 一键安装脚本
- `AGENTS.md` / `CLAUDE.md`：给 AI 助手看的环境说明、安装步骤和排障表
- `README.md`：本说明

## 环境要求

- Windows 10/11（Windows 11 + Python 3.13 实测）
- Python 3.10+（需要自带 tkinter）
- 手机和电脑安装 MicYou（手机端把声音通过 Wi-Fi 发给电脑，电脑端写入虚拟麦克风）
- DeepSeek API Key：在 platform.deepseek.com 申请，按用量计费

## 安装

一键安装（PowerShell）：

```powershell
powershell -ExecutionPolicy Bypass -File .\install.ps1 -ApiKey "你的Key"
```

国内网络可加 `-PipIndex https://pypi.tuna.tsinghua.edu.cn/simple`。也可以手动安装：

```bash
pip install -r requirements.txt
python voice_type.py --check
```

看到 `ok: key and mic ready` 说明环境和麦克风就绪。

配置 DeepSeek Key 二选一：

1. 设置环境变量 `DEEPSEEK_API_KEY`
2. 在程序目录新建 `deepseek_key.txt`，内容只写 Key（不要提交到 git）

配置 MicYou：

1. 电脑端选 Wi-Fi 模式，绑定本机局域网 IP（如 `192.168.1.100`），端口 `8554`
2. 电脑端输出设备设为 `Steam Streaming Microphone`
3. 把 Windows 默认输入设备也设为 `Steam Streaming Microphone`
4. 手机 MicYou 填电脑 IP 和端口连接

配置手机按钮：

1. 手机浏览器直接打开 `http://电脑IP:8765/`，浏览器菜单里选“添加到主屏幕”或“安装应用”
2. 或者把 `手机语音按钮.html` 里的 `PC` 地址改成电脑 IP，发给手机打开（会自动跳到在线页）再添加到主屏幕

启动：

```bash
pythonw voice_type.py
```

使用 `pythonw` 可以无窗口常驻后台。可以在开始菜单或“启动”文件夹创建快捷方式；给启动参数加 `--arm` 表示启动后直接听一句。

## 使用

1. 点一下电脑上要输入的地方
2. 按 `Alt+S` 或点手机桌面上的“语音输入”图标，底部红灯变绿
3. 说话，停顿 1.5 秒自动断句并粘贴回车，说完自动回红灯
4. `python voice_type.py --no-enter` 只粘贴不自动回车
5. 日志在程序目录 `voice_type.log`

修改热键：`voice_type.py` 里 `HOTKEY = (win32con.VK_MENU, ord("S"))`（`VK_MENU` 是 Alt）。

## 隐私与费用

- 音频只发给 DeepSeek 官方 ASR 接口，不保存音频；本机日志只记识别出的文字
- 无账号、无统计、无中继服务器
- Python 依赖只有 sounddevice、httpx、pywin32，界面用标准库 tkinter
- 费用按 DeepSeek 官方价格、按音频时长计费，每句约几厘钱

## 常见问题

- 手机按钮提示“连不上电脑”：确认同一 Wi-Fi、电脑 IP 正确、Windows 防火墙允许 Python 监听 8765 端口，VPN 全局模式要开“绕过局域网”
- 没识别出文字：看 `voice_type.log`，确认 MicYou 已连上且默认输入设备是虚拟麦克风
- 按了热键没反应：热键可能被其他软件占用，改 `HOTKEY`
- 电脑 IP 变了：改 `手机语音按钮.html` 里的 IP，并在手机上重新添加到主屏幕；建议路由器给电脑固定 IP
- 前台是桌面或任务栏时不会粘贴，先点一下目标输入框

## 授权

MIT License，自由使用、修改、分发。

`local_vad.py`、`local_stt.py` 的断句与转写代码改写自 freefall（MIT，OpenAI Skydive），无其他闭源或私有代码。
