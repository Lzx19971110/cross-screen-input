"""语音打字：手机 MicYou 说话 -> 转文字（DeepSeek 或本地 SenseVoice）-> 粘贴并回车到当前前台窗口。"""
from __future__ import annotations

import asyncio
import os
import sys
import time
from pathlib import Path

import win32api
import win32clipboard
import win32con
import win32event
import win32gui

from voice_mcp import RATE, DeepSeekTranscription, _api_key, _record

LOG = Path(__file__).with_name("voice_type.log")
ENGINE_FILE = Path(__file__).with_name("stt_engine.txt")
MODEL_DIR = Path(__file__).with_name("models") / "sensevoice-small"


def _make_stt():
    """转写引擎：环境变量 VOICE_STT 优先，其次 stt_engine.txt（deepseek / sensevoice），默认 deepseek。"""
    engine = os.environ.get("VOICE_STT", "").strip().lower()
    if not engine and ENGINE_FILE.exists():
        engine = ENGINE_FILE.read_text(encoding="utf-8").strip().lower()
    if engine in ("sensevoice", "sensevoice-small", "local"):
        from local_stt import SenseVoiceTranscription

        return SenseVoiceTranscription(MODEL_DIR)
    return DeepSeekTranscription(_api_key(), "https://api.deepseek.com")
# 桌面、任务栏这类不是输入位置的前台窗口，不要往里粘字
_NOT_INPUT = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"}


def _set_clipboard(text: str) -> str | None:
    """写入剪贴板；返回原来的文本（没有文本则 None）。"""
    old = None
    win32clipboard.OpenClipboard()
    try:
        try:
            old = win32clipboard.GetClipboardData(win32con.CF_UNICODETEXT)
        except Exception:
            old = None
        win32clipboard.EmptyClipboard()
        win32clipboard.SetClipboardText(text, win32con.CF_UNICODETEXT)
    finally:
        win32clipboard.CloseClipboard()
    return old


def _press(vk: int, ctrl: bool = False) -> None:
    if ctrl:
        win32api.keybd_event(win32con.VK_CONTROL, 0, 0, 0)
    win32api.keybd_event(vk, 0, 0, 0)
    win32api.keybd_event(vk, 0, win32con.KEYEVENTF_KEYUP, 0)
    if ctrl:
        win32api.keybd_event(win32con.VK_CONTROL, 0, win32con.KEYEVENTF_KEYUP, 0)


def type_text(text: str, enter: bool = True) -> None:
    old = _set_clipboard(text)
    time.sleep(0.05)
    _press(ord("V"), ctrl=True)
    time.sleep(0.35)
    if enter:
        _press(win32con.VK_RETURN)
    time.sleep(0.35)
    if old is not None:
        _set_clipboard(old)


def _input_focused() -> bool:
    hwnd = win32gui.GetForegroundWindow()
    return bool(hwnd) and win32gui.GetClassName(hwnd) not in _NOT_INPUT


def _log_print(*args) -> None:
    print(*args, flush=True)


HOTKEY = (win32con.VK_MENU, ord("S"))  # Alt+S，Ctrl+Alt+Space 被占用
TOGGLE_EVENT = "CCVoiceTypeToggle"


def _hotkey_down() -> bool:
    return all(win32api.GetAsyncKeyState(vk) & 0x8000 for vk in HOTKEY)


def _wait_trigger(toggle_event) -> None:
    """等热键 Alt+S 或开始菜单快捷方式开听，按一次听一句。"""
    prev = _hotkey_down()
    while True:
        if win32event.WaitForSingleObject(toggle_event, 40) == win32event.WAIT_OBJECT_0:
            return
        down = _hotkey_down()
        if down and not prev:
            return
        prev = down


_INDICATOR = {"listening": False}
_TOGGLE_EVENT = None
PHONE_PORT = 8765
_PHONE_PAGE = """<!doctype html><html lang="zh"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="theme-color" content="#111111">
<link rel="manifest" href="/manifest.webmanifest">
<link rel="icon" href="/icon.png">
<title>语音输入</title>
<style>html,body{margin:0;height:100%;background:#111;color:#fff;font-family:sans-serif;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:24px}
#btn{width:260px;height:260px;border-radius:50%;border:0;background:#c62828;color:#fff;font-size:30px;font-weight:bold}
#btn.on{background:#1a9d3c}</style></head><body>
<button id="btn">点一下说话</button><div id="st">● 待命</div>
<script>const b=document.getElementById('btn'),st=document.getElementById('st');
b.onclick=()=>fetch('/arm',{method:'POST'});
async function poll(){try{const j=await(await fetch('/status')).json();
if(j.listening){b.classList.add('on');b.textContent='听写中…';st.textContent='● 听写中'}
else{b.classList.remove('on');b.textContent='点一下说话';st.textContent='● 待命'}}catch(e){}}
setInterval(poll,300);poll();</script></body></html>"""
_PHONE_MANIFEST = {
    "name": "语音输入",
    "short_name": "语音输入",
    "start_url": "/",
    "display": "standalone",
    "background_color": "#111111",
    "theme_color": "#111111",
    "icons": [{"src": "/icon.png", "sizes": "192x192", "type": "image/png"}],
}


def _arm_now() -> None:
    if _TOGGLE_EVENT is not None and not _INDICATOR["listening"]:
        win32event.SetEvent(_TOGGLE_EVENT)


