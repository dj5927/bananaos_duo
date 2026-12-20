@echo off
powershell.exe -NoProfile -File "%~dp0Check-DuoLite-SD.ps1" %*
if errorlevel 1 echo Verification failed. Do not write the image.
pause
