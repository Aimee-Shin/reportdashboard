@echo off
chcp 65001 >nul
title 신고현황 대시보드 서버
echo 대시보드 서버가 켜져 있습니다. 이 창을 닫으면 서버가 꺼집니다.
python -X utf8 "%~dp0src\serve.py" "%~dp0activity.duckdb" "%~dp0신고현황-대시보드.html" %*
pause
