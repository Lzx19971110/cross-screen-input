# AGENTS.md — 给 AI 编程助手 / 自动化代理

你的任务：在 Windows 上帮用户把本仓库跑起来，让手机当无线麦克风、电脑任意输入框语音打字。用户可能不读 README，请直接按下面的步骤检查和执行，不要让用户自己猜。

## 先确认前提（缺哪项先告诉用户）

1. Windows 10/11
2. Python 3.10+ 且带 tkinter：`python -c "import tkinter"` 不报错；否则让用户从 python.org 安装（安装时勾选 tcl/tk）
3. 手机和电脑在同一 Wi-Fi
4. 电脑和手机都装好 MicYou（第三方软件，本仓库不含）；电脑端 `micyou.exe` 正在运行
5. 转写引擎二选一：本地 SenseVoice-Small（不需要 Key，下载约 228MB 模型，离线零费用）或 DeepSeek（需要用户自己的 API Key，不要替他编造，不要提交进 git）

## 一键安装（优先执行）

在仓库目录的 PowerShell 里：

```powershell
# 云端 DeepSeek
powershell -ExecutionPolicy Bypass -File .\install.ps1 -ApiKey "用户的Key"
# 本地离线（自动下载 SenseVoice 模型）
powershell -ExecutionPolicy Bypass -File .\install.ps1 -Engine sensevoice
```

国内网络慢可加 `-PipIndex https://pypi.tuna.tsinghua.edu.cn/simple`。脚本会建 `.venv`、装依赖、写 `stt_engine.txt`；云端模式写 `deepseek_key.txt`，本地模式下载模型到 `models\sensevoice-small\`；最后运行自检。

## 手动安装（脚本失败时按顺序执行）

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
# 引擎二选一：
#   A. 本地：把 model.int8.onnx 和 tokens.txt 下载到 models\sensevoice-small\，stt_engine.txt 写 sensevoice
#   B. 云端：stt_engine.txt 写 deepseek，Key 写 deepseek_key.txt 或设 DEEPSEEK_API_KEY
.\.venv\Scripts\python.exe voice_type.py --check
```

本地模型下载地址（hf-mirror）：

```
https://hf-mirror.com/csukuangfj/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17/resolve/main/model.int8.onnx
https://hf-mirror.com/csukuangfj/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17/resolve/main/tokens.txt
```

期望输出：`ok: sensevoice:small and mic ready` 或 `ok: deepseek:asr and mic ready`。没出现就按下文排障。

## 配置并启动

1. 电脑 MicYou：Wi-Fi 模式，绑定电脑局域网 IP（如 192.168.1.100），端口 8554；输出设备 `Steam Streaming Microphone`
2. Windows 设置 → 系统 → 声音 → 输入：默认输入设备设为 `Steam Streaming Microphone`
3. 手机 MicYou：填电脑 IP 和 8554 端口，点连接
4. 查电脑局域网 IP：`ipconfig`，找无线网卡的 IPv4 地址
5. 启动后台常驻（无窗口）：
   ```powershell
   Start-Process -FilePath ".\.venv\Scripts\pythonw.exe" -ArgumentList "`"$PWD\voice_type.py`"" -WorkingDirectory "$PWD"
   ```
6. 验证服务：
   ```powershell
   curl.exe http://127.0.0.1:8765/status
   ```
   期望返回 `{"listening": false}`
7. 手机配置：手机浏览器打开 `http://<电脑IP>:8765/`，浏览器菜单选“添加到主屏幕”/“安装应用”；或改 `手机语音按钮.html` 里的 `PC` 变量为该地址后发给手机。确认手机和电脑在同一网段，且 Windows 防火墙放行 Python / 8765 端口（可能需要管理员执行 `New-NetFirewallRule -DisplayName "跨屏输入8765" -Direction Inbound -Protocol TCP -LocalPort 8765 -Action Allow`）。
8. 端到端验证：点一下电脑任意输入框，按 `Alt+S`（或手机点大红圆按钮），底部红绿灯变绿，说一句话，停顿 1.5 秒后电脑应自动粘贴并回车；看 `voice_type.log` 里的 `开始听写` 和 `你说: ...`。

开机自启：把指向 `.venv\Scripts\pythonw.exe`、参数 `voice_type.py`（可选加 `--arm`）的快捷方式放到 `shell:startup`。

## 关键行为

- 默认只监听一次：触发后听一句，说完（静音 1.5 秒）自动粘贴 + 回车并回待命
- 静音断句 1.5 秒，单句上限 110 秒（DeepSeek ASR 每请求上限 120 秒）
- 转写引擎由环境变量 `VOICE_STT` 或 `stt_engine.txt` 决定（`sensevoice` / `deepseek`，默认 `deepseek`）；改完需重启 `voice_type.py`
- 本地模型启动加载约 2 秒、常驻内存约 350MB，日志记录引擎名和转写耗时
- `--no-enter`：只粘贴不自动回车
- 前台是桌面/任务栏时不粘贴
- 热键 `Alt+S` 在 `voice_type.py` 的 `HOTKEY = (win32con.VK_MENU, ord("S"))`，冲突可改
- 手机按钮服务监听 `0.0.0.0:8765`，接口：GET `/` 页面、GET `/status` 状态 JSON、POST `/arm` 触发听写、GET `/manifest.webmanifest`、GET `/icon.png`
- 日志：仓库根目录 `voice_type.log`
- 运行环境依赖：sounddevice、httpx、pywin32、sherpa-onnx、Python 自带 tkinter；本地模式不需要网络

## 排障表

| 现象 | 原因 / 处理 |
|---|---|
| `--check` 报缺少 Key | 设置 `DEEPSEEK_API_KEY` 或创建 `deepseek_key.txt`，或改 `stt_engine.txt` 用本地 `sensevoice` |
| 本地模式报缺少 SenseVoice 模型文件 | `models\sensevoice-small\` 下要有 `model.int8.onnx` 和 `tokens.txt`，或重跑 `install.ps1 -Engine sensevoice` |
| `--check` 卡在录音或失败 | 检查默认输入设备；确认 MicYou 已开且手机已连 |
| 手机页面显示“连不上电脑” | 同一 Wi-Fi？电脑 IP 对不对？防火墙 8765 放行？VPN 开“绕过局域网” |
| 按 Alt+S 没反应 | 热键被占用，改 `HOTKEY`；或看后台进程是否在跑（`Get-CimInstance Win32_Process -Filter "Name='pythonw.exe'"`） |
| 日志出现 `识别为空` 或 `60 秒没听到说话` | 手机 MicYou 没送声/默认输入设备不对；或开口前等太久 |
| 日志出现 `识别失败` | 本地模式看模型目录；云端模式看网络或 DeepSeek Key 余额；查看完整报错 |
| 粘贴到错窗口或没粘贴 | 先点目标输入框；不要停在桌面/任务栏 |
| 电脑 IP 变化 | 改 `手机语音按钮.html` 的 `PC`，并在手机上重新添加到主屏幕；建议路由器固定 IP |

## 安全与提交约定

- 绝对不要提交 `deepseek_key.txt`、`.env`、`voice_type.log`、`venv/`、`.venv/`、`models/`；`.gitignore` 已忽略
- 不要把用户的 API Key 写进任何源码或提交信息
- 云端模式音频只发送到 `https://api.deepseek.com/v1/tools/asr`；本地模式音频不出电脑；无遥测、无中继
- 本仓库是 MIT；`local_vad.py`、`local_stt.py` 改写自 freefall（MIT，OpenAI Skydive）；本地模型为 SenseVoice-Small（FunAudioLLM / Alibaba），通过 sherpa-onnx 运行
