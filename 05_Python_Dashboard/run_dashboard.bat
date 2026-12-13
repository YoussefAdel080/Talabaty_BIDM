@echo off
cd /d "%~dp0"
python -m streamlit run app.py --theme.base light --theme.primaryColor "#FF6900" --theme.backgroundColor "#FFF6EE" --theme.secondaryBackgroundColor "#FFE3CF" --theme.textColor "#2D2D2D"
pause
