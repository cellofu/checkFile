# 資產驗證工具 (Asset Validator)

本工具用於檢查與整理專案資產，依據 `asset_config.json` 中的規則進行副檔名、尺寸、檔案大小、命名與語系檢查，並輸出報告。

---

## 📂 專案結構 (打包後)
dist/
└── restructure_and_validate/
├── restructure_and_validate.exe # 主程式
├── asset_config.json # 設定檔 (可編輯)
└── run_validator.bat # 啟動器 (建議用這個)


---

## 🚀 使用方式

### 1. 啟動工具
- **建議方式**：直接雙擊 `run_validator.bat`
- 系統會提示輸入「要檢查的資料夾路徑」

範例：D:\7_W005_大祕寶(ONE PIECE)\7_W005_大祕寶(ONE PIECE)_validation_report_20250925_103012.txt

### 2. 執行檢查
- 工具會在命令列顯示檢查進度
- 執行完畢後會在專案資料夾內輸出一份報告檔，例如：


---

## ⚙️ 設定檔 (asset_config.json)

- 設定檔位於 `dist\restructure_and_validate\asset_config.json`
- 非技術人員可以直接用記事本或 VS Code 編輯這份檔案
- 修改後再執行程式即可生效

---

## 📑 報告內容

報告檔會包含：
- 總檔案數、通過/失敗數量
- 缺少的必要資料夾
- 錯誤分類：副檔名錯誤、大小不符、尺寸不符、命名錯誤、缺失語系
- 每個檔案的檢查結果明細

---

## ❗ 注意事項
- 每次重新打包時，`dist\restructure_and_validate\` 會被清空再生成  
  → 記得把 `run_validator.bat` 與 `asset_config.json` 複製回去，或在打包腳本中自動處理  
- 如需測試不實際複製檔案，可在 `.bat` 檔最後加上 `--dry-run` 參數

---

## 👩‍💻 開發者備註
- 打包指令 (Windows, onedir)：
  ```powershell
  py -m PyInstaller --onedir --name restructure_and_validate asset_validator\restructure_and_validate.py --noconfirm
