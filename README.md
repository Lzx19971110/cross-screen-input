# 跨屏输入

**一句话：手机当麦克风，本地 0.3 秒转文字，不装输入法、不联网、不花钱。**

手机当无线麦克风，电脑任意输入框光标处直接出字。把一个原本要跨手机采音、Wi-Fi 传输、虚拟声卡、VAD 断句、语音识别、剪贴板注入、全局热键、手机网页按钮、红绿灯浮标、开机自启的完整链路，压成一个文件夹、一个常驻进程：不用买麦克风，不用装输入法，不用登录账号，不用开 Ollama 这类常驻启动器，不用调云端 API。本地模式全程离线、零费用，音频不出电脑，无账号、无遥测、无中继；想用云端时改一行配置即可切到 DeepSeek。

真正干活的体量轻得夸张：自写代码和页面约 28KB，Python 依赖只有四个，本地语音模型只有两个文件、约 228MB，CPU 上一句约 0.3 秒，常驻内存约 470MB。没有几十上百 MB 的输入法，没有后台模型服务，没有多余的启动器；手机端只负责传声和一个网页按钮，电脑端就是几个可读的 Python 文件加一个 ONNX 小模型。整个项目开源、代码全部可读，这是我们知道的范围内最轻量的完整跨屏语音输入方案。

## 功能

- 手机浏览器大圆按钮触发（可添加到主屏幕，像一个 App 图标）
- 电脑热键 `Alt+S` 触发
- 屏幕底部红绿灯浮标：红灯待命，绿灯听写中
- 自动断句、转写，自动粘贴到当前前台输入框并回车（`--no-enter` 可只粘贴不回车）
- 一次听一句，说完自动回待命
- 双转写引擎：本地 SenseVoice-Small（约 228MB int8 模型，CPU 上一句约 0.3 秒，离线零费用）或 DeepSeek 云端，改 `stt_engine.txt` 切换

## 流程

```
手机 MicYou App（Wi-Fi）
  → 电脑 MicYou 服务写入虚拟麦克风 Steam Streaming Microphone
  → voice_type.py 录默认麦克风（16k 单声道）
  → EnergyVAD 断句（开口 90ms 开始，静音 1.5s 结束，单句最长 110s）
  → local_stt.py 转文字（本地 SenseVoice 或 DeepSeek，由 stt_engine.txt 选择）
  → 剪贴板粘贴到当前前台输入框 + 回车
  → 红绿灯回红灯待命
```

触发方式：

```
手机按钮 / 主屏幕图标 → HTTP :8765 ─┐
电脑按 Alt+S ───────────────────────┴→ 走上面同一条流程
```

## 模块怎么配合（给人看的）

整个工具从下到上分四层，每一层只做一件事：

1. 声音通道层：手机 MicYou App 用手机麦克风采集，通过 Wi-Fi 发给电脑上的 `micyou.exe`，电脑端把它写进虚拟声卡 `Steam Streaming Microphone`，Windows 默认输入设备就设成它。这层把手机变成电脑能直接录的麦克风，MicYou 是第三方软件，不包含在本仓库里，需要手机和电脑两端都装。

2. 运行环境层：安装脚本建出的 `.venv` 是独立 Python 环境，装着四个依赖。`sounddevice` 打开默认麦克风读 16k 单声道 PCM；`sherpa-onnx` 负责本地模型推理；`pywin32` 负责 Alt+S 全局热键、单实例互斥、剪贴板粘贴和回车；`httpx` 是切回 DeepSeek 云端时才用的网络客户端。红绿灯浮标用 Python 自带的 tkinter。独立环境的好处是不依赖系统 Python，也不受其他项目影响。

3. 模型层：`models/sensevoice-small/` 里只有两个文件，`model.int8.onnx` 是量化后的语音识别权重，`tokens.txt` 是词表。它只负责把声音转成带标点的文字，不联网、不整理、零费用；如果引擎切到 `deepseek`，这一层不参与，改由网络请求完成。模型体积大，所以不进 git，由安装脚本或手动命令下载。

4. 程序层：`voice_type.py` 是总调度，管热键、手机按钮网页（8765 端口）、红绿灯、粘贴回车和引擎选择；`voice_mcp.py` 负责录音和读取云端 Key；`local_vad.py` 负责断句；`local_stt.py` 封装本地 SenseVoice 和 DeepSeek 两种转写；`stt_engine.txt` 决定走哪条转写路线。

一次完整调用的顺序：

```
你说一句话
  → 手机 MicYou App
  → 电脑 micyou.exe → Steam Streaming Microphone
  → voice_type.py 录音（16k 单声道）
  → local_vad.py 能量断句（开口 90ms，静音 1.5s 收尾）
  → stt_engine.txt 选引擎
  → local_stt.py 转文字（本地 SenseVoice 约 0.3s / DeepSeek 云端约 2.5s）
  → voice_type.py 写剪贴板、粘贴、回车
  → 红绿灯回待命，voice_type.log 记下引擎名和耗时
```

