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

# Upgrade the published beta.6 the way the in-app updater does, keeping saved preferences.
$previous = Join-Path $env:TEMP 'MousePro_Setup_beta6.exe'
Invoke-WebRequest 'https://github.com/Mayura211/mousepro/releases/download/v2.0.0-beta.6/MousePro_Setup.exe' -OutFile $previous
Invoke-Checked $previous $flags
$oldHash = (Get-FileHash $exe).Hash
$preferences = Join-Path $env:LOCALAPPDATA 'MousePro2\preferences.json'
New-Item -ItemType Directory -Force (Split-Path $preferences) | Out-Null
'{"audio":"head","screen":"lap","enabled":true,"bindings":["F5","F11"],"modes":{"lap":"TV"},"hold":true,"speed":7}' | Set-Content $preferences
$saved = (Get-FileHash $preferences).Hash
Invoke-Checked 'dist\MousePro_Setup.exe' "$flags /MOUSEPROUPDATE=1 /TESTUPDATE=1"
$newHash = (Get-FileHash $exe).Hash
if ($newHash -eq $oldHash -or $newHash -ne (Get-FileHash 'dist\MousePro.exe').Hash) { throw 'Upgrade did not install the new build' }
if ((Get-FileHash $preferences).Hash -ne $saved) { throw 'Upgrade changed saved preferences' }
$entry = Get-ItemProperty 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\Mayura211.MousePro2_is1'
if ($entry.DisplayVersion -ne $version) { throw "Installed version is $($entry.DisplayVersion)" }
Write-Host "Verified upgrade from beta.6 to $version with preferences unchanged"
Invoke-Checked (Join-Path $folder 'unins000.exe') $flags
Start-Sleep 3
if (Test-Path $exe) { throw 'Uninstall cleanup failed' }
Remove-Item $preferences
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
