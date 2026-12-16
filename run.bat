@echo off
REM One-command start for Windows: double-click run.bat
cd /d "%~dp0"

if not exist .venv (
  echo Creating virtual environment...
  python -m venv .venv
)
call .venv\Scripts\activate.bat
pip install -q -r requirements.txt

if not exist models\waste_classifier.joblib (
  echo First run: generating demo dataset and training the model, about 30 seconds...
  python -m smartwaste.generate_dataset --per-class 300
  python -m smartwaste.train
)

start "Smart Waste Dashboard" cmd /k python -m smartwaste.app
timeout /t 4 >nul
echo.
echo Dashboard running at  http://127.0.0.1:5050
echo Sensor simulator is sending bin readings. Close this window to stop it.
echo.
python -m smartwaste.sensor_simulator --interval 3 --start-random
