# Windows 使用指南

分两种角色：**Windows 当客户端（推荐，零安装）** 和 **Windows 当服务端（可选，把 server.py 跑在 Windows 上）**。

---

## A. Windows 当客户端：什么都不用装

服务端（Linux 主机）已监听局域网：`config.json` 里 `"host": "0.0.0.0"`，启动时会打印

```
局域网访问: http://10.171.172.223:8765/  （Windows 等机器直接用浏览器打开）
```

Windows 上：

1. 打开 **Edge / Chrome / Firefox**（Win10/11 自带 Edge 就行；不要用 IE11）
2. 地址栏输入 `http://10.171.172.223:8765/`（换成你服务端的实际 IP）
3. 直接用：
   - 画面自动出来；右侧是云台圆盘、云台转速、云台复位、预置点、抓帧
   - 圆盘上按住方向拖动 = 转，松手停；中间白键 = 停；双击画面全屏；键盘 `← ↑ ↓ →` 也行
   - 「拍 4K 原图」会在新标签页打开 3840×2160 的 JPEG

### 防火墙 / 网络

- Windows 作为客户端：**出站默认放行，不需要动 Windows 防火墙**。
- 服务端那台 Linux：本次实测 iptables 默认策略 ACCEPT，不需要额外放行；若你机器开了 ufw/firewalld，需要放行 `tcp 8765`。
- Windows 与服务端不在一个网段时，要先保证路由可达（在 Windows 上 `ping 服务端IP` 能通）。
- 多个 Windows 同时看没问题：服务端共用一条 RTSP 连接，每个浏览器各收一份 MJPEG（约 4.4 Mbps）。

### 排错清单

| 现象 | 检查 |
|---|---|
| 打不开网页 | 服务端 `ss -ltn \| grep 8765` 应是 `0.0.0.0:8765`；Windows 上 `ping 服务端IP` |
| 页面开了但画面一直“连接中” | 服务端进程还在吗；`curl http://服务端IP:8765/api/status` 看 `sources.sub.state` 是不是 live |
| 云台按钮没反应 | 云台走摄像头 HTTP API（80 端口），确认服务端到 `192.168.1.63:80` 可达 |
| 字体/图标不对 | 页面字体已回退 Consolas + 微软雅黑；若是 IE 内核请换 Edge/Chrome |

### 想让 Windows 上用起来更“像应用”

- Edge / Chrome 地址栏右侧 → “将此站点作为应用安装”，或桌面快捷方式：
  `msedge --app=http://10.171.172.223:8765/`
- 全屏用 `F11`，或者双击画面。

### 浏览器兼容性

页面用了 pointer events、fetch、CSS aspect-ratio：需要 **Chromium 88+ / Firefox 89+ / Safari 15+**。Win10/11 的 Edge（Chromium）全版本都没问题，Win7 的 IE11 不行。

---

## B. Windows 当服务端（可选）

想把 `server.py` 跑在某台 Windows 机器上（而不是 Linux）也可以，代码是纯 Python，没用到 Linux 专有特性。

1. 装 **Python 3.12+**（python.org 安装包，记得勾 **Add python.exe to PATH**）
2. 拉代码后在项目目录执行：
   ```powershell
   py -3 -m pip install av pillow requests cryptography
   ```
   （`PyAV` 有官方 Windows wheel，自带 ffmpeg 库；不需要编译）
3. 把 `config.json` 放好（摄像头 IP/账号/密码、`port`、`host: "0.0.0.0"`、`init_position`）
4. 启动：
   ```powershell
   set PYTHONUTF8=1
   python server.py
   ```
   首次启动 Windows Defender 防火墙会弹窗，勾选 **专用网络 → 允许访问**；
   或者手工放行：
   ```powershell
   netsh advfirewall firewall add rule name="ipc48aw-live" dir=in action=allow protocol=TCP localport=8765
   ```
5. 本机浏览器 `http://127.0.0.1:8765/`；局域网其它机器 `http://<这台Windows的IP>:8765/`

**开机自启（替代 systemd）**：任务计划程序 → 创建基本任务 → 触发器“用户登录时” → 操作“启动程序”：程序 `python.exe`（或 `py.exe`），参数 `server.py`，起始于项目目录。

