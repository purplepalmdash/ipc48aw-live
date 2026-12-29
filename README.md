# ipc48aw-live

把 **TP-LINK TL-IPC48AW**（800 万像素 4K 云台摄像头）变成浏览器里的「直播台 + 云台遥控 + 抓帧」。
一个 Python 单文件服务 + 一个单页前端，自带 Windows 一键安装包与免安装整合包。

> **非官方工具**：走的是摄像头的本地 RTSP 和本地 HTTP API（网页后台同一套 stok 会话），与 TP-LINK 官方无关；固件升级可能导致接口失效。仅用于你自己的设备。
>
> English: Browser livestream + PTZ console for the TP-LINK TL-IPC48AW camera — RTSP→MJPEG live view, web PTZ wheel / speed / presets / init-position reset, 4K snapshot, Windows portable bundle.

![网页界面](docs/screenshots/web-ui.png)

## 功能

- **直播**：子码流 640×360@15 → MJPEG（约 15 fps）；可切「主码流预览」（4K→1600 宽，按需启动），双击画面全屏
- **云台**：圆形方向盘，按住/拖向哪边就往哪边转（全向），松手停；云台转速 1–5 档；「云台复位」回到 `config.json` 里标定的初始化位置；键盘 `← ↑ ↓ →` 同样可转
- **预置点**：保存当前位置 / 查看已存位置 / 去这里 / 删除（最多 8 个）
- **抓帧**：子码流拍一张 / 4K 原图（3840×2160 JPEG）
- **数字变焦条**：画面上沿 1x–5x 点状条（只是画面放大，本机型没有光学变焦马达）
- **声音（单向）**：点「声音：开」听摄像头麦克风——RTSP 音轨（AAC 16k 单声道）在服务端解成 16 kHz s16le PCM，经 WebSocket `/ws/audio` 推给浏览器，WebAudio 排队播放；再点一次关
- **读数**：分辨率、帧率、输出码率、帧龄、状态、云台角度、初始化位置
- **防失控**：浏览器按住时每 300 ms 续一次 `move`；服务端 1.2 s 没收到续期自动 `stop`
- **Windows 免安装包**：解压双击 `start.bat` 即用（内置 Python 3.12 + 依赖）
- **Windows 一键安装包**：`ipc48aw-live-setup-win64.exe` 双击安装（可勾选创建开始菜单条目 / 桌面快捷方式）；首次运行没有密码会弹「首次设置」对话框填摄像头信息

## 快速开始

> 仓库：GitHub <https://github.com/purplepalmdash/ipc48aw-live> · Gitee 镜像 <https://gitee.com/dash1218/ipc48aw-live>
> **Windows 一键安装包（推荐）v0.1.1**：<https://github.com/purplepalmdash/ipc48aw-live/releases/download/v0.1.1/ipc48aw-live-setup-win64.exe>
> Windows 免安装 zip v0.1.1：<https://github.com/purplepalmdash/ipc48aw-live/releases/download/v0.1.1/ipc48aw-live-win64.zip>（公开版，不含 `config.json`）
> 校验和：<https://github.com/purplepalmdash/ipc48aw-live/releases/download/v0.1.1/sha256sums.txt>

### 1. 源码运行（Linux / macOS / 已装 Python 的 Windows）

```bash
git clone https://github.com/purplepalmdash/ipc48aw-live.git && cd ipc48aw-live
python3 -m pip install av pillow requests cryptography
cp config.example.json config.json     # 填 ip / user / password
python3 server.py                      # → 浏览器打开 http://127.0.0.1:8765/
```

- 开局域网访问：`config.json` 里 `"host": "0.0.0.0"`（或 `python3 server.py --host 0.0.0.0`）
- 启动后自动开浏览器：`python3 server.py --open`
- Windows 上把 `python3` 换成 `py -3`；需要 **Python ≥ 3.12**

### 2. Windows 一键安装包（推荐）

`dist/ipc48aw-live-setup-win64.exe`（约 41 MB，由 `scripts/build_windows_installer.ps1` 用 Inno Setup 构建）：

1. 双击 `ipc48aw-live-setup-win64.exe`（中文向导，不需要管理员）
2. 选安装位置（默认 `%LOCALAPPDATA%\Programs\ipc48aw-live`）
3. 「选择附加任务」里勾选要不要 **创建开始菜单条目** / **创建桌面快捷方式**（默认都勾）
4. 完成页可勾「立即运行」；首次运行没有 `config.json`（或密码为空）会弹「首次设置」对话框，填 IP / 账号 / 设备密码（可先点「测试连接」验证：TCP 554/80 → HTTP 登录 → RTSP stream2，不写配置），再「保存并启动」
5. 卸载：开始菜单里的「卸载 TL-IPC48AW 直播台」或 设置 → 应用（会一并删除 `config.json` / `presets.json`）

窗口关闭即停服务，不常驻后台；任务栏图标需安装后右键快捷方式 →「固定到任务栏」（Windows 10+ 不允许安装包自动固定）。详见 `docs/windows.md` F 节。

### 3. Windows 免安装包（zip）

