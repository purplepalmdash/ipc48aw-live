# 路线图 · TL-IPC48AW 直播台

> 一句话：把 TP-LINK 家用云台摄像头（TL-IPC48AW）变成浏览器里的「直播台 + 云台 + 抓帧」。
> 状态标记：`[x]` 已完成 · `[ ]` 待做 · 括号里是验收口径。

## 版本总览

| 版本 | 主题 | 状态 |
|---|---|---|
| v0.1 | 单文件 demo：RTSP→MJPEG 直播台 + 云台控制 + 预置点 + 初始化位置 | 已完成（本仓库现状） |
| v0.2 | 工程化拆分 + P0 性能优化 + Windows 支持 + 文档/CI | 待做 |
| v0.3 | **WebRTC 直通（重点计划）** | 待做 |
| v0.4 | 广域网接入 + 安全（HTTPS / 登录 / DDNS / UDP 端口） | 待做 |
| v1.0 | 可选扩展：录像、事件、模型接入 | 按需 |

---

## v0.1 已完成（现状）

- [x] 网段/端口探测找摄像头（RTSP 554 + Web 80 + 2020），RTSP Digest 认证取流
- [x] 码流探测：stream1 = 3840×2160 H.265 15fps ≈1.86 Mbps；stream2 = 640×360 H.264 15fps ≈253 kbps；AAC 16 kHz 单声道
- [x] `server.py`：单进程 RTSP→MJPEG（共享一条 RTSP 连接、只留最新帧）、子/主码流切换、`/snapshot.jpg` 4K 抓帧
- [x] 云台：本地 HTTP API（stok 登录 tp_encode+RSA），连续转/停/绝对位置/状态；圆盘方向键、档位 1–5、云台复位
- [x] 预置点：保存当前位置 / 查看已存位置 / 去这里 / 删除（本地 `presets.json` 记名字）
- [x] 初始化位置：读实际角度（170.956° / -0.063°）并标定归一化坐标写入 `config.json`
- [x] 画面上沿 1x–5x 数字变焦条（仅画面放大，本机型无光学变焦）
- [x] 局域网监听（`config.json` 的 `host: 0.0.0.0`），Windows 客户端直接用浏览器访问

## v0.2 工程化 + 性能（待做）

**工程化**
- [ ] 按 README 里的结构拆成 `src/ipc48aw_live/`（cli / config / camera_api / source / stream_server / ptz）＋ `web/` 拆 css/js ＋ `scripts/` ＋ `tests/`
- [ ] `README.md`（截图、3 行启动、配置、限制）、`LICENSE`（MIT + 非官方声明）、`config.example.json`（不含密码）、`.gitignore`
- [ ] 单元测试：tp_encode 向量（`Demo@2023` → `t7QgLnMwBTefbwK`）、presets 存取、`/api/ptz` 路由（假 camera）
- [ ] GitHub Actions（ruff + pytest），Gitee 镜像同步
- [ ] `scripts/calibrate_init.py`：读当前角度 → 自动标定 → 写回 `config.json`；页面加「把当前位置设为初始化位置」按钮

**性能（P0，20 行级改动）**
- [x] 有 viewer 才解/编（没客户端时 Source 线程待机，不连 RTSP、不解码不编码）：常驻 CPU 8.4% → **0.0%**；有客户端 touch 后 0.25 s 内拉起，子码流 6 s / 主码流 20 s 无人看自动停（2026-12-27 Linux 实测：空闲 0.0%，页面 3.0 s 首帧，主码流 1600×900 15.0 fps）
- [ ] 预览限帧 10 fps；主码流预览降到 1280 宽 / q65：1 核 → 0.4 核（验收：同一浏览器帧率 ≥ 9 fps 且不卡顿）

**性能（P1）**
- [ ] `to_ndarray` 免 `to_image` 拷贝；JPEG q65（验收：单帧耗时降 20%+）
- [ ] 4K 抓帧复用 main 连接 / 缓存关键帧：2 s → < 0.3 s

