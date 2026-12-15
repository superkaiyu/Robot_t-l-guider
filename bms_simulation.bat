@echo off
rem Double-clic : simule la carte BMS v3 (300 s) puis verifie le schema LTspice (voir bms\README.md)
chcp 65001 >nul
cd /d "%~dp0bms\verification"
where py >nul 2>nul
if %errorlevel%==0 (set PY=py -3) else (set PY=python)
%PY% -m pip install --quiet numpy
%PY% run_v3.py
%PY% tests_v3.py
%PY% gen_asc_v3.py
%PY% verifier_asc.py
pause
