# 部署记录：Ubuntu 24.04 小主机（Intel N100，192.168.1.173）

2026-12-27 实测部署，常驻服务 + 开始菜单入口。

## 这台机器

| 项 | 值 |
|---|---|
| 主机 / 地址 | `n100` · **192.168.1.173**（登录用户 `test`） |
| 系统 | Ubuntu 24.04.5 LTS，GNOME 桌面（X11） |
| CPU / 内存 | Intel N100 / 32 GB |
| Python | 3.12.3（系统自带） |
| 与摄像头 | 同网段，`192.168.1.63` 的 554（RTSP）/ 80（HTTP API）可直连 |

访问地址：本机 `http://127.0.0.1:8765/`，局域网 `http://192.168.1.173:8765/`。

## 部署结构

```
/opt/ipc48aw-live/              # git clone 的仓库（main）
├─ server.py web/ docs/ ...     # 同仓库
├─ config.json                  # 手拷：ip/user/password/host=0.0.0.0/port=8765/init_position（chmod 600）
├─ presets.json                 # 运行后生成（预置点名字）
└─ .temp/pylibs/                # pip --target 装的依赖（server.py 会自动把 .temp/pylibs 加进 sys.path）
/etc/systemd/system/ipc48aw-live.service     # systemd 常驻（User=test, Restart=always, enabled）
/usr/share/applications/ipc48aw-live.desktop # 开始菜单入口：TL-IPC48AW 直播台
/usr/share/icons/hicolor/scalable/apps/ipc48aw-live.svg
```

`deploy/linux/` 里有对应的三份文件（unit、desktop、svg）可直接复用。

## 从零复现

```bash
# 1) 目录 + 代码
sudo mkdir -p /opt/ipc48aw-live && sudo chown $USER:$USER /opt/ipc48aw-live
cd /opt/ipc48aw-live && git clone https://github.com/purplepalmdash/ipc48aw-live.git .
cp /path/to/config.json . && chmod 600 config.json     # 填好自己的摄像头 IP/账号/密码

# 2) 依赖（Ubuntu 24.04 是 externally-managed，用 --target 不进系统）
pip3 install --target .temp/pylibs av pillow requests cryptography

# 3) 先手工验证
python3 server.py            # 浏览器 http://127.0.0.1:8765/

# 4) systemd 常驻（开机自启 + 崩溃 3 s 重启）
sudo cp deploy/linux/ipc48aw-live.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now ipc48aw-live.service
systemctl status ipc48aw-live --no-pager

# 5) 开始菜单入口（+ 图标）
sudo install -m 644 deploy/linux/ipc48aw-live.desktop /usr/share/applications/ipc48aw-live.desktop
sudo install -m 644 deploy/linux/ipc48aw-live.svg /usr/share/icons/hicolor/scalable/apps/ipc48aw-live.svg
sudo gtk-update-icon-cache -f /usr/share/icons/hicolor
# 可选：钉到 GNOME 左侧 Dock（收藏夹）
gsettings set org.gnome.shell favorite-apps "$(gsettings get org.gnome.shell favorite-apps | sed "s/\]$/, 'ipc48aw-live.desktop']/")"
```

> 菜单项 `Exec=xdg-open http://127.0.0.1:8765/`：点了就用默认浏览器打开直播台（服务是常驻的，打开即可用）。

## 日常运维

```bash
systemctl status ipc48aw-live --no-pager        # 状态
journalctl -u ipc48aw-live -f                   # 日志
sudo systemctl restart ipc48aw-live             # 改完 config.json 重启
cd /opt/ipc48aw-live && git pull && sudo systemctl restart ipc48aw-live   # 更新代码
```

## 实测（2026-12-27 部署后）

| 项 | 结果 |
|---|---|
| `systemctl is-active` / `is-enabled` | active / enabled（`multi-user.target.wants` 软链） |
| 空闲 CPU（没人看画面） | **0.0%**（按需待机生效）；RSS 约 52 MB |
| 从局域网访问 `http://192.168.1.173:8765/` | 200，页面/状态/云台正常（`ptz 171.0° / -0.1°`，init 170.956 / -0.063） |
| 杀进程后自愈 | kill 后 systemd 拉起新 PID，约 3 s 后页面 200 |
| 开始菜单 | 应用列表 & GNOME Dock 收藏出现「TL-IPC48AW 直播台」（图标 ipc48aw-live） |

## 备注 / 坑

- Ubuntu 24.04 `pip` 外部管理环境：`pip3 install --target .temp/pylibs ...` 可绕开，不用 venv、不动系统包。
- 若用 systemd 系统级服务：`User=test` + `WorkingDirectory=/opt/ipc48aw-live`；用 `systemctl enable` 会在 `multi-user.target.wants/` 建软链。
- 机子 32 GB 内存、N100 4 核：空闲 0% 占用，主要开销只在有人看 MJPEG 时（子码流 15fps 约 8% 单核；主码流 1600 预览较重，按需手动切）。

> AI生成
