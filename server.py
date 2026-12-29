#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""TL-IPC48AW 直播台 demo：把摄像头 RTSP 码流转成浏览器可直接看的 MJPEG。

用法:
    python3 server.py                 # 然后浏览器打开 http://127.0.0.1:8765/
    python3 server.py --host 0.0.0.0  # 允许局域网里其他设备访问（无鉴权，谨慎）

首次运行（没有 config.json 或密码为空）会弹出「首次设置」对话框让用户填摄像头 IP / 账号 / 密码，
写回同目录的 config.json；没有图形界面时退回控制台输入（设 IPC48AW_NO_PROMPT=1 可禁用询问）。
依赖: PyAV 装在 .temp/pylibs（pip3 install --target .temp/pylibs av），Pillow 系统自带。
密码在 config.json 里，不要提交到仓库。
"""
import argparse
import base64
import getpass
import hashlib
import io
import struct
import json
import os
import queue
import re
import socket
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, unquote, urlparse

import requests
from cryptography.hazmat.primitives.asymmetric import padding, rsa

# 运行时目录：
#   - 源码运行：BASE = server.py 所在目录，web/ 也在旁边
#   - PyInstaller 打包后：BASE = exe 旁边（config.json / presets.json 跟 exe 走），web/ 在 _MEIPASS 里
if getattr(sys, "frozen", False):
    BASE = os.path.dirname(sys.executable)
    RES_DIR = getattr(sys, "_MEIPASS", BASE)
else:
    BASE = os.path.dirname(os.path.abspath(__file__))
    RES_DIR = BASE

PYLIBS = os.path.join(BASE, ".temp", "pylibs")
if os.path.isdir(PYLIBS) and PYLIBS not in sys.path:
    sys.path.insert(0, PYLIBS)

try:
    import av
    from PIL import Image
except ImportError as exc:  # pragma: no cover
    sys.exit("缺少依赖 %s —— 先跑: pip3 install --target .temp/pylibs av pillow" % exc.name)

CONFIG_FILE = os.path.join(BASE, "config.json")
EXAMPLE_FILE = os.path.join(BASE, "config.example.json")
_TK_KEEPALIVE = []  # 首次设置对话框的 Tk 根对象（避免它在别的线程被 GC 回收，见 _ask_config_dialog）


def _base_config():
    """优先读 config.json；没有就用 config.example.json 打底（保留端口 / 初始化位置等默认值）。"""
    for path in (CONFIG_FILE, EXAMPLE_FILE):
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                return data
        except (OSError, ValueError):
            pass
    return {"ip": "192.168.1.63", "user": "admin", "password": "", "port": 8765, "host": "127.0.0.1"}


def _ask_config_console(cfg):
    """没有图形界面时的兜底：在控制台问一遍。"""
    print("首次运行：请填写摄像头信息（直接回车保留方括号里的默认值）", flush=True)
    try:
        ip = input("摄像头 IP [%s]: " % cfg.get("ip", "")).strip() or str(cfg.get("ip", ""))
        user = input("账号 [%s]: " % cfg.get("user", "admin")).strip() or str(cfg.get("user", "admin"))
        pw = getpass.getpass("设备密码: ")
    except (EOFError, KeyboardInterrupt):
        return None
    if not ip or not pw:
        return None
    cfg.update({"ip": ip, "user": user or "admin", "password": pw})
    return cfg


def _ask_config_dialog(cfg):
    """首次运行且没有密码时弹出 Tk 对话框收集摄像头信息；返回新配置，用户取消返回 None。
    「测试连接」只做探测（probe_camera），不写 config.json；探测在后台线程跑，结果排回主线程显示。"""
    import tkinter as tk

    root = tk.Tk()
    root.title("TL-IPC48AW 直播台 · 首次设置")
    root.resizable(False, False)
    frm = tk.Frame(root, padx=18, pady=14)
    frm.pack(fill="both", expand=True)

    tk.Label(frm, text="首次运行需要填写摄像头信息（只保存在本机 config.json）。",
             anchor="w", justify="left").grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 10))

    v_ip = tk.StringVar(value=str(cfg.get("ip") or ""))
    v_user = tk.StringVar(value=str(cfg.get("user") or "admin"))
    v_pw = tk.StringVar(value="")
    entries = {}
    for row, (key, label, var, secret) in enumerate((
            ("ip", "摄像头 IP", v_ip, False),
            ("user", "账号", v_user, False),
            ("password", "设备密码", v_pw, True)), start=1):
        tk.Label(frm, text=label, anchor="w").grid(row=row, column=0, sticky="w", padx=(0, 10), pady=3)
        ent = tk.Entry(frm, textvariable=var, width=30, show="*" if secret else "")
        ent.grid(row=row, column=1, sticky="we", pady=3)
        entries[key] = ent

    v_show = tk.BooleanVar(value=False)
    tk.Checkbutton(frm, text="显示密码", variable=v_show,
                   command=lambda: entries["password"].config(show="" if v_show.get() else "*")
                   ).grid(row=4, column=1, sticky="e", pady=(0, 4))
    tk.Label(frm, text="密码是首次配网时在 App 里设的「设备密码」，不是 TP-LINK ID 密码。",
             anchor="w", justify="left", wraplength=340, fg="#666666").grid(
        row=5, column=0, columnspan=2, sticky="w", pady=(0, 6))
    err = tk.Label(frm, text="", anchor="w", fg="#b00000")
    err.grid(row=6, column=0, columnspan=2, sticky="w")
    testmsg = tk.Label(frm, text="", anchor="w", justify="left", wraplength=340, fg="#666666")
    testmsg.grid(row=7, column=0, columnspan=2, sticky="w")

    result = {}
    test_q = queue.Queue()
    test_btn = None  # 在下面按钮区创建

    def on_ok(*_):
        ip, user, pw = v_ip.get().strip(), v_user.get().strip(), v_pw.get()
        if not ip:
            err.config(text="请填写摄像头 IP")
            entries["ip"].focus_set()
            return
        if not pw:
            err.config(text="请填写设备密码")
            entries["password"].focus_set()
            return
        cfg.update({"ip": ip, "user": user or "admin", "password": pw})
        result.update(cfg)
        root.destroy()

    def on_cancel(*_):
        root.destroy()

    def poll_test():
        """主线程轮询后台探测结果（不在子线程里碰 Tk）。"""
        try:
            ok, msg = test_q.get_nowait()
        except queue.Empty:
            try:
                if root.winfo_exists():
                    root.after(100, poll_test)
            except Exception:      # 对话框已被关掉
                pass
            return
        try:
            if not root.winfo_exists():
                return
            test_btn.config(text="测试连接", state="normal")
            testmsg.config(text=msg, fg="#1a7f37" if ok else "#b00000")
        except Exception:          # 对话框在测试期间被 Esc 关掉
            pass

    def on_test():
        ip, user, pw = v_ip.get().strip(), v_user.get().strip(), v_pw.get()
        if not ip:
            err.config(text="请填写摄像头 IP")
            entries["ip"].focus_set()
            return
        if not pw:
            err.config(text="请填写设备密码")
            entries["password"].focus_set()
            return
        err.config(text="")
        test_btn.config(text="测试中…", state="disabled")
        testmsg.config(text="正在测试连接（TCP 554/80 → HTTP 登录 → RTSP DESCRIBE，每步最多 3 秒）…",
                       fg="#666666")

        def work():
            try:
                res = probe_camera(ip, user, pw)
            except Exception as exc:  # 探测内部异常也回显到对话框
                res = (False, "测试出错：%s" % _short(exc))
            test_q.put(res)

        threading.Thread(target=work, name="probe-camera", daemon=True).start()
        root.after(100, poll_test)

    btns = tk.Frame(frm)
    btns.grid(row=8, column=0, columnspan=2, sticky="e", pady=(8, 0))
    tk.Button(btns, text="取消", width=8, command=on_cancel).pack(side="right", padx=(6, 0))
    tk.Button(btns, text="保存并启动", width=12, command=on_ok).pack(side="right")
    test_btn = tk.Button(btns, text="测试连接", width=10, command=on_test)
    test_btn.pack(side="right", padx=(0, 6))

    root.bind("<Return>", on_ok)
    root.bind("<Escape>", on_cancel)
    entries["password"].focus_set()
    root.update_idletasks()
    w, h = root.winfo_reqwidth(), root.winfo_reqheight()
    root.geometry("+%d+%d" % (max(0, (root.winfo_screenwidth() - w) // 2),
                              max(0, (root.winfo_screenheight() - h) // 3)))
    root.attributes("-topmost", True)
    root.after(200, lambda: root.attributes("-topmost", False))
    root.mainloop()
    # 防「Tcl_AsyncDelete: async handler deleted by the wrong thread」：Tk 对象若被 Python 的 GC
    # 在其他工作线程里回收会让进程 abort。首次设置只弹一次，让 root 留到进程退出（主线程）再释放。
    _TK_KEEPALIVE.append(root)
    return result or None


def load_config():
    """读配置；首次运行（没有 config.json 或密码为空）弹对话框/控制台问一次，写回 config.json。"""
    cfg = _base_config()
    if cfg.get("password"):
        return cfg
    if os.environ.get("IPC48AW_NO_PROMPT"):
        sys.exit("没有配置摄像头密码（IPC48AW_NO_PROMPT 已设置，不弹首次设置对话框）")
    try:
        cfg = _ask_config_dialog(dict(cfg))
    except Exception:  # 没有 tkinter / 没有图形桌面 → 退回控制台
        cfg = _ask_config_console(dict(cfg))
    if not cfg:
        sys.exit("首次设置已取消，未配置摄像头密码，退出")
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
    except OSError as exc:
        sys.exit("无法写入 %s: %s" % (CONFIG_FILE, exc))
    print("首次设置已保存到 %s" % CONFIG_FILE, flush=True)
    return cfg


CFG = None  # 延迟到模块底部（probe_camera / _short / _tp_encode 等定义之后）再加载，见下方 load_config()
WEB_DIR = os.path.join(RES_DIR, "web")
BOUNDARY = "tlframeboundary"


def rtsp_url(path):
    """密码里的特殊字符（比如 @）必须转义，否则会被当成 URL 分隔符。"""
    return "rtsp://%s:%s@%s:554%s" % (
        quote(CFG["user"], safe=""),
        quote(CFG["password"], safe=""),
        CFG["ip"],
        path,
    )


def _short(exc):
    msg = "%s: %s" % (type(exc).__name__, exc)
    # 异常信息里可能带 rtsp://user:password@host/...，返回给页面 / 写日志前把密码打码
    msg = re.sub(r"(rtsp://[^:/@\s]+:)[^@\s]+@", r"\1***@", msg)
    return msg[:200]


class Source:
    """一路 RTSP 码流的后台抓帧线程：只保留最新一帧 JPEG，多个浏览器共享同一条 RTSP 连接。"""

    def __init__(self, key, label, path, max_width=None, quality=82, idle_timeout=6.0):
        self.key = key
        self.label = label
        self.path = path
        self.url = rtsp_url(path)
        self.max_width = max_width
        self.quality = quality
        self.idle_timeout = idle_timeout

        self.cond = threading.Condition()
        self.jpeg = None
        self.seq = 0
        self.ts = 0.0
        self.width = 0
        self.height = 0
        self.fps = 0.0
        self.kbps = 0

        self.state = "idle"          # idle / starting / live / reconnect
        self.error = ""
        self.last_client = 0.0
        self.audio_subs = []      # /ws/audio 的订阅队列（每个队列放 16k s16le 单声道 PCM）
        self._thread = None
        self._lock = threading.Lock()

    # ---- 生命周期 ------------------------------------------------------
    def ensure_started(self):
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return
            self._thread = threading.Thread(target=self._run, name="rtsp-" + self.key,
                                            daemon=True)
            self._thread.start()

    def touch(self):
        self.last_client = time.time()

    def _wanted(self):
        """有人看视频（最近 touch）或有音频订阅者，就值得连 RTSP。"""
        return bool(self.audio_subs) or time.time() - self.last_client <= 2.0

    def subscribe_audio(self):
        q = queue.Queue(maxsize=16)
        self.audio_subs.append(q)
        return q

    def unsubscribe_audio(self, q):
        try:
            self.audio_subs.remove(q)
        except ValueError:
            pass

    def _set_state(self, state, error=""):
        self.state = state
        self.error = error
        with self.cond:
            self.cond.notify_all()

    def latest_jpeg(self, wait=5.0, newer_than=None):
        """newer_than 给定时只等比该 seq 更新的帧（空闲后叫醒线程时，旧缓存不能当新画面用）。"""
        deadline = time.time() + wait
        with self.cond:
            while (self.jpeg is None or (newer_than is not None and self.seq == newer_than)) \
                    and time.time() < deadline:
                self.cond.wait(0.5)
            if newer_than is not None and self.seq == newer_than:
                return None, 0.0
            return self.jpeg, self.ts

    # ---- 抓帧循环 ------------------------------------------------------
    def _run(self):
        while True:
            # 没人看时待机：不连 RTSP、不解码也不编码（CPU→0）；有客户端 touch 后 0.25 s 内醒来
            self._set_state("idle")
            while not self._wanted():
                time.sleep(0.25)
            try:
                self._set_state("starting")
                container = av.open(
                    self.url,
                    options={"rtsp_transport": "tcp", "stimeout": "5000000"},
                    timeout=8,
                )
            except Exception as exc:
                self._set_state("reconnect", _short(exc))
                time.sleep(2.0)
                continue

            frames = 0
            nbytes = 0
            t_meas = time.time()
            resampler = None
            try:
                self._set_state("live")
                stop = False
                for packet in container.demux(video=0, audio=0):
                    if packet.stream.type == "audio":
                        # 摄像头麦克风（AAC 16k 单声道）→ 重采样 s16le 单声道 16k → 推给 /ws/audio 订阅者
                        if not self.audio_subs:
                            continue
                        try:
                            if resampler is None:
                                resampler = av.AudioResampler(format="s16", layout="mono", rate=16000)
                            for af in packet.decode():
                                for pf in resampler.resample(af):
                                    pcm = pf.to_ndarray().tobytes()
                                    for q in list(self.audio_subs):
                                        try:
                                            q.put_nowait(pcm)
                                        except queue.Full:
                                            pass   # 订阅者慢就丢这块，别堵解码线程
                        except Exception:
                            pass
                        continue
                    for frame in packet.decode():
                        img = frame.to_image()
                    if self.max_width and img.width > self.max_width:
                        h = round(img.height * self.max_width / img.width)
                        img = img.resize((self.max_width, h), Image.BILINEAR)
                    buf = io.BytesIO()
                    img.save(buf, "JPEG", quality=self.quality)
                    data = buf.getvalue()

                    now = time.time()
                    frames += 1
                    nbytes += len(data)
                    if now - t_meas >= 1.0:
                        self.fps = round(frames / (now - t_meas), 1)
                        self.kbps = round(nbytes * 8 / (now - t_meas) / 1000)
                        frames = 0
                        nbytes = 0
                        t_meas = now

                    with self.cond:
                        self.jpeg = data
                        self.seq += 1
                        self.ts = now
                        self.width, self.height = img.size
                        self.cond.notify_all()

                    if not self.audio_subs and now - self.last_client > self.idle_timeout:  # 观众都走了：回到待机
                        self.fps = 0.0
                        self.kbps = 0
                        self.ts = 0.0          # 让 /api/status 的帧龄显示为 “—”，别留个越来越大的旧值
                        self._set_state("idle")
                        stop = True
                        break
                    if stop:
                        break
            except Exception as exc:
                self._set_state("reconnect", _short(exc))
            try:
                container.close()
            except Exception:
                pass
            time.sleep(1.5)


def grab_full_frame(path):
    """另开一条连接，抓一帧原始分辨率（4K）JPEG。"""
    container = av.open(
        rtsp_url(path),
        options={"rtsp_transport": "tcp", "stimeout": "5000000"},
        timeout=8,
    )
    try:
        for frame in container.decode(video=0):
            buf = io.BytesIO()
            frame.to_image().save(buf, "JPEG", quality=90)
            return buf.getvalue()
    finally:
        container.close()
    raise RuntimeError("没有拿到帧")


# ---------------------------------------------------------------------------
# 云台控制：走摄像头自己的本地 HTTP API（stok 会话），RTSP 里没有云台通道。
# 登录口令要在网页端 orgAuthPwd 混淆后的串后面拼 ":nonce" 再做 RSA-1024 加密。
# ---------------------------------------------------------------------------

def _tp_encode(password):
    """和摄像头网页端 orgAuthPwd 一样的口令混淆（逐字节 XOR 后查表）。"""
    a = "RDpbLfCPsJZ7fiv"
    c = ("yLwVl0zKqws7LgKPRQ84Mdt708T1qQ3Ha7xv3H7NyU84p21BriUWBU43odz3iP4rBL3cD02KZciXTysVXiV8ng"
         "g6vL48rPJyAUw0HurW20xqxv9aYb4M9wK1Ae0wlro510qXeU07kV57fQMc8L6aLgMLwygtc0F10a0Dg70TOoouyFH"
         "dysuRMO51yY5ZlOZZLEal1h0t9YQW0Ko7oBwmCAHoic4HYbUyVeU3sfQ1xtXcPcf1aT303wAQhv66qzW ")
    out = []
    for p in range(max(len(a), len(password))):
        left = ord(a[p]) if p < len(a) else 187
        right = ord(password[p]) if p < len(password) else 187
        out.append(c[(left ^ right) % len(c)])
    return "".join(out)


def _rsa_pubkey_from_der(der):
    """摄像头下发的公钥是 1024 位 RSA 的 SPKI(DER)，这里直接取模数和指数。"""
    i = der.find(b"\x02\x81\x80")
    n = int.from_bytes(der[i + 3:i + 3 + 128], "big")
    return rsa.RSAPublicNumbers(65537, n).public_key()


def _rtsp_describe(ip, user, password, path="/stream2", timeout=3.0):
    """裸 socket 发一次 RTSP DESCRIBE 探测能否看流（只发 DESCRIBE，不建会话）。
    返回 (status, detail)：status 为整数状态码（200/401/…），连不上或超时为 None。"""
    uri = "rtsp://%s:554%s" % (ip, path)

    def ask(auth=None):
        s = socket.create_connection((ip, 554), timeout=timeout)
        s.settimeout(timeout)
        try:
            req = ("DESCRIBE %s RTSP/1.0\r\nCSeq: 1\r\nAccept: application/sdp\r\n"
                   "User-Agent: ipc48aw-live\r\n" % uri)
            if auth:
                req += "Authorization: %s\r\n" % auth
            s.sendall((req + "\r\n").encode("ascii", "replace"))
            data = b""
            while b"\r\n\r\n" not in data and len(data) < 65536:
                chunk = s.recv(4096)
                if not chunk:
                    break
                data += chunk
            return data.decode("latin1", "replace")
        finally:
            s.close()

    def code_of(head):
        parts = head.split(" ", 2)
        if head.startswith("RTSP/") and len(parts) > 1 and parts[1].isdigit():
            return int(parts[1])
        return None

    try:
        status = code_of(ask())
        if status == 401:
            # 该机型同时宣告 Basic + Digest，实测接受 Basic（文档 docs/camera-api.md 写明两种都有）
            token = base64.b64encode(("%s:%s" % (user, password)).encode("utf-8")).decode("ascii")
            status = code_of(ask("Basic " + token))
        return status, ""
    except (socket.timeout, OSError) as exc:
        return None, _short(exc)


def probe_camera(ip, user, password, timeout=3.0):
    """首次设置「测试连接」：TCP 554/80 → HTTP 登录（只试一次）→ RTSP DESCRIBE stream2。
    不读不写全局 CFG，不复用 CAM 的 stok 缓存，不写 config.json。返回 (ok, message)。"""
    ip = str(ip or "").strip()
    user = str(user or "").strip() or "admin"
    if not ip:
        return False, "请先填写摄像头 IP"
    # 1) 端口：554（RTSP）和 80（HTTP 云台 API）哪个连不上就报哪个
    for port, label in ((554, "RTSP"), (80, "HTTP")):
        try:
            with socket.create_connection((ip, port), timeout=timeout):
                pass
        except OSError:
            return False, "连不上 %s:%d（%s）— 检查 IP / 同网段 / 防火墙" % (ip, port, label)
    # 2) HTTP 登录：只试一次，绝不重试（设备约 10 次错误会临时锁定）
    sess = requests.Session()
    sess.trust_env = False  # 本地设备直连，别走系统代理
    try:
        base = "http://%s" % ip
        r = sess.post(base + "/", timeout=timeout, json={
            "method": "get", "user_management": {"name": ["get_encrypt_info"]}})
        d = (r.json() or {}).get("data") or {}
        pub = _rsa_pubkey_from_der(base64.b64decode(unquote(d["key"])))
        plain = (_tp_encode(password) + ":" + d["nonce"]).encode()
        enc = quote(base64.b64encode(pub.encrypt(plain, padding.PKCS1v15())).decode(), safe="")
        r = sess.post(base + "/", timeout=timeout, json={
            "method": "do", "login": {"username": user, "password": enc, "encrypt_type": "2"}})
        j = r.json() if r.content else {}
        sess.close()
    except Exception as exc:
        sess.close()
        return False, "HTTP 登录请求失败：%s" % _short(exc)
    if "stok" not in j:
        err = j.get("error_code")
        left = (j.get("data") or {}).get("time")   # 设备返回的剩余可试次数
        if err == -40401:
            msg = "登录失败（-40401）：设备密码不对"
            if isinstance(left, int):
                msg += "（剩余 %d 次）" % left
            return False, msg
        return False, "HTTP 登录失败（error_code=%s）" % err
    # 3) RTSP DESCRIBE stream2（同一账号密码）
    status, detail = _rtsp_describe(ip, user, password, "/stream2", timeout)
    if status == 200:
        return True, "连接成功：HTTP 登录 OK，RTSP stream2 200"
    if status == 401:
        return False, "RTSP 401 — 密码或 RTSP 权限异常"
    if status is None:
        return False, "RTSP DESCRIBE 失败：%s" % detail
    return False, "RTSP 返回 %s — 检查摄像头 RTSP 是否开启 / 路径是否为 stream2" % status


class CameraAPI:
    """摄像头本地 HTTP API：登录拿 stok，然后发 ptz 指令 / 查云台角度。"""

    def __init__(self, ip, user, password):
        self.base = "http://%s" % ip
        self.user = user
        self.password = password
        self.stok = None
        self.moving = False
        self.moving_at = 0.0
        self._lock = threading.Lock()
        self._st_cache = None
        self._st_cache_at = 0.0
        init = CFG.get("init_position") or {}
        self.init_pan = float(init.get("position_pan", 0.0))
        self.init_tilt = float(init.get("position_tilt", 0.0))

    # ---- 登录 ---------------------------------------------------------
    def _login(self):
        r = requests.post(self.base + "/", timeout=5, json={
            "method": "get", "user_management": {"name": ["get_encrypt_info"]}})
        d = r.json()["data"]
        pub = _rsa_pubkey_from_der(base64.b64decode(unquote(d["key"])))
        plain = (_tp_encode(self.password) + ":" + d["nonce"]).encode()
        pw = quote(base64.b64encode(pub.encrypt(plain, padding.PKCS1v15())).decode(), safe="")
        r = requests.post(self.base + "/", timeout=5, json={
            "method": "do",
            "login": {"username": self.user, "password": pw, "encrypt_type": "2"}})
        j = r.json()
        if "stok" not in j:
            raise RuntimeError("登录摄像头失败: %s" % j)
        self.stok = j["stok"]
        return self.stok

    def call(self, body):
        with self._lock:
            if not self.stok:
                self._login()
            for attempt in (0, 1):
                url = self.base + "/stok=" + quote(self.stok, safe="") + "/ds"
                r = requests.post(url, timeout=6, json=body)
                if r.status_code == 401 and attempt == 0:  # 会话过期：重登一次
                    self._login()
                    continue
                return r.json()

    # ---- 云台 ---------------------------------------------------------
    def move(self, vx, vy):
        """按速度连续转：vx 正 = 向右，vy 正 = 向上，取值 -1..1。"""
        return self.call({"method": "do", "ptz": {"continuous_move": {
            "velocity_pan": "%.2f" % vx, "velocity_tilt": "%.2f" % vy}}})

    def stop(self):
        return self.call({"method": "do", "ptz": {"stop": "null"}})

    def abs_move(self, pan, tilt, zoom=0.0):
        """绝对位置：pan/tilt 都是 -1..1 的归一化坐标；注意 (0,0) 并不是初始化位置。"""
        return self.call({"method": "do", "ptz": {"absolute_move": {
            "position_pan": "%.4f" % pan, "position_tilt": "%.4f" % tilt,
            "position_zoom": "%.4f" % zoom}}})

    def reset(self):
        """云台复位：回到 config.json 里的 init_position（实际读到的初始化位置标定出的坐标）。"""
        return self.abs_move(self.init_pan, self.init_tilt)

    def save_preset(self, pid, name):
        return self.call({"method": "do", "preset": {"set_preset": {
            "name": name, "save_ptz": "1", "id": str(pid)}}})

    def goto_preset(self, pid):
        return self.call({"method": "do", "preset": {"goto_preset": {"id": str(pid)}}})

    def clear_preset(self, pid):
        return self.call({"method": "do", "preset": {"clear_preset": {"id": str(pid)}}})

    def ptz_status(self, ttl=0.5):  # 角度/速度，稍微缓存一下，免得每个浏览器每秒都打一次
        now = time.time()
        if self._st_cache is not None and now - self._st_cache_at < ttl:
            return self._st_cache
        j = self.call({"method": "get", "ptz": {"name": ["status"]}})
        st = (j.get("ptz") or {}).get("status")
        if st:
            self._st_cache = st
            self._st_cache_at = now
        return st


# 首次运行会弹「首次设置」对话框，其「测试连接」回调要用到下面才定义的 probe_camera / _short，
# 所以 CFG 必须在这些函数都定义完之后再加载。
CFG = load_config()

CAM = CameraAPI(CFG["ip"], CFG["user"], CFG["password"])

# 预置点：摄像头没找到列举接口，名称自己记在本地 presets.json（清空/删除时一起维护）
PRESET_FILE = os.path.join(BASE, "presets.json")
PRESET_MAX = 8


def load_presets():
    try:
        with open(PRESET_FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_presets(d):
    with open(PRESET_FILE, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1, sort_keys=True)



def ptz_watchdog():
    """按住方向时浏览器每 0.3 秒续一次 move；1.2 秒没续就自动停，防止指针丢了云台一直转。"""
    while True:
        time.sleep(0.2)
        if CAM.moving and time.time() - CAM.moving_at > 1.2:
            CAM.moving = False
            try:
                CAM.stop()
            except Exception:
                pass


class LiveServer(ThreadingHTTPServer):
    """默认 backlog 只有 5，浏览器会并行开好几条连接（MJPEG + 轮询），局域网多人时容易拒绝连接，调大。"""
    daemon_threads = True
    allow_reuse_address = True
    request_queue_size = 64


SOURCES = {
    "sub": Source("sub", "子码流", "/stream2", quality=78, idle_timeout=6.0),
    "main": Source("main", "主码流", "/stream1", max_width=1600, quality=70, idle_timeout=20.0),
}


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"
    server_version = "ipc48aw-livestream-demo"

    def log_message(self, fmt, *args):  # 关掉逐请求日志，保持终端安静
        pass

    # ---- 小工具 --------------------------------------------------------
    def _send_bytes(self, code, ctype, body, extra=None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _json(self, obj):
        self._send_bytes(200, "application/json; charset=utf-8",
                         json.dumps(obj, ensure_ascii=False).encode("utf-8"))

    # ---- 路由 ----------------------------------------------------------
    def do_GET(self):
        url = urlparse(self.path)
        qs = parse_qs(url.query)
        src_key = (qs.get("src") or ["sub"])[0]
        src = SOURCES.get(src_key)

        if url.path in ("/", "/index.html"):
            with open(os.path.join(WEB_DIR, "index.html"), "rb") as f:
                self._send_bytes(200, "text/html; charset=utf-8", f.read())
        elif url.path == "/stream.mjpeg" and src:
            self._stream_mjpeg(src)
        elif url.path == "/snapshot.jpg" and src:
            self._snapshot(src)
        elif url.path == "/api/status":
            self._status()
        elif url.path == "/ws/audio":
            self._ws_audio(src or SOURCES["sub"])
        elif url.path == "/api/presets":
            pres = load_presets()
            self._json({"presets": [{"id": int(k), "name": v.get("name", "")}
                                      for k, v in sorted(pres.items(), key=lambda kv: int(kv[0]))]})
        else:
            self._send_bytes(404, "text/plain; charset=utf-8", b"not found\n")

    def do_POST(self):
        url = urlparse(self.path)
        if url.path == "/api/ptz":
            self._ptz()
        else:
            self._send_bytes(404, "text/plain; charset=utf-8", b"not found\n")

    # ---- 云台指令 -------------------------------------------------------
    def _ptz(self):
        try:
            n = int(self.headers.get("Content-Length") or 0)
            req = json.loads(self.rfile.read(n) or b"{}")
        except Exception:
            return self._json({"ok": False, "error": "bad json"})
        cmd = req.get("cmd")
        try:
            if cmd == "move":
                x = max(-1.0, min(1.0, float(req.get("x") or 0)))
                y = max(-1.0, min(1.0, float(req.get("y") or 0)))
                if x == 0 and y == 0:
                    res = CAM.stop()
                    CAM.moving = False
                else:
                    res = CAM.move(x, y)
                    CAM.moving = True
                    CAM.moving_at = time.time()
            elif cmd == "stop":
                res = CAM.stop()
                CAM.moving = False
            elif cmd == "reset":
                CAM.moving = False
                res = CAM.reset()
            elif cmd == "preset_save":
                pres = load_presets()
                used = {int(k) for k in pres}
                pid = next((i for i in range(1, PRESET_MAX + 1) if i not in used), None)
                if pid is None:
                    return self._json({"ok": False, "error": "预置点已满（%d 个）" % PRESET_MAX})
                name = str(req.get("name") or "").strip()[:20] or "位置%d" % pid
                res = CAM.save_preset(pid, name)
                if res.get("error_code"):
                    return self._json({"ok": False, "error_code": res.get("error_code")})
                pres[str(pid)] = {"name": name}
                save_presets(pres)
                return self._json({"ok": True, "id": pid, "name": name})
            elif cmd == "preset_goto":
                CAM.moving = False
                res = CAM.goto_preset(int(req.get("id") or 0))
            elif cmd == "preset_delete":
                pid = int(req.get("id") or 0)
                res = CAM.clear_preset(pid)
                if not res.get("error_code"):
                    pres = load_presets()
                    pres.pop(str(pid), None)
                    save_presets(pres)
            else:
                return self._json({"ok": False, "error": "unknown cmd"})
        except Exception as exc:
            return self._json({"ok": False, "error": _short(exc)})
        code = res.get("error_code", -1) if isinstance(res, dict) else -1
        self._json({"ok": code == 0, "error_code": code})

    # ---- 声音：WebSocket 推 16k 单声道 s16le PCM（摄像头麦克风，来自同一条 RTSP 连接的音轨） ----
    _WS_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"

    def _ws_audio(self, src):
        key = self.headers.get("Sec-WebSocket-Key")
        if not key or "websocket" not in (self.headers.get("Upgrade") or "").lower():
            return self._send_bytes(400, "text/plain; charset=utf-8", b"websocket only\n")
        accept = base64.b64encode(hashlib.sha1((key + self._WS_GUID).encode()).digest()).decode()
        self.wfile.write(("HTTP/1.1 101 Switching Protocols\r\n"
                          "Upgrade: websocket\r\n"
                          "Connection: Upgrade\r\n"
                          "Sec-WebSocket-Accept: %s\r\n\r\n" % accept).encode())
        self.wfile.flush()
        self.close_connection = True
        src.ensure_started()
        src.touch()
        q = src.subscribe_audio()
        try:
            while True:
                try:
                    pcm = q.get(timeout=1.0)
                except queue.Empty:
                    continue
                n = len(pcm)
                if n < 126:
                    head = bytes([0x82, n])
                elif n < 65536:
                    head = bytes([0x82, 126]) + struct.pack(">H", n)
                else:
                    head = bytes([0x82, 127]) + struct.pack(">Q", n)
                self.wfile.write(head + pcm)
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass
        finally:
            src.unsubscribe_audio(q)

    # ---- MJPEG 推流 -----------------------------------------------------
    def _stream_mjpeg(self, src):
        src.ensure_started()
        src.touch()
        self.send_response(200)
        self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=" + BOUNDARY)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Pragma", "no-cache")
        self.end_headers()

        last_seq = -1
        last_send = time.time()
        try:
            while True:
                src.touch()                  # 客户端还在等（哪怕源在重连）→ 保持“有人看”
                with src.cond:
                    src.cond.wait_for(lambda: src.jpeg is not None and src.seq != last_seq,
                                      timeout=2.0)
                    jpeg, seq = src.jpeg, src.seq
                if jpeg is None or seq == last_seq:
                    if time.time() - last_send > 20:  # 卡太久就断开，让浏览器重连
                        return
                    continue
                last_seq = seq
                last_send = time.time()
                src.touch()
                head = ("--%s\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n"
                        % (BOUNDARY, len(jpeg))).encode()
                self.wfile.write(head + jpeg + b"\r\n")
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, OSError):
            return

    # ---- 抓帧 ----------------------------------------------------------
    def _snapshot(self, src):
        try:
            if src.key == "main":
                jpeg = grab_full_frame("/stream1")
            else:
                src.ensure_started()
                src.touch()
                seq0 = src.seq
                jpeg, _ = src.latest_jpeg(wait=8.0, newer_than=seq0)
                if jpeg is None:
                    raise RuntimeError("还没拿到画面（可能摄像头没连上/超时）")
        except Exception as exc:
            self._send_bytes(503, "text/plain; charset=utf-8",
                             ("截图失败: %s\n" % _short(exc)).encode("utf-8"))
            return
        name = "ipc48aw-%s-%s.jpg" % (src.key, time.strftime("%Y%m%d-%H%M%S"))
        self._send_bytes(200, "image/jpeg", jpeg,
                         {"Content-Disposition": 'inline; filename="%s"' % name})

    # ---- 状态 ----------------------------------------------------------
    def _status(self):
        now = time.time()
        out = {"ip": CFG["ip"], "now": now, "sources": {}}
        for key, s in SOURCES.items():
            out["sources"][key] = {
                "label": s.label,
                "state": s.state,
                "error": s.error,
                "width": s.width,
                "height": s.height,
                "fps": s.fps,
                "kbps": s.kbps,
                "seq": s.seq,
                "age_ms": int((now - s.ts) * 1000) if s.ts else None,
            }
        try:
            st = CAM.ptz_status()
            if st:
                out["ptz"] = {
                    "angle_x": round(float(st.get("angle_x", 0)), 1),
                    "angle_y": round(float(st.get("angle_y", 0)), 1),
                    "moving": CAM.moving,
                }
        except Exception as exc:
            out["ptz"] = {"error": _short(exc)}
        init = CFG.get("init_position") or {}
        if init:
            out["init_position"] = {"angle_x": init.get("angle_x"), "angle_y": init.get("angle_y")}
        self._json(out)


def main():
    ap = argparse.ArgumentParser(description="TL-IPC48AW 浏览器直播 demo")
    ap.add_argument("--host", default=CFG.get("host", "127.0.0.1"),
                    help="监听地址；默认读 config.json 的 host，0.0.0.0 开放给局域网")
    ap.add_argument("--port", type=int, default=int(CFG.get("port", 8765)))
    ap.add_argument("--open", action="store_true", help="启动后自动打开本机浏览器")
    args = ap.parse_args()

    SOURCES["sub"].ensure_started()
    threading.Thread(target=ptz_watchdog, name="ptz-watchdog", daemon=True).start()
    server = LiveServer((args.host, args.port), Handler)
    server.daemon_threads = True
    print("直播台已启动: http://%s:%d/   (Ctrl-C 退出)" % (args.host, args.port), flush=True)
    if args.host in ("0.0.0.0", "::"):
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("10.255.255.255", 1))
            lan_ip = s.getsockname()[0]
            s.close()
            print("局域网访问: http://%s:%d/  （Windows 等机器直接用浏览器打开）"
                  % (lan_ip, args.port), flush=True)
        except Exception:
            pass
    if args.open:
        import webbrowser
        threading.Timer(1.5, lambda: webbrowser.open("http://127.0.0.1:%d/" % args.port)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已退出")


if __name__ == "__main__":
    main()