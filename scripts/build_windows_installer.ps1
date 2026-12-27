# 制作 Windows 一键安装包（Inno Setup）——在 Windows 上跑
# 前置：
#   - 一个已装好依赖的内嵌 Python 目录（默认 C:\ipc48aw-live\python，即 win64 zip 解压出来的 python\）
#   - 可选：一个带 tkinter 的完整 Python 3.12 安装目录（默认用当前 python 的 sys.base_prefix），
#     脚本会把 _tkinter.pyd / tcl / tk / tkinter 复制进内嵌 Python，供首次运行的密码对话框使用
#   - Inno Setup 6.5+（默认找 .temp\inno6\ISCC.exe 或 PATH 里的 ISCC.exe，也可用 -Iscc 指定）
# 用法：
#   powershell -ExecutionPolicy Bypass -File scripts\build_windows_installer.ps1
# 产出：
#   dist\ipc48aw-live-setup-win64.exe
param(
    [string]$PythonDir = 'C:\ipc48aw-live\python',
    [string]$TkSource = '',
    [string]$Iscc = ''
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$payload = Join-Path $root '.temp\installer\payload'

if (-not (Test-Path $PythonDir)) { throw "找不到内嵌 Python 目录: $PythonDir" }
if (-not $TkSource) {
    $TkSource = & python -c "import sys; print(sys.base_prefix)" 2>$null
    if (-not $TkSource) { $TkSource = Split-Path -Parent (Split-Path -Parent (Get-Command python).Source) }
}

if (Test-Path $payload) { Remove-Item $payload -Recurse -Force }
New-Item -ItemType Directory -Force $payload | Out-Null

# 1) 内嵌 Python（含 av / pillow / requests / cryptography）
$dstPy = Join-Path $payload 'python'
Copy-Item $PythonDir $dstPy -Recurse

# 2) 注入 tkinter（给首次运行的「设备密码」对话框用）
$tkDlls = @('_tkinter.pyd', 'tcl86t.dll', 'tk86t.dll')
foreach ($f in $tkDlls) {
    $src = Join-Path $TkSource "DLLs\$f"
    if (-not (Test-Path $src)) { throw "TkSource 里缺 $src" }
    Copy-Item $src $dstPy -Force
}
if (-not (Test-Path (Join-Path $dstPy 'Lib\site-packages\tkinter'))) {
    Copy-Item (Join-Path $TkSource 'Lib\tkinter') (Join-Path $dstPy 'Lib\site-packages\tkinter') -Recurse
}
New-Item -ItemType Directory -Force (Join-Path $dstPy 'tcl') | Out-Null
foreach ($d in 'tcl8.6', 'tk8.6') {
    Copy-Item (Join-Path $TkSource "tcl\$d") (Join-Path $dstPy "tcl\$d") -Recurse -Force
}

# 3) 本仓库代码与文档
foreach ($f in 'server.py', 'README.md', 'ROADMAP.md', 'LICENSE', 'config.example.json') {
    Copy-Item (Join-Path $root $f) $payload -Force
}
Copy-Item (Join-Path $root 'web') (Join-Path $payload 'web') -Recurse -Force
Copy-Item (Join-Path $root 'docs') (Join-Path $payload 'docs') -Recurse -Force
Copy-Item (Join-Path $root 'installer\start.bat') (Join-Path $payload 'start.bat') -Force

# 4) 冒烟：内嵌 Python 能导入全部依赖（含 tkinter）
& (Join-Path $dstPy 'python.exe') -c "import av, PIL, cryptography, requests, tkinter; print('payload deps ok', av.__version__)"
if ($LASTEXITCODE -ne 0) { throw 'payload 依赖导入失败' }

# 5) 编译安装包
if (-not $Iscc) {
    $cands = @(
        (Join-Path $root '.temp\inno6\ISCC.exe'),
        'C:\Program Files (x86)\Inno Setup 6\ISCC.exe',
        'C:\Program Files\Inno Setup 6\ISCC.exe'
    )
    $cmd = Get-Command ISCC.exe -ErrorAction SilentlyContinue
    if ($cmd) { $cands += $cmd.Source }
    $Iscc = $cands | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1
}
if (-not $Iscc) { throw '找不到 ISCC.exe：装 Inno Setup 6.5+ 或传 -Iscc' }
& $Iscc (Join-Path $root 'installer\ipc48aw-live.iss')
if ($LASTEXITCODE -ne 0) { throw "ISCC 编译失败: $LASTEXITCODE" }
Get-ChildItem (Join-Path $root 'dist\ipc48aw-live-setup-win64.exe') | Select-Object FullName, @{n = 'MB'; e = { [math]::Round($_.Length / 1MB, 1) } }