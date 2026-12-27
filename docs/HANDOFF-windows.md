# 交接：Windows 端验收（给 Windows 上的 TeleAgent）

> **状态（2026-12-27）**：首次 Windows 验收（`docs/windows.md` E / F 节）、`v0.1.1` Release 与首次设置「测试连接」均已完成；`docs/TODO-v0.1.1-windows.md` 已归档。

## 背景一句话

「TL-IPC48AW 直播台」在 Linux 上已经跑通：RTSP→MJPEG 直播 + 网页云台（圆盘/转速/复位/预置点）+ 4K 抓帧 + 初始化位置。
另外打了一个 **Windows 免安装包 `ipc48aw-live-win64.zip`**（内置 Python 3.12 embeddable + av/pillow/requests/cryptography，解压双击 `start.bat`）。
**Linux 机器上没有 Windows 环境，所以这个包还没在真 Windows 上跑过** —— 需要你在 Windows 上验收，有问题就修。

## 仓库 / 素材在哪

- 仓库：`ipc48aw-live`（本目录；README.md / ROADMAP.md / docs/windows.md / docs/camera-api.md）
- Windows 包（v0.1.1，公开版，**不含 config.json**）：
  - 一键安装包（推荐）`ipc48aw-live-setup-win64.exe`：<https://github.com/purplepalmdash/ipc48aw-live/releases/download/v0.1.1/ipc48aw-live-setup-win64.exe>
  - 免安装 `ipc48aw-live-win64.zip`：<https://github.com/purplepalmdash/ipc48aw-live/releases/download/v0.1.1/ipc48aw-live-win64.zip>
  - 校验和 `sha256sums.txt`：<https://github.com/purplepalmdash/ipc48aw-live/releases/download/v0.1.1/sha256sums.txt>
  - 仓库：<https://github.com/purplepalmdash/ipc48aw-live> · Gitee 镜像 <https://gitee.com/dash1218/ipc48aw-live>
  - 带配置的私有包：`dist/ipc48aw-live-win64-with-config.zip`（只在作者本机 `dist/`，`config.json` 已填好，别公开）
- 服务端地址/账号：摄像头 `192.168.1.63`，本地账号 `admin`，密码在本地 `config.json`（不入库）。
- 页面：`http://127.0.0.1:8765/`（本机）；`http://<本机IP>:8765/`（局域网）

## 要做的事（验收清单）

1. **解压**：把 zip 解到不含中文、空格的路径，例如 `C:\ipc48aw-live\`。
2. **双击 `start.bat`**，确认：
   - [ ] 控制台中文不乱码（脚本里有 `chcp 65001`）
   - [ ] 1.5 秒后默认浏览器自动打开 `http://127.0.0.1:8765/`
   - [ ] 画面出来：640×360、约 15 fps；右侧读数有值（分辨率 / 帧率 / 云台角度 / 初始化位置）
   - [ ] 云台圆盘：按住右边 → 角度变大；松手 → 停
   - [ ] 云台复位 → 回到 171.0° / -0.1°（= config 的 init_position 170.956 / -0.063）
   - [ ] 保存当前位置 → 列表里出现「1 · 位置1」→ 移动 → 「去这里」→ 回来 → 「删除」
   - [ ] 拍 4K 原图（新标签页，3840×2160）
   - [ ] 切主码流预览（1600×900）
3. **防火墙**：首次启动弹窗 → 勾「专用网络」→ 允许；然后在**同一局域网另一台设备**（手机/另一台电脑）打开 `http://<这台Windows的IP>:8765/`，确认能看能控。
4. **有问题就修**。常见嫌疑（按概率）：
   - `python312._pth` 没生效 → 找不到 `av`/`PIL`（检查 zip 里 `python\python312._pth` 是否含 `Lib\site-packages` 与 `import site`）
   - `av`（PyAV）的 DLL 加载失败 → 看控制台 traceback；试 `python\python.exe -c "import av, PIL, cryptography, requests; print(av.__version__)"`
   - `--open` 没打开浏览器 → 试手动访问；`webbrowser.open` 在部分机器被安全策略拦
   - 路径含中文/空格 → 挪到 `C:\ipc48aw-live`
   - 防火墙没放行 → `netsh advfirewall firewall add rule name="ipc48aw-live" dir=in action=allow protocol=TCP localport=8765`
   - 杀毒/Defender 拦 `python.exe` 或 `av` DLL → 加信任
   - 摄像头连通性：`ping 192.168.1.63`、`python\python.exe -c "import socket;s=socket.create_connection(('192.168.1.63',554),3);print('rtsp ok')"`
   - 非 UTF-8 控制台/编码：控制台乱码 → 看 `start.bat` 的 `chcp 65001`；`PYTHONUTF8=1` 也可