**Windows**
- [x] `docs/windows.md`：客户端零安装用法 + 服务端在 Windows 上的跑法
- [x] 用 Chromium 的 Windows UA 回归页面（字体回退 Consolas / 微软雅黑，`request_queue_size=64`，局域网 IP 直连）
- [x] `dist/ipc48aw-live-win64.zip` 免安装整合包：内置 Python 3.12 embeddable + 依赖（av/pillow/requests/cryptography）+ `start.bat`（约 55 MB）
- [x] `.github/workflows/build-windows.yml`：在 windows-latest runner 用 PyInstaller 出单文件 `ipc48aw-live.exe`（workflow_dispatch / tag 触发）
- [x] 在真实 Windows 机器上验收免安装包（2026-12-27，Windows 11：双击 `start.bat` → 中文正常 → 自动开浏览器 → 640×360 直播 / 云台 / 预置点 / 4K 抓帧 / 主码流预览全部通过；记录见 `docs/windows.md` E 节。防火墙放行需管理员手动执行，公用网络下跨设备访问未实测）
- [x] Windows 一键安装包（Inno Setup）：`dist/ipc48aw-live-setup-win64.exe`（约 41 MB），中文向导，可勾选创建开始菜单条目 / 桌面快捷方式（默认勾），卸载清理 `config.json`；2026-12-27 真机验收（`docs/windows.md` F 节）
- [x] 首次运行没有密码时弹「首次设置」对话框（Tk）：填摄像头 IP / 账号 / 设备密码并写回 `config.json`；无 GUI 退回控制台输入，`IPC48AW_NO_PROMPT=1` 可禁用；取消不写配置
- [x] `v0.1.1` tag + Release：`ipc48aw-live-setup-win64.exe` + 重建的 `ipc48aw-live-win64.zip`（含最新 server.py）+ `sha256sums.txt`；README/HANDOFF 下载链接改到 v0.1.1（2026-12-27 已发布）
- [x] 首次设置对话框加「测试连接」按钮：TCP 554/80 → HTTP 登录（只试一次，失败显示 -40401 与剩余次数）→ RTSP DESCRIBE stream2；结果显示在对话框、不写 config.json、后台线程不卡 UI（2026-12-27 真机验收见 `docs/windows.md` F 节）

## v0.3 WebRTC 直通（重点计划，尚未实现）

### 为什么
| 指标 | MJPEG（现状） | WebRTC（目标） |
|---|---|---|
| 端到端延迟 | 100–400 ms | < 300 ms |
| 服务端 CPU（子码流） | ≈ 0.08 核 | ≈ 0（透传不转码） |
| 每个观众下行 | 4.4 Mbps（640×360） | ≈ 0.25 Mbps |
| 浏览器解码 | 软件逐帧 JPEG | 硬件 H.264 |
| 广域网/多人/WiFi | 上行吃紧，N 人 ×4.4 Mbps | N 人 ×0.25 Mbps |

### 方案选型
- 媒体网关用 **go2rtc**（开源单二进制，备选 MediaMTX）；只做 **RTSP → WebRTC 透传**，不转码。
- 只拿 **子码流 stream2（H.264 640×360）**：浏览器 WebRTC 原生支持。
- 主码流是 H.265 4K，**不进 WebRTC**（浏览器支持差、转码太重）；4K 仍走按需抓帧 `/snapshot.jpg?src=main`。
- 保留现有 MJPEG 全量代码作为**兜底**：任何不支持/连不上 WebRTC 的浏览器自动回退。

### 接口设计（不破坏现有）
`config.json` 新增（缺省关闭，关掉时行为与 v0.2 完全一致）：
```json
"webrtc": { "enabled": false, "go2rtc_api": "http://127.0.0.1:1984", "candidates": "" }
```
- 服务端新增：`GET /api/webrtc/config` → `{"enabled": true, "src": "cam_sub"}`；`POST /api/webrtc/offer` → 把 SDP offer 转发给 go2rtc `/api/webrtc?src=cam_sub`，回 answer（避免页面跨端口/CORS）。
- 页面：`RTCPeerConnection` + `<video autoplay muted playsinline>`；3 秒内起不来就回退 `MJPEG <img>`。
- go2rtc 不作为 pip 依赖，由 `deploy/`（compose / systemd）单独拉起；服务端只做探活（`GET /api/streams`）。

