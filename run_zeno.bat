@echo off
:: This ensures the script runs from the current folder, wherever you put it
cd /d "D:\AI Projects\Zeno AI"

:: Launch Zeno silently (no black terminal window)
start pythonw zeno.py

exit