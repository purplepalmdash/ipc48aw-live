# TODO（给 Windows 侧）：v0.1.1 Release + 首次设置「测试连接」

> 来源：Linux 侧对 53256c8 / 71a8a64 的 review（2026-12-27）。
> 现状：一键安装包（Inno Setup）与 Tk 首次设置对话框已合入 main，但 **v0.1.1 还没发出去**，首次设置也还只是"非空校验"。

---

## 任务 A：补 v0.1.1 tag 与 Release

### A1. 重打 `ipc48aw-live-win64.zip`
现在 GitHub Release v0.1 里的 zip 是 2026-12-26 打的，**server.py 是旧版**（没有首次设置对话框）。需要重打一份含最新 main 的：

- 在 Linux 侧或 Windows Git Bash：`bash scripts/build_windows_bundle.sh`
  - 之后把 `config.example.json` 名字对、把 `docs/`、`README.md`、`ROADMAP.md`、`LICENSE` 都带进去
- 或手工：解压旧 zip，用仓库最新文件覆盖 `server.py` / `web/` / `docs/` / `README.md` / `ROADMAP.md` / `LICENSE`（`python\` 目录不动），重新压缩，根目录保持 `ipc48aw-live-win64/`
- 要求：zip 里 **不含 `config.json`**（公开版）；含 `start.bat`；`python\python312._pth` 仍是
  `python312.zip` / `.` / `Lib\site-packages` / `import site`

### A2. 安装包
- `powershell -ExecutionPolicy Bypass -File scripts\build_windows_installer.ps1` → `dist\ipc48aw-live-setup-win64.exe`
- 核对 `installer/ipc48aw-live.iss` 的 `AppVersion` 与 tag 一致（现为 `0.1.1`）
- 安全自检：解出来的 payload 里搜一遍 `config.json` / 密码明文，确认都没有

### A3. tag + Release
```bash
git tag -a v0.1.1 -m "v0.1.1 — Windows 一键安装包 + 首次设置对话框 + 测试连接"
git push origin v0.1.1
git push gitee  v0.1.1
```
GitHub Release（tag `v0.1.1`）附件三个：
- `ipc48aw-live-setup-win64.exe`（推荐）
- `ipc48aw-live-win64.zip`（新打的公开版）
- `sha256sums.txt`（`sha256sum` 输出的两行：`<hash>  ipc48aw-live-win64.zip` / `<hash>  ipc48aw-live-setup-win64.exe`）

Release notes 模板：
```
v0.1.1 — Windows 一键安装包 + 首次设置

- Windows 一键安装包（Inno Setup，约 41 MB）：中文向导、免管理员、可勾选开始菜单/桌面快捷方式，卸载清 config.json/presets.json
- 首次运行无密码时弹「首次设置」对话框（Tk）：填 IP / 账号 / 设备密码写回 config.json；无 GUI 退回控制台；IPC48AW_NO_PROMPT 可禁用
- 「测试连接」按钮（见下）
- 重建的 win64 免安装 zip（含最新 server.py，不含 config.json）
- 附 sha256sums.txt
```

Gitee：`git push gitee v0.1.1` 后，若有 Gitee token 用 API 建发行版并传附件；没有就在网页「发行版」里手动上传这两份文件。README 里已写 Gitee 镜像地址即可。

### A4. 改掉旧链接（别指向 v0.1）
- `README.md` 顶部两行：「仓库」「Windows 免安装包直达」→ 改为 v0.1.1 的两个附件链接（setup exe 放前面，标"推荐"）
- `docs/HANDOFF-windows.md` 的下载链接 → v0.1.1 新链接
- 全库搜 `releases/download/v0.1/`、`v0.1 ` 之类，统一替换（历史提交的说明可不动）

### A 的验收
- Release 页能看到 3 个附件且下载 200；`sha256sum -c sha256sums.txt` 通过
- 下载 zip 解压，`grep -c load_config server.py` ≥ 1；zip 内无 `config.json`
- Gitee 仓库有 `v0.1.1` tag；README 里链接点过去是新 tag

---

## 任务 B：首次设置对话框加「测试连接」按钮

### 交互
- 在「首次设置」对话框底部（「取消」「保存并启动」旁边）加一个 **「测试连接」** 按钮
- 点击后：**不关闭对话框**、**不写 `config.json`**，只拿当前输入框里的 `ip / 账号 / 密码` 做连通性探测
- 结果显示在对话框里（成功一行绿色 / 失败一行红色，说清哪一步、为什么）
- 探测在后台线程里跑，别卡住 Tk 主循环；测试中按钮变「测试中…」并禁用，结束再恢复

### 探测步骤（每步超时 ≤ 3 秒）
1. **端口**：TCP 连 `ip:554` 和 `ip:80`；哪个连不上就报哪个（"连不上 192.168.1.63:554 — 检查 IP / 同网段 / 防火墙"）
2. **HTTP 登录**：`POST http://ip/ {"method":"get","user_management":{"name":["get_encrypt_info"]}}` → RSA 加密 `tp_encode(密码)+":"+nonce` → `login` 拿 `stok`
   - 失败时从应答 `data` 里读 `time` / `max_time`：显示"登录失败（-40401）：设备密码不对，剩余 N 次"
   - **只试一次，不要自动重试**（摄像头约 10 次错误会临时锁定）
