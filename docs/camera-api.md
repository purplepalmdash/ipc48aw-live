# TL-IPC48AW 本地 API 笔记（逆向记录）

> 全部来自对自有设备的观察 + 抓包 + 网页端 JS 分析；**非官方文档**，固件升级可能失效。
> 设备：TL-IPC48AW-PLUS，固件 1.0.4 Build 260923 Rel.42622n，硬件 6.0。
> 开放端口：80（Web 后台 + HTTP API）、554（RTSP）、2020（TP-LINK 私有，不出 HTTP）；**没有 ONVIF**（`/onvif/*` 全 404）。

## 1. RTSP

```
主码流  rtsp://admin:<密码>@192.168.1.63:554/stream1    → H.265 Main L5.0  3840×2160 15fps  ≈1.86 Mbps
子码流  rtsp://admin:<密码>@192.168.1.63:554/stream2    → H.264 Baseline   640×360 15fps   ≈253 kbps
音频    AAC 16 kHz 单声道（mpeg4-generic），两路都有；track3 = application/TP-LINK（SETUP/PLAY 成功但 4s 0 字节，疑似事件通道）
```

- 认证：`OPTIONS` 免认证 200；`DESCRIBE` 未认证 401，`WWW-Authenticate: Basic` + `Digest`，realm = `TP-LINK IP-Camera`
- 密码里的 `@` 等字符在 URL 里要转义（`%40`）；`curl`/PyAV/ffmpeg 均可用
- 同一路同时 2 个客户端 PLAY 正常；打开到首帧约 2–2.4 s（含握手）

## 2. HTTP API（stok 会话）

Web 后台（`/pc/*.htm`）就是这套：登录拿 `stok`，之后所有请求 `POST http://<ip>/stok=<stok>/ds`，body 是 JSON。

### 2.1 登录（`encrypt_type=2` / RSA）

```
1) POST /  {"method":"get","user_management":{"name":["get_encrypt_info"]}}
   → {"data":{"key":"<urlencode 的 base64 DER(SPKI)>","nonce":"<8位>","encrypt_type":["1","2","3"],...},"error_code":-40401}
   key 是 1024-bit RSA 公钥（DER 161 字节，modulus 在 "\x02\x81\x80" 之后 128 字节，e=65537）。
   注：cryptography.load_der_public_key 拒收这个 key，手拆模数/指数构 RSAPublicNumbers 即可；openssl 能正常读。

2) 明文 = tp_encode(password) + ":" + nonce
   tp_encode（与网页端 orgAuthPwd 一致）：
     a = "RDpbLfCPsJZ7fiv"                       # 16 字节
     c = "yLwVl0zKqws7LgKPRQ84Mdt708T1qQ3Ha7xv3H7NyU84p21BriUWBU43odz3iP4rBL3cD02KZciXTysVXiV8ngg6vL48rPJyAUw0HurW20xqxv9aYb4M9wK1Ae0wlro510qXeU07kV57fQMc8L6aLgMLwygtc0F10a0Dg70TOoouyFhdysuRMO51yY5ZlOZZLEal1h0t9YQW0Ko7oBwmCAHoic4HYbUyVeU3sfQ1xtXcPcf1aT303wAQhv66qzW "
     out = ""
     for p in range(max(len(a), len(pwd))):
         l = ord(a[p]) if p < len(a) else 187
         r = ord(pwd[p]) if p < len(pwd) else 187
         out += c[(l ^ r) % len(c)]
   向量： "Demo@2023" → "t7QgLnMwBTefbwK"

3) RSA PKCS#1 v1.5 加密 → base64 → URL 编码（percent-encode）
4) POST /  {"method":"do","login":{"username":"admin","password":"<上一步>","encrypt_type":"2"}}
   → 200 {"user_group":"root","stok":"<stok>","error_code":0}
   失败： -40401，data 里带 time/max_time（约 10 次上限，别乱猜密码）；HTTP 401 表示 stok 失效（重登即可）
```

