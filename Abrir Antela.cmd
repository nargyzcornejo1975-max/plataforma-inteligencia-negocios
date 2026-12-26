@echo off
title Antela
rem Enciende Antela si esta apagada y abre la pagina. Sin acentos: cmd los lee mal.
curl.exe -s -f -m 5 -o nul http://127.0.0.1:8100/health && curl.exe -s -f -m 5 -o nul http://127.0.0.1:3100/login && goto abrir
echo Encendiendo Antela. Puede tardar unos minutos; no cierre esta ventana.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\horizonte.ps1" iniciar
if errorlevel 1 goto error
:abrir
start "" http://localhost:3100
exit /b 0
:error
echo.
echo Antela no pudo encender. Copie el mensaje de arriba para revisarlo.
pause
exit /b 1
