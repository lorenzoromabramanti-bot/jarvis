@echo off
rem Ouvre l'interface cartes a ton telephone, par Tailscale seulement (tes appareils, jamais tout Internet).
rem Port 5443 : Tailscale Funnel, qui publie sur Internet, ne peut pas l'utiliser.
chcp 65001 >nul
set "TS=%ProgramFiles%\Tailscale\tailscale.exe"
if not exist "%TS%" (
  echo Tailscale n'est pas installe sur ce PC : https://tailscale.com/download
  pause
  exit /b 1
)
if not defined JARVIS_INTERFACE_PORT set "JARVIS_INTERFACE_PORT=5173"
"%TS%" serve --bg --https=5443 http://127.0.0.1:%JARVIS_INTERFACE_PORT%
if errorlevel 1 (
  echo.
  echo Tailscale a refuse. S'il donne un lien juste au-dessus, ouvre-le pour activer HTTPS, puis relance ce fichier.
  pause
  exit /b 1
)
echo.
echo Adresse a ouvrir sur ton telephone (deja copiee) :
powershell -NoProfile -Command "$n = (& $env:TS status --json | Out-String | ConvertFrom-Json).Self.DNSName.TrimEnd('.'); $a = 'https://' + $n + ':5443/cartes.html'; Set-Clipboard $a; Write-Host $a -ForegroundColor Cyan"
echo.
echo Pour tout fermer : tailscale serve --https=5443 off
pause