网页端 JS 佐证：`$.dynEncryptPwd(pwd)` = RSA(pwd + ":" + nonce)；`$.auth(username, orgAuthPwd(pwd), ...)`，`orgAuthPwd` 即上文的 `tp_encode`。

### 2.2 重要坑

**很多未知命令/字段会返回 `{"error_code":0}`，不报错**。所以探测时必须用 `ptz.status` 的角度/速度为 oracle（发完看角度有没有动）。

### 2.3 云台（module `ptz`）

| 动作 | 请求（`POST /stok=<stok>/ds`） | 说明 |
|---|---|---|
| 能力 | `{"method":"get","ptz":{"name":["capability"]}}` | `position_pan_range`/`position_tilt_range` = [−1,1]；**`position_zoom_range`=[0,0] 说明本机无光学变焦**；`preset_supported:1`、`preset_number_max:8`、`speed_pan_max:1.0` |
| 状态 | `{"method":"get","ptz":{"name":["status"]}}` | `angle_x`, `angle_y`, `angle_x_osd`, `angle_y_osd`, `speed_x/y/z`, `multiple`(恒 1.0), `focal_len`… |
| 家 | `{"method":"get","ptz":{"name":["home"]}}` | `is_default:"on"`, `position_pan:"-1"`, `position_tilt:"1"` → 即 0°/90° |
| 连续转 | `{"method":"do","ptz":{"continuous_move":{"velocity_pan":"0.5","velocity_tilt":"0"}}}` | **pan 正 = 视角向右（angle_x 增大）**（前视对比截图确认）；**tilt 正 = 向上（抬头）**；约 −1..1；实测 0.2→speed_x 88、0.5→220、1.0→352（内部单位；0.5 约 22°/s） |
| 停 | `{"method":"do","ptz":{"stop":"null"}}` | 停后还有约 3° 惯性 |
| 绝对位置 | `{"method":"do","ptz":{"absolute_move":{"position_pan":"0","position_tilt":"0","position_zoom":"0"}}}` | 见下方标定；到达后自动停（不精确，有惯性） |
| 归位 | `{"method":"do","ptz":{"goto_home_position":"null"}}` | **返回 0 但不动作（固件空转）**，不要用；改用 absolute_move 到目标坐标 |
| 校准 | `{"method":"do","ptz":{"calibrate":"null"}}` | 返回 0（未深测） |

**绝对位置标定（本机实测，线性）**

```
angle_x = 171.04 + 170.87 × position_pan
angle_y =  37.54 +  52.37 × position_tilt
```

| absolute_move(pan, tilt) | 实测 angle_x / angle_y |
|---|---|
| (0, 0) | 171.04° / 37.54°　← **注意：不是初始化位置** |
| (0.5, 0) | 256.48° / 37.54° |
| (0, 0.5) | 171.04° / 63.73° |
| (−1, 1) | 0° / 90° |

本机的「初始化位置」是摄像头实际停在的角度 **170.956° / −0.063°**，反推坐标 `position_pan = −0.0005`、`position_tilt = −0.715`（写进了 `config.json` 的 `init_position`）。换机时：把摄像头转到你想要的初始化位置 → 读 `angle_x, angle_y` → 套上面公式。

### 2.4 预置点（module `preset`）

| 动作 | 请求 | 说明 |
|---|---|---|
| 保存 | `{"method":"do","preset":{"set_preset":{"name":"home","save_ptz":"1","id":"3"}}}` | → `{"name":"home","id":"3","error_code":0}`；`id` 可指定（1–8），不传则自动分配 |
| 跳转 | `{"method":"do","preset":{"goto_preset":{"id":"3"}}}` | 实测云台回到保存角度 |
| 删除 | `{"method":"do","preset":{"clear_preset":{"id":"3"}}}` | 0；之后再 goto → `-64321` |
| 删除（另一名字） | `remove_preset` | 试过的形态都报 `-40103`/`-64302`（未找到正确用法，用 clear_preset） |
| 读配置 | `{"method":"get","preset":{"name":["preset_config"]}}` | `{"image_freeze_enabled":"0","speed":"1.000000"}` |
| **列举** | 试过 `{"method":"get","preset":{"name":["preset_config"],"table":["preset"]}}` 与多种 table/name 组合 | **只返回 `{"error_code":0}`，没有条目 → 没有可用的枚举接口**；预置点名字由调用方本地保存（`presets.json`） |

