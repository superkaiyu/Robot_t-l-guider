@echo off
rem Double-clic : simule la carte BMS simple (v4) puis la v3, verifie les schemas LTspice et le plan de soudure (voir bms\README.md)
chcp 65001 >nul
cd /d "%~dp0bms\verification"
where py >nul 2>nul
if %errorlevel%==0 (set PY=py -3) else (set PY=python)
%PY% -m pip install --quiet numpy
echo === Carte simple (v4) ===
%PY% run_v4.py
%PY% tests_v4.py
%PY% longue_duree.py
%PY% gen_asc_v4.py
%PY% plaque_v4.py
%PY% carte_verte.py
echo === Version avancee (v3) ===
%PY% run_v3.py
%PY% tests_v3.py
%PY% gen_asc_v3_cable.py
pause
