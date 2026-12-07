@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ============================================
echo  MochiTree local server
echo  http://127.0.0.1:8080/index.html
echo  Close this window to stop the server.
echo ============================================
start "mochi-tree-server" /min cmd /c "python -m http.server 8080"
timeout /t 2 /nobreak >nul
start "" "http://127.0.0.1:8080/index.html"
