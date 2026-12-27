; TL-IPC48AW 直播台 · Windows 一键安装包（Inno Setup 6.5+）
; 编译前先跑 scripts\build_windows_installer.ps1 准备 .temp\installer\payload
; 或直接: ISCC.exe installer\ipc48aw-live.iss
#define AppName "TL-IPC48AW 直播台"
#define AppVersion "0.1.1"
#define AppPublisher "ipc48aw-live"
#define Payload "..\.temp\installer\payload"

[Setup]
AppId={{B7F1B0F2-6E36-4C1E-9C4A-5E0C9C3D48A1}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher={#AppPublisher}
VersionInfoVersion={#AppVersion}.0
DefaultDirName={localappdata}\Programs\ipc48aw-live
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=ipc48aw-live-setup-win64
UninstallDisplayName={#AppName}
UninstallDisplayIcon={app}\python\python.exe
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes

[Languages]
Name: "chs"; MessagesFile: "ChineseSimplified.isl"

[Tasks]
Name: "startmenuicon"; Description: "创建开始菜单条目"; GroupDescription: "附加快捷方式："
Name: "desktopicon"; Description: "创建桌面快捷方式"; GroupDescription: "附加快捷方式："

[Files]
Source: "{#Payload}\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\start.bat"; WorkingDir: "{app}"; IconFilename: "{app}\python\python.exe"; Tasks: startmenuicon; Comment: "启动直播台；关闭控制台窗口即停止服务"
Name: "{group}\卸载 {#AppName}"; Filename: "{uninstallexe}"; Tasks: startmenuicon
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\start.bat"; WorkingDir: "{app}"; IconFilename: "{app}\python\python.exe"; Tasks: desktopicon; Comment: "启动直播台；关闭控制台窗口即停止服务"

[Run]
Filename: "{app}\start.bat"; Description: "立即运行 {#AppName}"; Flags: shellexec postinstall nowait skipifsilent

[UninstallDelete]
Type: files; Name: "{app}\config.json"
Type: files; Name: "{app}\presets.json"
Type: filesandordirs; Name: "{app}\__pycache__"