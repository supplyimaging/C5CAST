@echo off
rem Puts a C5CAST shortcut, with its icon, on the desktop. Run it once, and again if you move this folder.
set "C5DIR=%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $d=$env:C5DIR; $s=(New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path ([Environment]::GetFolderPath('Desktop')) 'C5CAST.lnk')); $s.TargetPath=Join-Path $d 'Start C5CAST.bat'; $s.WorkingDirectory=$d; $i=Join-Path $d 'c5cast.ico'; if (-not (Test-Path $i)) {$i=Join-Path $d 'host\c5cast.ico'}; $s.IconLocation=$i+',0'; $s.Description='DATV transmitter control panel'; $s.Save()"
if errorlevel 1 (echo Could not make the shortcut.) else (echo The C5CAST icon is on your desktop.)
pause