`ipc48aw-live-win64.zip`（约 54 MB；随 Release 附件发布，**不含 config.json**）——自带 Python 3.12 embeddable 与全部依赖：

1. 解压到任意目录
2. 双击 `start.bat`（会自动打开浏览器）
3. 首次运行没有 `config.json` 时，会在控制台提示填摄像头 IP / 账号 / 设备密码（zip 内嵌 Python 不带 tkinter，所以在控制台里问；安装包版会弹对话框）→ 自动写 `config.json`；也可以先手动把 `config.example.json` 复制成 `config.json` 再改
4. 首次启动 Windows 防火墙弹窗 → 勾「专用网络」→ 允许
   - 注：带摄像头密码的私有包 `ipc48aw-live-win64-with-config.zip` 只在作者本机 `dist/`，**不要传公开 Release**

文档：`docs/windows.md`（客户端用法 / 服务端在 Windows 上跑 / 免安装包 / 单文件 exe / 一键安装包）。

### 前置条件

- 运行机器能访问摄像头：RTSP 554，HTTP 80（云台 API）；本仓库在 10.171.172.0/24 → 192.168.1.63 的路由环境验证过
- 摄像头 RTSP 已开（默认开），知道摄像头的**设备密码**（首次配网时设的，不是 TP-LINK ID 密码）
- Python ≥ 3.12（arm64/x64 均可，需要 PyAV 有轮子的平台）

## 配置 `config.json`

| 字段 | 说明 |
|---|---|
| `ip` | 摄像头 IP，如 `192.168.1.63` |
| `user` / `password` | 摄像头本地账号（`admin`）与设备密码；URL 里会自动转义 |
| `port` | Web 端口，默认 `8765` |
| `host` | `127.0.0.1` 仅本机 / `0.0.0.0` 开放局域网（无鉴权，注意） |
| `init_position.angle_x` / `angle_y` | 初始化位置的云台角度（取自 `ptz.status`，用于页面显示） |
| `init_position.position_pan` / `position_tilt` | 初始化位置对应的 `absolute_move` 归一化坐标（「云台复位」用） |

`config.example.json` 是模板；`config.json`、`presets.json` 已在 `.gitignore`，不要入库。

**初始化位置怎么标定**（换一台相机/固件时）：先用手动方向键把摄像头转到你要的「初始化位置」，读 `GET /api/status` 的 `ptz.angle_x / angle_y`；再用下式换算：

```
position_pan  = (angle_x - 171.04) / 170.87
position_tilt = (angle_y -  37.54) /  52.37
```

（171.04 / 170.87 / 37.54 / 52.37 是实测于本机的两个点：`absolute_move(0,0)` 落 171.04°/37.54°，`(0.5,0)` 落 256.48°，`(0,0.5)` 落 63.73°。换机请按同样方法重测。）`docs/camera-api.md` 有完整过程。

## 页面操作

| 区域 | 操作 |
|---|---|
| 画面 | 双击全屏；上沿点状条 1x–5x 数字放大（点或拖动） |
| 云台圆盘 | 按住（或拖到）方向 → 转；松手/中心白键 → 停；键盘方向键同效 |
| 云台转速 | `+ / −` 1–5 档 → 速度 0.2–1.0（默认 2） |
| 云台复位 | 回到 `init_position` |
| 保存当前位置 / 查看已存位置 | 写入预置点（id 1–8）/ 列表（去这里、删除） |
| 切换码流 | 子码流（640×360）/ 主码流预览（1600 宽） |
| 抓帧 | 子码流快照 / 4K 原图（新标签页打开） |

## HTTP 接口（server.py）

| 路径 | 方法 | 说明 |
|---|---|---|
| `/` | GET | 页面 |
| `/stream.mjpeg?src=sub\|main` | GET | MJPEG 直播（所有浏览器共用一条 RTSP 连接，只保留最新帧） |
| `/snapshot.jpg?src=sub\|main` | GET | 抓帧：sub = 最新子码流帧；main = 4K 原始 JPEG（约 2 s） |
| `/api/status` | GET | 码流状态（宽高/fps/码率/帧龄/state）+ `ptz` 角度 + `init_position` |
| `/api/ptz` | POST | `{"cmd":"move","x":-1..1,"y":-1..1}` / `stop` / `reset` / `preset_save` / `preset_goto`（`id`）/ `preset_delete`（`id`） |
| `/api/presets` | GET | 预置点列表（名字存本地 `presets.json`） |
| `/ws/audio?src=sub` | WebSocket | 16 kHz 单声道 s16le PCM 流（摄像头麦克风，来自同一条 RTSP 连接） |

摄像头本地 API（登录、云台、预置点）的逆向笔记：`docs/camera-api.md`。

## 运行机制