3. **RTSP**：`DESCRIBE rtsp://ip:554/stream2`（Digest，同一密码）→ 200 即通过

### 文案示例
- 成功：`连接成功：HTTP 登录 OK，RTSP stream2 200`
- 失败：`连不上 192.168.1.63:554 — …` / `登录失败（-40401）：设备密码不对（剩余 8 次）` / `RTSP 401 — 密码或 RTSP 权限异常`

### 实现建议
- `server.py` 加一个独立函数 `probe_camera(ip, user, password) -> (ok, message)`，复用 `_tp_encode` / `_rsa_pubkey_from_der` 的算法（不要动全局 `CFG`；也不要用 `CAM` 的 stok 缓存）
- Tk 回调里 `threading.Thread(target=..., daemon=True)`，用 `root.after(0, ...)` 回写结果 label
- 不要改坏现有行为：有密码时不弹窗；无 tkinter / 无桌面 → 控制台路径；`IPC48AW_NO_PROMPT=1` 仍直接退出

### B 的验收（真 Windows）
- 正确密码：点「测试连接」→ 成功提示 → 再点「保存并启动」正常直播
- 故意填错密码：显示 -40401 与剩余次数；不写 config.json；解锁前别连点
- 填一个不可达 IP：2–3 秒内报错，不卡界面
- 取消：不写 config.json；控制台回退路径（`python\python.exe server.py` 无 config 时）仍可用

---

## 任务 C：收尾
- `ROADMAP.md`：把本 TODO 两条勾上；`docs/windows.md` 加「测试连接」说明与本次真机验收一行
- commit 建议：`feat: 首次设置加「测试连接」按钮（TCP/HTTP 登录/RTSP DESCRIBE，不写配置）`、`release: v0.1.1（setup exe + 重建 win64 zip + sha256）`
- push 到 origin（GitHub）+ gitee，确认两端同一 commit、tag 一致

---

## 给 Windows TeleAgent 的开场白

> 仓库 `ipc48aw-live` 的 Linux 侧 review 写了一份 TODO：`docs/TODO-v0.1.1-windows.md`。先读它，再读 `README.md`、`ROADMAP.md`、`docs/windows.md`。
>
> 两件事：
> 1) 补 `v0.1.1` 的 tag 和 GitHub Release：附件包含重打的 `ipc48aw-live-win64.zip`（用最新 main 的 server.py，不含 config.json）、`ipc48aw-live-setup-win64.exe`（`scripts\build_windows_installer.ps1` 重出）、`sha256sums.txt`；同步 `v0.1.1` tag 到 Gitee；把 README/HANDOFF 里指向 v0.1 的下载链接改成 v0.1.1。
> 2) 「首次设置」对话框加「测试连接」按钮：TCP 554/80 → HTTP 登录（只试一次，别触发 10 次锁定）→ RTSP DESCRIBE stream2，结果显示在对话框里、不写 config.json、后台线程不卡 UI。
>
> 完成后按 TODO 的验收项在 Windows 上过一遍，更新 ROADMAP/docs/windows.md 并 commit（push GitHub + Gitee）。有疑问先问我。

> AI生成
