@echo off
set "PYTHONPATH=%~dp0..\core"
py -X utf8 -m omnia.service
pause
