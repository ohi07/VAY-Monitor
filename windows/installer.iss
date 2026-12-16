[Setup]
AppId=VAYMonitor
AppName=VAY Monitor
AppVersion=0.3.0
AppPublisher=Abdur Rahman Ohi
AppPublisherURL=https://github.com/ohi07/VAY-Monitor
DefaultDirName={localappdata}\Programs\VAY Monitor
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
DisableProgramGroupPage=yes
UninstallDisplayIcon={app}\VAYMonitor.exe
OutputDir=..\dist
OutputBaseFilename=VAY-Monitor-0.3.0-Setup-x64
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
LicenseFile=..\LICENSE

[Files]
Source: "..\dist\VAYMonitor\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\LICENSE"; DestDir: "{app}"
Source: "..\README.md"; DestDir: "{app}"
Source: "..\node_modules\react\LICENSE"; DestDir: "{app}"; DestName: "LICENSE-react.txt"
Source: "..\node_modules\react-dom\LICENSE"; DestDir: "{app}"; DestName: "LICENSE-react-dom.txt"

[Icons]
Name: "{userprograms}\VAY Monitor"; Filename: "{app}\VAYMonitor.exe"; WorkingDir: "{app}"

[Run]
Filename: "{app}\VAYMonitor.exe"; Description: "Launch VAY Monitor"; Flags: nowait postinstall skipifsilent