- **一条流**：`Source` 线程拉 RTSP，只存最新一帧的 JPEG（`Condition` 通知）→ 每个 HTTP 客户端各自读最新帧推 MJPEG。
- **有人看才干活**：子码流和主码流都按需抓帧——没人看时线程待机（不连 RTSP、不解码也不编码，CPU ≈ 0）；有人打开页面才拉起（首帧 2–4 s）；子码流 6 s、主码流预览 20 s 无客户端自动停。
- **声音**：同一路 RTSP 的 audio 轨（AAC 16k）也解出来给 `/ws/audio`，不额外占摄像头 RTSP 连接；没人听就不解。
- **云台**：`CameraAPI` 用 stok 会话直连摄像头 HTTP API；登录明文是 `tp_encode(password) + ":" + nonce` 后 RSA-1024。看门狗线程在 1.2 s 内没收到 `move` 续期就发 `stop`。
- **预置点**：摄像头没有列举接口，所以名字记在本地 `presets.json`。

## 已知限制

- MJPEG 是逐帧 JPEG，输出码率比源码流大（子码流 4.4 Mbps、主码流预览 13.8 Mbps）→ v0.3 计划换 WebRTC 透传
- 本机型**没有光学变焦**（`position_zoom_range` 是 0..0），1x–5x 只是前端放大
- 预置点如果是在手机 App 里存的，网页列表看不到（id 1–8 仍可跳转）
- **没有鉴权**，默认给本机/可信局域网用；要上公网等 v0.4（HTTPS + 登录）
- **声音只能单向**（摄像头→浏览器）：摄像头喇叭的实时对讲走 TP-LINK 云端/P2P（已证实本地抓不到流量），本地接口无通道 → 不做双向；详见 docs/camera-api.md §3
- 只适配 TL-IPC48AW-PLUS（固件 1.0.4 Build 260923）；其它型号的 API 未验证
- Windows 免安装包已在 Windows 11 真机验收通过（记录见 `docs/windows.md` E 节；公用网络下局域网访问需手动放行 TCP 8765）

## 路线图

[v0.1 现状 → v0.2 工程化/性能/Windows → v0.3 WebRTC 直通 → v0.4 广域网安全 → v1.0 扩展](ROADMAP.md)

## 目录结构（当前 v0.1）

```
ipc48aw-live/
├─ README.md              本文件
├─ ROADMAP.md             路线图（含 WebRTC 计划任务 W1–W7 与验收标准）
├─ LICENSE                MIT + 非官方声明
├─ config.example.json    配置模板
├─ server.py              服务本体（页面/推流/云台/预置点/抓帧）
├─ web/index.html         单页前端（内联 css/js）
├─ docs/
│  ├─ windows.md          Windows 使用指南（客户端/服务端/免安装包/exe）
│  ├─ camera-api.md       摄像头本地 API 逆向笔记（含标定公式）
│  ├─ deploy-n100.md       Ubuntu 24.04 小主机（Intel N100）部署记录：systemd 常驻 + 开始菜单入口
│  ├─ HANDOFF-windows.md  给 Windows 上的 TeleAgent 的交接说明
│  ├─ TODO-v0.1.1-windows.md  下一步给 Windows 侧的 TODO（v0.1.1 Release + 测试连接）
│  └─ screenshots/        页面截图 + 两张手机 App 云台截图（对照用）
├─ deploy/linux/          systemd unit + 开始菜单 .desktop + 图标 svg（Ubuntu 部署用）
├─ scripts/
│  ├─ build_windows_bundle.sh   重新打 Windows 免安装包（Linux 上跑）
│  └─ build_windows_installer.ps1  在 Windows 上打一键安装包（Inno Setup，产出 dist/ipc48aw-live-setup-win64.exe）
├─ installer/
│  ├─ ipc48aw-live.iss      Inno Setup 安装脚本（开始菜单/桌面快捷方式勾选项、卸载）
│  ├─ ChineseSimplified.isl 安装向导中文语言文件（来自 Inno Setup 官方仓库）
│  └─ start.bat            安装目录里的启动脚本
└─ .github/workflows/build-windows.yml   在 windows-latest 上编单文件 exe
```

v0.2 计划拆成 `src/ipc48aw_live/{cli,config,camera_api,source,stream_server,ptz}.py` + `web/{style.css,app.js}` + `tests/`（见 ROADMAP）。

## 开发

- 依赖：`av`、`pillow`、`requests`、`cryptography`（其余 stdlib）
- 测试（规划 v0.2）：`tp_encode` 向量（`Demo@2023` → `t7QgLnMwBTefbwK`）、presets 存取、`/api/ptz` 路由
- Windows 免安装包重打：`bash scripts/build_windows_bundle.sh`（下载 python.org embeddable + pip 目标平台轮子 + zip）
- Windows 一键安装包重打：`powershell -ExecutionPolicy Bypass -File scripts\build_windows_installer.ps1`（需 Inno Setup 6.5+ 和一个已解压的 win64 包的 `python\` 目录；脚本会把本机完整 Python 3.12 的 tkinter 注入内嵌 Python）
- 首次运行向导：`server.py` 的 `load_config()` —— 没有 `config.json` 或 `password` 为空时弹 Tk 对话框（无 GUI 退回控制台；`IPC48AW_NO_PROMPT=1` 可禁用）
- 单文件 exe：见 `.github/workflows/build-windows.yml`

## 许可与免责

MIT（见 `LICENSE`）。本项目与 TP-LINK 无任何关联；接口来自对自有设备的观察，仅供学习与自用；请勿用于他人设备。

> AI生成