### 任务拆分
- [ ] **W1** 选型验证：go2rtc 拉 `rtsp://admin:<pwd>@192.168.1.63:554/stream2`（transport tcp）→ WebRTC，Chrome 能播（验收：SDP 无转码，首帧 < 1.5 s）
- [ ] **W2** 页面：WebRTC `<video>` 播放器 + 状态显示 + 失败自动回退 MJPEG（验收：禁用 WebRTC 时页面与 v0.2 一致）
- [ ] **W3** 信令：`/api/webrtc/offer` 代理 + 会话清理（验收：刷新 5 次不泄漏连接）
- [ ] **W4** 部署：`deploy/` 下载/校验 go2rtc 固定版本；docker-compose 加 go2rtc 服务；systemd unit 依赖
- [ ] **W5** 广域网：`candidates` 写入公网 IP（DDNS）；UDP 8555 端口转发文档；UDP 被挡时 go2rtc TURN 方案
- [ ] **W6** 回归：MJPEG / snapshot / PTZ / preset / init 全不回归；无 WebRTC 环境自动走旧路
- [ ] **W7** 文档 + 录屏 + 数据（延迟、CPU、上行带宽）

### 验收标准（全部满足才算做完）
- Chrome / Edge / Firefox（Win + Linux 桌面）能播，首帧 < 1.5 s，端到端延迟 < 500 ms（秒表实测）
- 服务端 CPU：5 人同时看 < 5% 单核；每观众下行 ≈ 0.25–0.35 Mbps
- 重启/断开 go2rtc 后：页面 5 s 内自愈或回退 MJPEG；`enabled=false` 时行为与 v0.2 完全一致
- 原有功能（云台、预置点、4K 抓帧、初始化位置）不受影响

### 风险与退路
- 浏览器对 H.265 支持差 → 只用 H.264 子码流；4K 走抓帧
- UDP 被运营商/公司网关拦 → go2rtc TURN / TCP 4443 → 回退 MSE/WSS → 最后回退 MJPEG
- go2rtc 二进制分发与许可证 → 不进 pip 包，文档写清下载地址与版本
- 双进程运维 → compose/systemd 统一拉起 + 服务端探活

### 不在 v0.3 范围
4K H.265 实时 WebRTC、WebRTC 音频/对讲、多摄像头、录像。

## v0.4 广域网与安全（待做）
- [ ] Caddy/nginx 反代 + HTTPS（DDNS + Let's Encrypt）＋ 登录鉴权 + 失败限速
- [ ] 只暴露 443；不暴露 8765 明文、更不暴露摄像头 554/80
- [ ] WebRTC 的 UDP 端口转发 / TURN 说明；文档写明「WireGuard/Tailscale 替代方案更安全」
- [ ] 清理日志里的敏感字段；README 安全提示

## v1.0 可选扩展
- [ ] 录像（mp4 分片）与回放
- [ ] 移动侦测/人形事件（探索 `track3` / 本地 API 的 smart 通道）
- [ ] 模型接入：抽帧 → 视觉模型 → 指令 → `/api/ptz`

## 已排除方向（有结论，不再投入）

- **双向语音对讲（浏览器 → 摄像头喇叭）：本地不可行**（2026-12-29 结论）
  - 摄像头硬件有扬声器 + 麦克风（`module_spec.audio = ["speaker","microphone"]`），App 里「语音 / 电话」能用。
  - 但它的语音通道走 **TP-LINK 云端 / P2P 中继**：摄像头 `cloud_config.bind` 显示已绑定 TP-LINK ID；本地 80 / 2020 端口上没有对讲流。
  - 证据：① 173 上 ARP 重定向抓包（手机 192.168.1.35 等 12 台主机的「摄像头」ARP 指向 173 + 转发）两轮 → 来自手机的包为 **0**；② RTSP SDP 无 backchannel（只有 mic 音轨 + track3 TP-LINK）；③ stok API 无 talk/voice/audio 控制模块（`audio`/`voice`/`talk`/`speaker`/`audio_config` 均 -40101，`audio_capability` 为空）；④ Web 后台无音频页面。
  - 保留能力：**摄像头声音 → 浏览器（单向听）** 已实现（`/ws/audio`，AAC 16k → 16k s16le PCM → WebAudio）。
  - 如仍要双向：只能逆 TP-LINK 云/P2P 协议（不做），或换支持 ONVIF Audio Backchannel 的机型（TL-IPC48AW 无 ONVIF）。

## 暂不做（Non-goals）
- 破解/绕过摄像头认证、云端账号绑定
- 支持非 TP-LINK 家用摄像头（本项目只针对 TL-IPC48AW 实测的接口）

> AI生成
