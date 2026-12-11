@echo off
rem ================================================
rem  法答网答问原文 - 数据脱敏（双击运行）
rem ================================================
cd /d "%~dp0"
title 法答网答问原文 - 数据脱敏

set "PY="
python -c "import sys" >nul 2>nul && set "PY=python"
if not defined PY (
    py -3 -c "import sys" >nul 2>nul && set "PY=py -3"
)
if not defined PY (
    echo.
    echo  [错误] 未检测到 Python 环境。
    echo.
    echo  请先安装 Python 3.8 或更高版本：https://www.python.org/downloads/
    echo.
    pause
    exit /b 1
)

echo.
%PY% "原文脱敏.py" %*

echo.
pause
