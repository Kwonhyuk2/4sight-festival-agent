@echo off
setlocal
py -m pip install .
if errorlevel 1 exit /b 1
py -m foursight --open --seed --schedule
