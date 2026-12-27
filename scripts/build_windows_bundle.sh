#!/usr/bin/env bash
# 重新打 Windows 免安装包（在 Linux / macOS 上跑；Windows 上用 Git Bash 也行）
# 产出: dist/ipc48aw-live-win64.zip  （内置 Python 3.12 embeddable + 依赖 + 本项目）
# 用法: bash scripts/build_windows_bundle.sh
set -euo pipefail
cd "$(dirname "$0")/.."

PY_VER="3.12.10"
WORK=".temp/winbuild"
NAME="ipc48aw-live-win64"

mkdir -p "$WORK" dist
[ -f "$WORK/py.zip" ] || curl -L -o "$WORK/py.zip" \
  "https://www.python.org/ftp/python/${PY_VER}/python-${PY_VER}-embed-amd64.zip"

rm -rf "$WORK/app"
mkdir -p "$WORK/app/python"
unzip -q -o "$WORK/py.zip" -d "$WORK/app/python"

# 让内嵌 Python 能找到 site-packages（embeddable 版默认不带）
printf 'python312.zip\n.\nLib\\site-packages\nimport site\n' > "$WORK/app/python/python312._pth"

pip3 install --quiet --target "$WORK/app/python/Lib/site-packages" \
  --platform win_amd64 --python-version 3.12 --implementation cp --abi cp312 \
  --only-binary=:all: av pillow requests cryptography

cp server.py config.example.json ROADMAP.md README.md LICENSE "$WORK/app/"
cp -r web docs "$WORK/app/"

# 想带上自己的摄像头配置（含密码）：取消下一行注释
# cp config.json "$WORK/app/"

cat > "$WORK/app/start.bat" <<'BAT'
@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo.
echo   正在启动 TL-IPC48AW 直播台 ...
echo   本机看: http://127.0.0.1:8765/   (会自动打开浏览器)
echo   关闭本窗口或按 Ctrl+C 即停止服务。
echo.
python\python.exe server.py --open
echo.
echo 服务已停止，按任意键关闭窗口。
pause >nul
BAT

# Windows bat 要 CRLF
python3 - <<'PY'
p = ".temp/winbuild/app/start.bat"
d = open(p, "rb").read().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
open(p, "wb").write(d)
PY

python3 - <<PY
import os, zipfile
root, out = "$WORK/app", "dist/$NAME.zip"
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for dp, _, fs in os.walk(root):
        for f in fs:
            p = os.path.join(dp, f)
            z.write(p, os.path.join("$NAME", os.path.relpath(p, root)))
print("built", out, round(os.path.getsize(out) / 1e6, 1), "MB")
PY