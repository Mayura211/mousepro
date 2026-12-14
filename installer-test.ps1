$ErrorActionPreference = 'Stop'
$compiler = Join-Path ([Environment]::GetFolderPath("ProgramFilesX86")) 'Inno Setup 6\ISCC.exe'
if (!(Test-Path $compiler)) {
  choco install innosetup -y --no-progress
  if ($LASTEXITCODE) { throw 'Inno Setup installation failed' }
}
$version = (Get-Content VERSION -Raw).Trim().TrimStart('v')
& $compiler "/DVersion=$version" MousePro.iss
if ($LASTEXITCODE) { throw 'Installer compilation failed' }
function Invoke-Checked($file, $options) {
  $process = Start-Process -FilePath $file -ArgumentList $options -Wait -PassThru
  if ($process.ExitCode -ne 0) { throw "$file failed with exit code $($process.ExitCode)" }
}
$folder = Join-Path $env:LOCALAPPDATA 'Programs\MousePro'
$startup = Join-Path ([Environment]::GetFolderPath('Startup')) 'MousePro.lnk'
$exe = Join-Path $folder 'MousePro.exe'
$flags = '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART'
Invoke-Checked 'dist\MousePro_Setup.exe' $flags
if (!(Test-Path $exe) -or !(Test-Path $startup)) { throw 'Missing installed files' }
$link = (New-Object -ComObject WScript.Shell).CreateShortcut($startup)
if ($link.Arguments -ne '--tray' -or $link.TargetPath -ne $exe) { throw 'Invalid startup shortcut' }
Invoke-Checked $exe '--tray --smoke'
Invoke-Checked 'dist\MousePro_Setup.exe' "$flags /MOUSEPROUPDATE=1 /TESTUPDATE=1"
if (!(Test-Path $startup)) { throw 'Upgrade lost startup shortcut' }
Invoke-Checked $exe '--smoke'
Invoke-Checked (Join-Path $folder 'unins000.exe') $flags
if ((Test-Path $exe) -or (Test-Path $startup)) { throw 'Uninstall cleanup failed' }
Get-FileHash dist\MousePro*.exe | ForEach-Object { "$($_.Hash)  $(Split-Path $_.Path -Leaf)" } | Set-Content dist\SHA256.txt
