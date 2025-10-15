@echo off
chcp 65001 >nul
setlocal EnableExtensions
pushd "%~dp0"

echo ==============================
echo   廣宣檔案驗證整理工具
echo   1. 請先確認資料夾名稱跟檔案名稱一致，目前是以資料夾名稱當標準去檢查 範例: D:\資料統整異動備份\7_W005_大祕寶(ONE PIECE)
echo   2. 貼上要檢查的資料夾完整路徑
echo ==============================
set "ROOT="
set /p "ROOT=請輸入要檢查的資料夾路徑： "

if not defined ROOT (
    echo [錯誤] 你沒有輸入路徑
    goto :PAUSE
)

if not exist "restructure_and_validate.exe" (
    echo [錯誤] 找不到執行檔：%cd%\restructure_and_validate.exe
    goto :PAUSE
)

echo [INFO] 開始檢查："%ROOT%"
echo ------------------------------------

rem 使用 PowerShell 獲取當前的日期時間，確保沒有亂碼
for /f "delims=" %%i in ('powershell -Command "(Get-Date).ToString('yyyy/MM/dd HH:mm:ss')"') do set datetime=%%i
echo [START] %datetime%

rem 執行檢查
restructure_and_validate.exe --root "%ROOT%"
set "CODE=%ERRORLEVEL%"

rem 使用 PowerShell 獲取結束時間，並顯示
for /f "delims=" %%i in ('powershell -Command "(Get-Date).ToString('yyyy/MM/dd HH:mm:ss')"') do set datetime=%%i
echo [END] exit code=%CODE%  %datetime%

echo ------------------------------------
echo.
echo [INFO] 程式結束，代碼=%CODE%（0=成功，非0=失敗）

:PAUSE
pause
endlocal