**注意**
- 代码里 `sys.path.insert(0, BASE/.temp/pylibs)` 在 Windows 上无害：目录不存在就直接从 site-packages 导入。
- `presets.json` 会写在项目目录里，请确保该目录可写。
- Windows 自己做服务端时同样建议不要把这个端口裸露到公网（公网请走 v0.4 的 HTTPS + 登录方案）。

> AI生成


---

## C. Windows 免安装整合包（不会配环境时首选）

`dist/ipc48aw-live-win64.zip`（约 55 MB）里已经自带 Python 3.12 运行环境和全部依赖，**不用装 Python**：

1. 解压到任意目录
2. 双击 `start.bat`
3. 浏览器自动打开 `http://127.0.0.1:8765/`；启动窗口里也会打印局域网地址
4. 首次启动 Windows 防火墙会弹窗 → 勾「专用网络」→ 允许访问

- 公开包里**不含 `config.json`**：首次运行 `start.bat` 时会在控制台提示填摄像头 IP / 账号 / 设备密码（zip 内嵌 Python 不带 tkinter，所以在控制台里问），自动写回 `config.json`；也可以先手动把 `config.example.json` 复制成 `config.json` 改好；私有包自带 `config.json`，直接改它即可
- 只想本机看，不想暴露给局域网：把 `config.json` 里 `"host"` 改回 `"127.0.0.1"`（默认就是 `127.0.0.1`）
- 目录里的 `python\` 是 Python 3.12 embeddable（含 `vcruntime140.dll`），`Lib\site-packages` 是 pip 装好的 av / pillow / requests / cryptography
- 不改系统、不写注册表：整个文件夹删掉即卸载

## D. 单文件 exe（可选）

最省事的是上面的整合包；想要“一个 exe”也可以：

- 仓库里 `.github/workflows/build-windows.yml` 会在 GitHub 的 `windows-latest` runner 上用 PyInstaller 构建 `ipc48aw-live.exe`（`workflow_dispatch` 手动触发，或推 `v*` tag），从 Actions 的 Artifact 下载。
- 用法：把 `ipc48aw-live.exe` 放任意目录，旁边放一份 `config.json`（把 `config.example.json` 复制改名并填好），双击。
- 说明：PyInstaller onefile 每次启动先解压到临时目录，首启多 1–2 秒；`web/` 已打进 exe，`config.json` / `presets.json` 必须跟 exe 放在同一目录。
- 为什么不在 Linux 上直接生成 exe：PyInstaller 不支持交叉编译，Wine 方案不稳；所以 exe 交给 Windows runner/本机 PyInstaller 出。Linux 侧能做的是上面那个“自带 Python 的 zip 整合包”。

---

## E. 真机验收记录（2026-12-27，Windows 11 家庭中文版 build 26300）

对象：Release 附件 `ipc48aw-live-win64.zip`（54.6 MB，v0.1 构建，内置 Python 3.12.10 + av/Pillow/requests/cryptography），解压到 `C:\ipc48aw-live`（无中文/空格路径），从 `D:\workspace\ipc48aw-live\config.json` 复制一份带密码的 `config.json` 后，**双击 `start.bat`** 验收。

| 验收项 | 结果 |
|---|---|
| 内置依赖导入：`av 19.1.0 / Pillow 13.0.0 / requests 2.34.2 / cryptography 51.0.1` | 通过 |
| `start.bat`：控制台中文正常（`chcp 65001` 生效）；约 1.5 s 后自动用默认浏览器（本机 Edge）打开 `http://127.0.0.1:8765/` | 通过 |
| 子码流直播：640×360、14–15 fps；右侧读数（分辨率 / 帧率 / 输出码率 / 帧龄 / 状态 / 云台角度 / 初始化位置）均有值 | 通过 |
| 云台圆盘按住右拖：`angle_x` 171.0° → 194.3°（`moving:true`）；松手后停（`moving:false`，停后有约 3° 惯性） | 通过 |
| 云台复位：回到 171.0° / -0.1°（= `init_position` 170.956 / -0.063） | 通过 |
| 预置点：保存当前位置 → 列表出现「1 · 位置1」→ 左移到 153.9° →「去这里」回到 171.0° → 删除后列表清空 | 通过 |
| 拍 4K 原图：新标签页打开，JPEG 3840×2160（约 1.7 MB） | 通过 |
| 切主码流预览：1600×900 MJPEG（本机 7–12 fps，暖机后约 12 fps），切回子码流正常 | 通过 |
| `host: 0.0.0.0` 启动：控制台打印局域网地址 `http://<本机IP>:8765/`；本机用该局域网 IP 访问页面/API 正常 | 通过 |