5. **修完回归**：把修好的文件放回 zip（或重打 zip：把 `app/` 改好后重新压缩，根目录名保持 `ipc48aw-live-win64/`）。
6. **记录**：在 `ROADMAP.md` 的「v0.2 工程化 + 性能」→ Windows 小节勾掉“在真实 Windows 机器上验收免安装包”，并把你发现/修复的写进 `docs/windows.md`；`git commit`（有远程就 push）。
7. 可选（加分）：在 Windows 上 `pip install pyinstaller` 试一下 `.github/workflows/build-windows.yml` 里的命令能否打出 `ipc48aw-live.exe`。
8. **边界**：不要改 `server.py` 里已验证的云台/预置点命令语义；不确定的先停下来问。

## 可以拿来调试的命令

```powershell
# 直接看依赖是否 OK
python\python.exe -c "import av, PIL, cryptography, requests; print('deps ok', av.__version__)"

# 不走 bat 手动起
cd C:\ipc48aw-live
set PYTHONUTF8=1
python\python.exe server.py

# 状态
curl http://127.0.0.1:8765/api/status
# 云台复位（回到初始化位置）
curl -X POST http://127.0.0.1:8765/api/ptz -H "Content-Type: application/json" -d "{\"cmd\":\"reset\"}"
```

## 给 Windows TeleAgent 的开场白（直接粘贴）

> 你在 Windows 上接手仓库 `ipc48aw-live` 的 Windows 端验收。先读仓库里的 `README.md`、`ROADMAP.md`、`docs/windows.md`、`docs/HANDOFF-windows.md`。
>
> 背景：「TL-IPC48AW 直播台」在 Linux 上已跑通（RTSP→MJPEG 直播 + 网页云台 + 预置点 + 初始化位置 + 4K 抓帧），并打了 Windows 免安装包 `ipc48aw-live-win64.zip`（内置 Python 3.12 + 依赖，解压双击 `start.bat`）。Linux 上没有 Windows 环境，所以这个包还没在真 Windows 上跑过，需要你验收并修问题。
>
> 任务：
> 1. 拿到 `ipc48aw-live-win64.zip`（GitHub/Gitee Release 附件，或从 Linux 机器的 `dist/` 拷），解压到 `C:\ipc48aw-live`（不要中文/空格路径）。
> 2. 双击 `start.bat`：确认控制台中文正常、浏览器自动打开 `http://127.0.0.1:8765/`、画面 640×360 约 15fps、右侧读数有值。
> 3. 验证：圆盘按住右转 → 角度变大、松手停；「云台复位」回到 171.0° / -0.1°；保存当前位置 → 列表 → 去这里 → 删除；拍 4K 原图；切主码流预览。
> 4. 防火墙：首次弹窗勾「专用网络」后，用同一局域网另一台设备开 `http://<这台Windows的IP>:8765/` 确认能看能控。
> 5. 遇到问题先定位（提示：`python\python.exe -c "import av, PIL, cryptography, requests"` 先看依赖），修完把 zip 重打并在 Windows 上回归。
> 6. 把结论（通过/失败项、修了什么）写进 `ROADMAP.md` 的待办勾选和 `docs/windows.md`，`git commit`。
> 7. 不要改 Linux 侧已验证的云台命令语义；不确定的停下来问我。
>
> 摄像头 `192.168.1.63`，账号 `admin`，密码在 `config.json`（包里带了；若没有就问我）。

> AI生成