### 2.5 其它看过的模块

- `{"method":"get","device_info":{"name":["info"]}}` → 型号/固件/硬件版本
- `{"method":"get","function":{"name":["module_spec"]}}` → 能力表（`"ptz":"1"`, `"target_track":"1"`, `"smart_detection":"1"`, …）
- `{"method":"get","target_track":{"name":["target_track_info"]}}` → 人形追踪开关（本机 enabled=off）
- 社区参考（TP-LINK 其它型号的同类 API）：`led`、`lens_mask`、`msg_alarm`、`motion_detection`、`record_plan`、`greeter`、`system.reboot` 等，语法类似；本机未逐一验证。
- 网页后台（`/pc/*.htm`）只有 设备信息/平台接入/一键诊断/系统日志/系统设置，**没有云台页面** → 云台只能靠这套 API。

### 2.6 错误码（常见）

| code | 含义（观测） |
|---|---|
| 0 | 成功（**未知字段也常回 0**，务必用状态做 oracle） |
| −40101 | 未知模块 / 未知字段名 |
| −40106 | `continuous_move` 参数不合法（字段不对） |
| −64302 | 参数错误（absolute_move / relative_move 用错过） |
| −64321 | 预置点不存在（clear 后 goto） |
| −40103 | 参数错误 |
| −40401 | 登录失败 / 需要加密信息 |

### 2.7 参考

- 社区仓库 `yinkaisheng/tplink-ipc-control`（fork 自 `xiaodong-lx` / 源头 `likaci/mercury-ipc-control`）的 README 里记录了旧版同族型号的 `motor` / `preset` 命令名，对猜字段有帮助。
- 本文档的 `ptz` 模块名、`continuous_move`、`absolute_move` 字段（`velocity_pan` / `position_pan` 等）为本机实测得出。

> AI生成

## 3. 语音

### 3.1 摄像头 → 客户端（可听）

- RTSP SDP：`m=audio 0 RTP/AVP 104` + `a=rtpmap:104 mpeg4-generic/16000/1` → AAC-LC 16 kHz 单声道（stream1 / stream2 都有）。
- 服务端用 PyAV `AudioResampler(s16, mono, 16000)` 解成 s16le PCM，经 `/ws/audio` 推给浏览器。
- SDP 里**没有 backchannel / speaker 轨**（只有麦克风音轨 + `track3 application/TP-LINK`）。

### 3.2 客户端 → 摄像头喇叭（对讲）：本地不可行（2026-12-29 结论）

- 硬件层面支持：`module_spec` 的 `"audio": ["speaker", "microphone"]`，手机 App 里有「语音 / 电话」。
- 本地接口找不到放音通道：
  - stok API：`audio` / `voice` / `talk` / `speaker` / `audio_config` 等模块名都返回 `-40101`；`audio_capability.capability` 是空对象。
  - 摄像头 Web 后台（`/web-static` 下 js/str）里搜不到 audio 相关字样，也没有音频页面。
  - RTSP 无 backchannel。
- 抓包验证（173 上 ARP 重定向）：把手机（192.168.1.35）等 12 台主机的「192.168.1.63」ARP 指向 173 并手动转发，两轮共 ~8 分钟窗口内**来自手机的包 = 0**（只看到 192.168.1.172 的 VM 在调 HTTP API）。
- 摄像头自己的 `cloud_config.bind` 显示**已绑定 TP-LINK ID**（账号信息略）→ 推断 App 的「语音」走 TP-LINK 云端 / P2P 中继，不经过本地 80 / 2020。
- 结论：本项目只提供「摄像头声音 → 浏览器」单向听；实时对讲不再尝试（只能逆云端/P2P，或换支持 ONVIF Audio Backchannel 的机型）。