**结论与注意**

- 代码无需修改：`server.py`、`web/index.html` 与仓库 `main` 一致，Windows 11 真机上未发现功能缺陷（zip 里的 README/ROADMAP/HANDOFF 比仓库 `main` 旧一版文档，不影响运行）。
- **防火墙坑（Windows 11）**：本机 WLAN 的网络类别是「公用」，入站默认阻止。首次启动若把防火墙弹窗直接关掉/拒绝，Windows 会给 `python\python.exe` 生成两条「公用」入站**阻止**规则（TCP/UDP 各一条），同一局域网的其他设备会被挡住；此时需以管理员身份放行 TCP 8765：
  ```powershell
  # 删掉弹窗被忽略后自动生成的阻止规则（按程序路径匹配）
  Get-NetFirewallApplicationFilter | Where-Object { $_.Program -eq 'C:\ipc48aw-live\python\python.exe' } |
    Get-NetFirewallRule | Where-Object { $_.Action -eq 'Block' } | Remove-NetFirewallRule
  # 放行 8765（仅限本整合包的 python.exe）
  New-NetFirewallRule -DisplayName "ipc48aw-live" -Direction Inbound -Protocol TCP -LocalPort 8765 `
    -Program "C:\ipc48aw-live\python\python.exe" -Action Allow -Profile Any
  ```
- 跨设备访问（手机/另一台电脑开 `http://<这台 Windows 的 IP>:8765/`）：**未实测**。本机实测已有「公用」入站**阻止**规则，其他设备会被挡；需管理员权限执行上面的放行命令（本次验收会话非管理员，UAC 提权未通过，未能写入防火墙规则），再用第二台设备确认能看能控。

---

## F. Windows 一键安装包（setup.exe，普通用户推荐）

`dist/ipc48aw-live-setup-win64.exe`（约 41 MB，Inno Setup 6 打包）把免安装包做成了标准 Windows 安装向导：

1. 双击 `ipc48aw-live-setup-win64.exe`（中文向导，**不需要管理员权限**）
2. 「选择目标位置」：默认 `%LOCALAPPDATA%\Programs\ipc48aw-live`（可改）
3. 「选择附加任务」：两个勾选项（默认都勾上）——**创建开始菜单条目** / **创建桌面快捷方式**
4. 「准备安装」→ 安装 → 完成页可勾「立即运行 TL-IPC48AW 直播台」
5. 装完：开始菜单出现 `TL-IPC48AW 直播台` 文件夹（启动 + 卸载两个快捷方式）；桌面有快捷方式（若勾选）
   - 快捷方式直接跑安装目录的 `start.bat`：开一个控制台窗口 + 自动开浏览器；**关掉控制台窗口即停止服务**（不常驻后台、无开机自启）
6. 卸载：开始菜单里的「卸载 TL-IPC48AW 直播台」或 设置 → 应用；会一并删除 `config.json` / `presets.json`

**首次运行（没有密码时）**

- 安装包里**不带 `config.json`**（只有 `config.example.json` 模板）。首次双击快捷方式 / `start.bat` 时，若没有 `config.json` 或 `password` 为空，会弹出 **「TL-IPC48AW 直播台 · 首次设置」** 对话框：
  - 摄像头 IP（默认取模板里的 `192.168.1.63`）
  - 账号（默认 `admin`）
  - 设备密码（掩码输入，可勾「显示密码」）
  - 点「保存并启动」/ 回车：写入安装目录的 `config.json` → 继续启动服务并打开浏览器；点「取消」/ Esc：退出，不写配置
  - 点「**测试连接**」：不关闭窗口、不写 `config.json`，在后台线程依次探测 **TCP 554 / 80 → HTTP 登录（只试一次，失败显示 `-40401` 与设备返回的剩余次数）→ RTSP `DESCRIBE stream2`**，结果显示在窗口里（成功绿色、失败红色，说清哪一步）；测试期间按钮变「测试中…」并禁用，界面不卡