读代码建议顺序：先看 `install.ps1` 了解装了什么，再看 `voice_type.py` 看主循环和触发方式，然后看 `local_stt.py` 看两种转写引擎，最后看 `local_vad.py` 看断句规则。

## 文件

- `voice_type.py`：主程序（热键、手机按钮网页、红绿灯浮标、粘贴回车、引擎选择）
- `voice_mcp.py`：录音、断句调用、读取 DeepSeek Key
- `local_vad.py`：Energy VAD 断句
- `local_stt.py`：两种转写封装（本地 SenseVoice-Small 和 DeepSeek ASR）
- `stt_engine.txt`：转写引擎开关，写 `sensevoice` 或 `deepseek`
- `models/sensevoice-small/`：本地模型存放处（需下载，仅 `model.int8.onnx` 和 `tokens.txt` 两个文件，不进 git）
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
- 转写引擎二选一：本地 SenseVoice-Small（下载约 228MB 模型，不需要 Key、不需要联网）；或 DeepSeek API Key（在 platform.deepseek.com 申请，按用量计费）

## 安装

一键安装（PowerShell），默认 DeepSeek：

```powershell
powershell -ExecutionPolicy Bypass -File .\install.ps1 -ApiKey "你的Key"
```

本地离线模式（自动下载 SenseVoice 模型、不要求 Key）：

```powershell
powershell -ExecutionPolicy Bypass -File .\install.ps1 -Engine sensevoice
```

国内网络可加 `-PipIndex https://pypi.tuna.tsinghua.edu.cn/simple`。也可以手动安装：

```bash
pip install -r requirements.txt
python voice_type.py --check
```

看到 `ok: deepseek:asr and mic ready` 或 `ok: sensevoice:small and mic ready` 说明环境和麦克风就绪。

本地模型手动下载（放进 `models/sensevoice-small/`，只需要两个文件）：

```powershell
New-Item -ItemType Directory -Force models\sensevoice-small | Out-Null
curl.exe -L -o models\sensevoice-small\model.int8.onnx https://hf-mirror.com/csukuangfj/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17/resolve/main/model.int8.onnx
curl.exe -L -o models\sensevoice-small\tokens.txt https://hf-mirror.com/csukuangfj/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17/resolve/main/tokens.txt
Set-Content stt_engine.txt sensevoice
```

切回云端把 `stt_engine.txt` 改成 `deepseek`，改完重启 `voice_type.py` 生效。DeepSeek Key 二选一：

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
5. 日志在程序目录 `voice_type.log`，会记下引擎名和转写耗时，如 `你说（sensevoice:small 300ms）: ...`；本地模型启动加载约 2 秒、常驻内存约 350MB

修改热键：`voice_type.py` 里 `HOTKEY = (win32con.VK_MENU, ord("S"))`（`VK_MENU` 是 Alt）。

## 隐私与费用

- 本地模式：音频不出电脑、零费用；云端模式：音频只发给 DeepSeek 官方 ASR 接口，按音频时长计费，每句约几厘钱；两种模式都不保存音频，本机日志只记识别出的文字
- 无账号、无统计、无中继服务器
- Python 依赖只有 sounddevice、httpx、pywin32、sherpa-onnx，界面用标准库 tkinter
- 本地模型为 SenseVoice-Small（FunAudioLLM / Alibaba），通过 sherpa-onnx 运行

## 常见问题

- 手机按钮提示“连不上电脑”：确认同一 Wi-Fi、电脑 IP 正确、Windows 防火墙允许 Python 监听 8765 端口，VPN 全局模式要开“绕过局域网”
- 没识别出文字：看 `voice_type.log`，确认 MicYou 已连上且默认输入设备是虚拟麦克风
- 按了热键没反应：热键可能被其他软件占用，改 `HOTKEY`
- 电脑 IP 变了：改 `手机语音按钮.html` 里的 IP，并在手机上重新添加到主屏幕；建议路由器给电脑固定 IP
- 前台是桌面或任务栏时不会粘贴，先点一下目标输入框
- 本地模式报缺少模型文件：确认 `models/sensevoice-small/` 里有 `model.int8.onnx` 和 `tokens.txt`，或重新运行 `install.ps1 -Engine sensevoice`
- 本地模式中英混说的英文专有名词准确率不如云端，英文多的场合可把 `stt_engine.txt` 改成 `deepseek`
- 本地模型偶发静音吐单字：正常流程有 VAD 过滤，环境噪声误触发时可忽略或改用云端

## 授权

MIT License，自由使用、修改、分发。

`local_vad.py`、`local_stt.py` 的断句与转写代码改写自 freefall（MIT，OpenAI Skydive），无其他闭源或私有代码。
