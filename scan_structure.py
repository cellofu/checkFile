# scan_structure.py
# 掃描指定根目錄下的子資料夾結構，輸出成 JSON 清單（相對於根目錄的路徑）
# 用法：
# python scan_structure.py --root "D:\root_path" --out "D:\scanned_structure.json" --max-depth 4
# py .\scan_structure.py `--root "D:\資料統整異動備份\7_W005_大祕寶(ONE PIECE)" `--out "D:\Code程式碼工具\pythonCheckFile\scanned_structure.json" `--max-depth 4


import argparse
import json
from pathlib import Path

def scan_tree(root: Path, max_depth: int = 4) -> list[str]:
    root = root.resolve()
    subdirs: list[str] = []

    def walk(d: Path, depth: int):
        if depth > max_depth:
            return
        try:
            for p in d.iterdir():
                if p.is_dir():
                    rel = p.relative_to(root).as_posix()  # 轉成相對路徑（用 / 作分隔）
                    subdirs.append(rel)
                    walk(p, depth + 1)
        except PermissionError as e:
            print(f"[WARN] 權限不足：{d} - {e}")
        except OSError as e:
            print(f"[WARN] 讀取錯誤：{d} - {e}")

    walk(root, 1)
    return sorted(subdirs)

def main():
    ap = argparse.ArgumentParser(description="掃描資料夾結構並輸出 JSON 清單")
    ap.add_argument("--root", required=True, help="要掃描的根目錄")
    ap.add_argument("--out", default="scanned_structure.json", help="輸出 JSON 檔案（可填完整路徑）")
    ap.add_argument("--max-depth", type=int, default=4, help="最深掃描層數（預設 4）")
    args = ap.parse_args()

    root = Path(args.root)
    if not root.exists():
        raise SystemExit(f"根目錄不存在：{root}")

    items = scan_tree(root, max_depth=args.max_depth)

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=2)

    print(f"[OK] 已輸出 {len(items)} 個子資料夾至 {out_path}")

if __name__ == "__main__":
    main()