- 对话框依赖内嵌 Python 的 tkinter（安装包已注入 tcl/tk）；**没有图形界面时**（例如无桌面的 Linux、管道里跑）自动退回控制台输入；设 `IPC48AW_NO_PROMPT=1` 可禁用询问（直接退出）。
- 已经填过密码（`config.json` 有 `password`）时不会再弹。

**任务栏快捷方式说明**：Windows 10/11 起系统不允许安装程序自动把图标固定到任务栏（没有受支持的接口），所以安装向导只提供「开始菜单」「桌面」两个勾选项；想要任务栏图标的话，安装后右键快捷方式 →「固定到任务栏」。

**重新打安装包（Windows 上）**

```powershell
# 需要：Inno Setup 6.5+（ISCC.exe）、一个已装好依赖的 win64 包 python 目录、带 tkinter 的完整 Python 3.12
powershell -ExecutionPolicy Bypass -File scripts\build_windows_installer.ps1
# 可选参数：-PythonDir C:\ipc48aw-live\python  -TkSource <完整 Python 目录>  -Iscc <ISCC.exe 路径>
# 产出：dist\ipc48aw-live-setup-win64.exe
```

安装脚本在 `installer/ipc48aw-live.iss`（中文语言文件 `installer/ChineseSimplified.isl`、启动脚本 `installer/start.bat`）。

**验收（2026-12-27，Windows 11）**

| 验收项 | 结果 |
|---|---|
| 向导页面中文正常；默认目录 `%LOCALAPPDATA%\Programs\ipc48aw-live`；任务页两个勾选项默认勾选 | 通过 |
| 静默安装（`/VERYSILENT`）退出码 0，约 7 s；开始菜单出现 `TL-IPC48AW 直播台` 文件夹（启动 + 卸载），桌面快捷方式指向安装目录 `start.bat`，注册表卸载项正确 | 通过 |
| 无 `config.json` 首次运行：弹出「首次设置」对话框；粘贴密码 + 回车后 `config.json` 写对（含模板里的 `init_position`），服务子码流 640×360、14.5 fps live；Esc 取消不写配置 | 通过 |
| 已有 `config.json`（带密码）启动：不弹框，直接直播 | 通过 |
| 卸载（`unins000.exe /VERYSILENT`）退出码 0：安装目录、开始菜单文件夹、桌面快捷方式、注册表项、`config.json` 全部清理干净 | 通过 |

**「测试连接」验收（2026-12-27，Windows 11）**

| 验收项 | 结果 |
|---|---|
| 正确密码点「测试连接」→ 绿色「连接成功：HTTP 登录 OK，RTSP stream2 200」（约 0.3 s）；不写 `config.json`；再「保存并启动」→ 640×360、13.8 fps live | 通过 |
| 故意填错密码 → 红色「登录失败（-40401）：设备密码不对（剩余 9 次）」（剩余次数取设备应答 `data.time`）；不写 `config.json`；只试一次不重试 | 通过 |
| 不可达 IP（192.0.2.1）→ 约 3.0 s 返回「连不上 192.0.2.1:554（RTSP）— 检查 IP / 同网段 / 防火墙」；测试期间按钮「测试中…」禁用、界面不卡 | 通过 |
| Esc 取消不写配置；控制台回退（无 tkinter 的 zip 同款内嵌 Python）仍可用：提示填 IP / 账号 / 密码 → 写 `config.json` → 640×360 live | 通过 |

> 顺带修复：`_short()` 现在会把异常信息里的 `rtsp://user:password@host` 打码（此前 RTSP 连接失败时 `/api/status` 的 `error` 字段会带出明文密码）。

> 说明：安装包不含任何摄像头密码（已确认 setup exe 内无密码字节、无 `config.json`）。安装包未做代码签名，从网络下载后若出现 SmartScreen 提示属正常，点「仍要运行」即可。

> AI生成