def _phone_thread() -> None:
    """手机浏览器按钮：打开 http://电脑IP:8765/ 点一下开听。"""
    import json
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            if self.path == "/status":
                body = json.dumps({"listening": bool(_INDICATOR["listening"])}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if self.path == "/manifest.webmanifest":
                body = json.dumps(_PHONE_MANIFEST, ensure_ascii=False).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/manifest+json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if self.path == "/icon.png":
                body = Path(__file__).with_name("icon.png").read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "image/png")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            body = _PHONE_PAGE.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self) -> None:
            if self.path == "/arm":
                _arm_now()
            self.send_response(204)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()

        def log_message(self, *args) -> None:
            pass

    try:
        ThreadingHTTPServer(("0.0.0.0", PHONE_PORT), Handler).serve_forever()
    except Exception as exc:
        _log_print(time.strftime("%Y-%m-%d %H:%M:%S"), f"手机网页按钮启动失败: {exc}")


def _lan_ip() -> str:
    import socket

    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "电脑IP"


def _indicator_thread() -> None:
    """屏幕底部居中红绿灯：红灯待命，绿灯听写中。"""
    import tkinter as tk
    from ctypes import byref, windll, wintypes

    root = tk.Tk()
    root.overrideredirect(True)
    root.attributes("-topmost", True)
    w, h = 104, 30
    work = wintypes.RECT()
    windll.user32.SystemParametersInfoW(0x30, 0, byref(work), 0)  # SPI_GETWORKAREA
    x = (root.winfo_screenwidth() - w) // 2
    y = work.bottom - h - 40
    root.geometry(f"{w}x{h}+{x}+{y}")
    label = tk.Label(root, font=("Microsoft YaHei", 10, "bold"), fg="white")
    label.pack(fill="both", expand=True)
    last = None

    def poll() -> None:
        nonlocal last
        state = bool(_INDICATOR["listening"])
        if state != last:
            last = state
            label.config(text="● 听写中" if state else "● 待命", bg="#1a9d3c" if state else "#c62828")
        root.after(100, poll)

    poll()
    root.mainloop()


def _start_indicator() -> None:
    import threading

    threading.Thread(target=_indicator_thread, daemon=True).start()


def main(enter: bool = True) -> None:
    global _TOGGLE_EVENT
    stt = _make_stt()
    toggle_event = win32event.CreateEvent(None, False, "--arm" in sys.argv, TOGGLE_EVENT)
    _TOGGLE_EVENT = toggle_event
    _start_indicator()
    import threading

    threading.Thread(target=_phone_thread, daemon=True).start()
    _log_print(time.strftime("%Y-%m-%d %H:%M:%S"), f"语音打字已启动（引擎 {stt.name}），常驻后台（Alt+S 或 http://{_lan_ip()}:{PHONE_PORT}/ 听一句）")
    while True:
        _wait_trigger(toggle_event)
        _INDICATOR["listening"] = True
        try:
            # 不能响提示音：提示音会被手机麦克风收进 VAD，当成一句话去转写出空结果
            _log_print(time.strftime("%Y-%m-%d %H:%M:%S"), "开始听写")
            pcm = _record(60.0)
            if not pcm:
                _log_print(time.strftime("%Y-%m-%d %H:%M:%S"), "60 秒没听到说话，回到待命")
                continue
            try:
                text = asyncio.run(stt.transcribe(pcm, RATE)).strip()
            except Exception as exc:
                _log_print(time.strftime("%Y-%m-%d %H:%M:%S"), f"识别失败: {exc}")
                continue
            if not text:
                _log_print(time.strftime("%Y-%m-%d %H:%M:%S"), "识别为空，回到待命")
                continue
            if not _input_focused():
                _log_print(time.strftime("%Y-%m-%d %H:%M:%S"), f"忽略（前台不是输入框）: {text}")
                continue
            _log_print(time.strftime("%Y-%m-%d %H:%M:%S"), f"你说（{stt.name} {stt.last_ms:.0f}ms）: {text}")
            try:
                type_text(text, enter=enter)
            except Exception as exc:  # 剪贴板被占等情况不能把常驻进程打死
                _log_print(time.strftime("%Y-%m-%d %H:%M:%S"), f"粘贴失败: {exc}")
        finally:
            _INDICATOR["listening"] = False


if __name__ == "__main__":
    if "--check" in sys.argv:
        stt = _make_stt()
        assert not stt.key_missing, "API key 缺失"
        assert _record(0.3) is None
        print(f"ok: {stt.name} and mic ready")
    else:
        # 后台常驻：pythonw 启动时没有 stdout，日志写文件
        if sys.stdout is None:
            _log = open(LOG, "a", encoding="utf-8", buffering=1)
            sys.stdout = sys.stderr = _log
        _MUTEX = win32event.CreateMutex(None, False, "CCVoiceType")
        if win32api.GetLastError() == 183:  # ERROR_ALREADY_EXISTS：已经常驻，点快捷方式=开听一句
            try:
                win32event.SetEvent(win32event.OpenEvent(win32event.EVENT_MODIFY_STATE, False, TOGGLE_EVENT))
            except Exception:
                pass
            sys.exit(0)
        try:
            main(enter="--no-enter" not in sys.argv)
        except KeyboardInterrupt:
            pass
