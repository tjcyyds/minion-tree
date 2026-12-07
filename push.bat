@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ========================================
echo  推送到 https://github.com/tjcyyds/minion-tree
echo ========================================
git remote set-url origin https://github.com/tjcyyds/minion-tree.git
git push -u origin main
echo.
echo ----------------------------------------
echo 如果上面出现 Repository not found：
echo   说明仓库还没建，先去 https://github.com/new 建一个空的 minion-tree
echo 如果弹出 GitHub 登录窗口：
echo   正常登录授权一次即可，之后不会再问
echo ----------------------------------------
pause
