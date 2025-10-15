@echo off
REM Step 1: 打包
py -m PyInstaller --onedir --name restructure_and_validate asset_validator\restructure_and_validate.py --noconfirm

REM Step 2: 複製外部檔案
copy run_validator.bat dist\restructure_and_validate\
copy asset_validator\asset_config.json dist\restructure_and_validate\
copy readme.txt dist\restructure_and_validate\

echo 打包完成！
pause
