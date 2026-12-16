$ErrorActionPreference = "Stop"
Set-Location "$PSScriptRoot\.."
$compiler = "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe"
if (!(Test-Path $compiler)) { $compiler = (Get-Command ISCC.exe).Source }
npm ci
if ($LASTEXITCODE) { throw "React install failed" }
python -m PyInstaller --noconfirm --clean --onedir --console --name VAYMonitor --noupx `
  --add-data "index.html;." --add-data "app.js;." --add-data "style.css;." `
  --add-data "node_modules/react/umd/react.production.min.js;node_modules/react/umd" `
  --add-data "node_modules/react-dom/umd/react-dom.production.min.js;node_modules/react-dom/umd" `
  --copy-metadata aiohttp --copy-metadata psutil --copy-metadata pywin32 monitor.py
if ($LASTEXITCODE) { throw "Executable build failed" }
Copy-Item "$(python -c 'import sys; print(sys.base_prefix)')\LICENSE.txt" dist\VAYMonitor\LICENSE-python.txt
& $compiler windows\installer.iss
if ($LASTEXITCODE) { throw "Installer build failed" }
$setup = Get-Item dist\VAY-Monitor-0.3.0-Setup-x64.exe
$hash = (Get-FileHash $setup.FullName -Algorithm SHA256).Hash
"$hash  $($setup.Name)" | Set-Content -Encoding ascii dist\SHA256SUMS.txt
Write-Host "Installer SHA256 $hash"
