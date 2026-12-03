@echo off
REM Startet den PV-Simulator unter Windows (Doppelklick).
REM Beim ersten Start werden die benoetigten Pakete installiert.
cd /d "%~dp0"
python -m pip install -q -r requirements.txt
python -m streamlit run app.py
pause
