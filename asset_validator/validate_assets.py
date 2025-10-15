
# validate_assets.py
# 檢查資產是否符合規範：
# 1) 副檔名 & 檔案大小
# 2) 圖片尺寸 (Pillow)
# 3) 檔名是否完全符合 expected_stem（副檔名可不同）
# 4) 支援例外清單

import argparse
import csv
import json
import fnmatch
from pathlib import Path

try:
    from PIL import Image
    PIL_OK = True
except ImportError:
    PIL_OK = False


def load_config(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def parse_expected(expected: str) -> dict:
    parts = expected.split("_", 3)
    if len(parts) != 4:
        raise ValueError("expected_stem 應為：序號_類型_內部編號_名稱(英文)")
    seq, type_, code, name = parts
    return {"seq": seq, "type": type_, "code": code, "name": name}


def guess_dims_from_subtree(rel_path: str):
    last = rel_path.strip("/").split("/")[-1]
    if "x" in last:
        a, b = last.split("x", 1)
        if a.isdigit() and b.isdigit():
            return int(a), int(b)
    return None


def should_ignore(file_name: str, ignore_globs: list[str]) -> bool:
    for pat in ignore_globs or []:
        if fnmatch.fnmatch(file_name, pat):
            return True
    return False


def validate(root: Path, cfg: dict):
    expected_stem = cfg["expected_stem"]
    parse_expected(expected_stem)  # 僅確認格式正確

    req_subtrees = cfg.get("required_subtrees", [])
    ext_rules = cfg.get("extension_rules", {})
    default_exts = [e.lower() for e in ext_rules.get("default", [])]
    exts_by_tree = {k: [e.lower() for e in v] for k, v in ext_rules.get("by_subtree", {}).items()}

    size_rules = cfg.get("size_rules", {})
    size_default = size_rules.get("default", {"min_kb": 1, "max_kb": None})
    size_by_tree = size_rules.get("by_subtree", {})

    dim_rules = cfg.get("dimension_rules", {"mode": "auto_from_folder", "by_subtree": {}})
    dim_mode = dim_rules.get("mode", "auto_from_folder")
    dim_by_tree = dim_rules.get("by_subtree", {})

    exceptions = cfg.get("exceptions", {})
    skip_name = set(exceptions.get("skip_name_check_stems", []))
    skip_all = set(exceptions.get("skip_all_checks_stems", []))
    ignore_globs = exceptions.get("ignore_files_glob", [])

    rows = []
    missing_subtrees = []
    total = passed = failed = 0

    for rel in req_subtrees:
        dir_path = root / Path(rel)
        if not dir_path.exists():
            missing_subtrees.append(rel)
            continue

        allowed_exts = exts_by_tree.get(rel, default_exts)
        size_rule = size_by_tree.get(rel, size_default)

        expected_dims = None
        if dim_mode == "explicit":
            rule = dim_by_tree.get(rel)
            if rule:
                expected_dims = (int(rule["width"]), int(rule["height"]))
        else:
            g = guess_dims_from_subtree(rel)
            if g:
                expected_dims = g

        for p in dir_path.iterdir():
            if not p.is_file():
                continue
            if should_ignore(p.name, ignore_globs):
                continue

            total += 1
            stem = p.stem
            ext = p.suffix[1:].lower()
            size_kb = round(p.stat().st_size / 1024, 2)

            name_ok = (stem == expected_stem) or (stem in skip_name)
            ext_ok = (not allowed_exts) or (ext in allowed_exts)
            size_ok = True
            dims_ok = True
            width = height = None
            notes = []

            min_kb = size_rule.get("min_kb")
            max_kb = size_rule.get("max_kb")
            if min_kb is not None and size_kb < float(min_kb):
                size_ok = False
                notes.append(f"size<{min_kb}KB")
            if max_kb is not None and size_kb > float(max_kb):
                size_ok = False
                notes.append(f"size>{max_kb}KB")

            if expected_dims and PIL_OK and ext in {"png","jpg","jpeg"}:
                try:
                    with Image.open(p) as im:
                        width, height = im.size
                    if (width, height) != expected_dims:
                        dims_ok = False
                        notes.append(f"dims {width}x{height} != {expected_dims[0]}x{expected_dims[1]}")
                except Exception as e:
                    dims_ok = False
                    notes.append(f"open_image_failed:{e}")
            elif expected_dims and not PIL_OK:
                dims_ok = False
                notes.append("Pillow_not_installed")

            if stem in skip_all:
                name_ok = ext_ok = size_ok = dims_ok = True
                notes.append("skip_all_checks")

            overall = name_ok and ext_ok and size_ok and dims_ok
            if overall:
                passed += 1
            else:
                failed += 1

            rows.append({
                "subtree": rel,
                "filename": p.name,
                "stem": stem,
                "ext": ext,
                "size_kb": size_kb,
                "width": width,
                "height": height,
                "name_ok": name_ok,
                "ext_ok": ext_ok,
                "size_ok": size_ok,
                "dims_ok": dims_ok,
                "overall_ok": overall,
                "notes": ";".join(notes)
            })

    return {
        "summary": {
            "total_files_checked": total,
            "passed": passed,
            "failed": failed,
            "missing_subtrees": missing_subtrees,
            "pillow_available": PIL_OK
        },
        "rows": rows
    }


def write_reports(result: dict, out_csv: Path, out_json: Path):
    out_json.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    fieldnames = ["subtree","filename","stem","ext","size_kb","width","height",
                  "name_ok","ext_ok","size_ok","dims_ok","overall_ok","notes"]
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for r in result["rows"]:
            w.writerow(r)


def main():
    ap = argparse.ArgumentParser(description="驗證資產規範")
    ap.add_argument("--root", required=True, help="專案根目錄")
    ap.add_argument("--config", required=True, help="設定檔 JSON")
    args = ap.parse_args()

    root = Path(args.root)
    if not root.exists():
        raise SystemExit(f"根目錄不存在：{root}")

    cfg = load_config(Path(args.config))
    result = validate(root, cfg)

    out_csv = Path(cfg.get("output", {}).get("csv_report", "validation_report.csv"))
    out_json = Path(cfg.get("output", {}).get("json_report", "validation_report.json"))
    write_reports(result, out_csv, out_json)

    s = result["summary"]
    print(f"[SUMMARY] total={s['total_files_checked']} passed={s['passed']} failed={s['failed']}")
    if s["missing_subtrees"]:
        print("[MISSING] 以下必要資料夾不存在：")
        for m in s["missing_subtrees"]:
            print(" -", m)
    if not s["pillow_available"]:
        print("[WARN] Pillow 未安裝，無法檢查圖片尺寸。請執行：python -m pip install pillow")


if __name__ == "__main__":
    main()
