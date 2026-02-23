@echo off
echo Stock Miner Analyzer
echo ====================
echo.
echo 1. Check database statistics
python main.py --stats
echo.
pause
echo.
echo 2. Analyze last 7 and 30 days
python main.py --timeframe 7 30
echo.
pause