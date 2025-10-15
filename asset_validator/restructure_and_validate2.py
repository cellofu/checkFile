# 重整與驗證資產
# - 副檔名 / 檔案大小（KB）
# - 尺寸（可自資料夾、設定、或檔名後綴）
# - 命名規則（base_only / base_plus_lang / base_plus_size / any）
# - 語系分流（lang_group）
# - 複製到新結構（可選擇是否覆蓋）
# - 分類報告：ext / size / dims / name / missing_lang
#
# 需要 Pillow：python -m pip install pillow
# 指令: py .\asset_validator\restructure_and_validate.py `--root "D:\資料統整異動備份\7_W005_大祕寶(ONE PIECE)" `--config "D:\Code程式碼工具\pythonCheckFile\asset_validator\asset_config.json" `--dry-run
# 20250924 test 直接在asset_validator>下 py restructure_and_validate.py --root "D:\資料統整異動備份\7_W005_大祕寶(ONE PIECE)"

import argparse
import json
import fnmatch
import re
import shutil
from pathlib import Path
from collections import defaultdict
from datetime import datetime

try:
    from PIL import Image
    PIL_OK = True
except Exception:
    PIL_OK = False

LANG_IMG_EXTS = {"png", "jpg", "jpeg", "webp", "bmp", "gif", "tif", "tiff"}

# ---------- 工具函式 ----------

def load_config(cfg_path: Path) -> dict:
    return json.loads(cfg_path.read_text(encoding="utf-8"))

def is_wxh(name: str):
    m = re.fullmatch(r"(\d+)x(\d+)", name)
    if m:
        return int(m.group(1)), int(m.group(2))
    return None

def should_ignore(file_name: str, ignore_globs: list[str]) -> bool:
    for pat in ignore_globs or []:
        if fnmatch.fnmatch(file_name, pat):
            return True
    return False

def ensure_dir(p: Path):
    p.mkdir(parents=True, exist_ok=True)

def do_copy(src: Path, dst: Path, dry_run: bool, overwrite: bool, validate_only: bool=False):
    if validate_only:
        # 只驗證：不做也不印 DRY-RUN copy 訊息
        return
    ensure_dir(dst.parent)
    if dst.exists() and not overwrite:
        print(f"[SKIP] 已存在，跳過複製：{dst}")
        return
    if dry_run:
        print(f"[DRY-RUN] COPY: {src} -> {dst}")
    else:
        shutil.copy2(src, dst)

def check_size(size_kb: float, rule: dict|None) -> bool:
    if not rule:
        return True
    ok = True
    min_kb = rule.get("min_kb")
    max_kb = rule.get("max_kb")
    if min_kb is not None and size_kb < float(min_kb):
        ok = False
    if max_kb is not None and size_kb > float(max_kb):
        ok = False
    return ok

def check_dims_with_pillow(f: Path, expected_dims: tuple[int,int]) -> tuple[bool,int|None,int|None,str|None]:
    if not PIL_OK:
        return False, None, None, "Pillow_not_installed"
    try:
        with Image.open(f) as im:
            w, h = im.size
        return (w, h) == expected_dims, w, h, None
    except Exception as e:
        return False, None, None, f"open_image_failed:{e}"

def flatten_lang_codes(lang_groups: dict[str, list[str]]) -> list[str]:
    # 收集所有語系碼（唯一、長度由長到短，確保 zh_tw 優先於 zh）
    seen = set()
    all_codes = []
    for codes in lang_groups.values():
        for c in codes:
            lc = c.lower()
            if lc not in seen:
                seen.add(lc)
                all_codes.append(lc)
    all_codes.sort(key=len, reverse=True)
    return all_codes

def parse_lang_with_codes(stem: str, codes: list[str]) -> tuple[str, str|None]:
    # 依語系列表檢查字尾是否為 _<code>（優先較長的）
    s_lower = stem.lower()
    for code in codes:
        suf = "_" + code.lower()
        if s_lower.endswith(suf):
            base = stem[: -len(suf)]
            return base, code
    return stem, None

def exe_dir() -> Path:
    import sys
    from pathlib import Path
    if getattr(sys, "_MEIPASS", None):  # PyInstaller onefile 臨時目錄
        return Path(sys._MEIPASS)
    # 一般/onedir
    return Path(sys.argv[0]).resolve().parent

def find_config_path(cli_value: str | None) -> Path:
    # 1) CLI 指定
    if cli_value:
        p = Path(cli_value)
        if p.exists():
            return p
        raise SystemExit(f"設定檔不存在：{p}")
    # 2) 與執行檔同層（讓使用者可直接改這份）
    p2 = exe_dir() / "asset_config.json"
    if p2.exists():
        return p2
    # 3) 專案工作目錄（相容開發時）
    p3 = Path("asset_config.json")
    if p3.exists():
        return p3
    # 4) 內建預設（若你有打包 default 版本）
    p4 = exe_dir() / "asset_config.default.json"
    if p4.exists():
        return p4
    raise SystemExit("找不到設定檔（請提供 --config 或放 asset_config.json 與程式同層）")

def get_existing_lang_group_dirs(root: Path, node: dict) -> list[Path]:
    """
    對於 lang_group 節點，如果原始 node['path'] 不存在，
    就回傳 language_groups 的實際存在資料夾清單（依 config 的 key）。
    """
    dirs = []
    lg = node.get("language_groups", {})
    for g_folder in lg.keys():
        p = root / Path(g_folder)
        if p.exists():
            dirs.append(p)
    return dirs

def find_existing_ancestor(root: Path, rel_path: str) -> Path | None:
    """
    給定 root 與相對路徑 rel_path（如 '出圖/01_遊戲入口圖'），
    回傳最接近目標的「已存在」上層目錄（含目標本身）。若都不存在則回傳 None。
    """
    target = root / rel_path
    if target.exists():
        return target

    rel = Path(rel_path)
    # rel.parents 依序為: '出圖'、'.'
    for anc in rel.parents:
        if str(anc) in ("", "."):
            # 這代表 root 本身，不要用（避免把整個 root 當 base_dir）
            continue
        cand = root / anc
        if cand.exists():
            return cand

    # 最後再試一次 root（通常不該用 root 驗證整棵樹）
    return None


# ---------- 主程式 ----------

def main():
    rows = []  # 新增：逐筆檢查紀錄
    ap = argparse.ArgumentParser(description="重整與驗證資產（含錯誤分類與缺失語系報告）")
    ap.add_argument("--root", required=True, help="專案根目錄（例：D:\\...\\6_slots_W004_豪有錢(Riches Galore)）")
    ap.add_argument("--config", default="asset_config.json", help="設定檔 JSON")
    ap.add_argument("--dry-run", action="store_true", help="試跑（不實際複製）")
    ap.add_argument("--validate-only", action="store_true", help="僅檢查：不複製、不移動")
    used_lang_group_fallback = False  # 若有啟用 language_groups 相容掃描，就會變 True


    # 新增：允許用 CLI 指定報告路徑
    ap.add_argument("--report", help="輸出報告路徑（未指定則輸出到 <root>/<root_name>_validation_report.txt）")
    args = ap.parse_args()

    root = Path(args.root)
    if not root.exists():
        raise SystemExit(f"根目錄不存在：{root}")

    # cfg = load_config(Path(args.config))
    cfg_path = find_config_path(args.config)
    cfg = load_config(cfg_path)
    # 自動或手動決定 expected_base
    if cfg.get("expected_from_root"):
        expected_base = root.name
        print(f"[INFO] 自動使用根資料夾名稱作為基底: {expected_base}")
    else:
        expected_base = cfg["expected_base_stem"]
        print(f"[INFO] 使用設定檔中的基底名稱: {expected_base}")

    nodes = cfg.get("nodes", [])
    exceptions = cfg.get("exceptions", {})
    skip_name = set(exceptions.get("skip_name_check_stems", []))
    skip_all = set(exceptions.get("skip_all_checks_stems", []))
    ignore_globs = exceptions.get("ignore_files_glob", [])
    overwrite = bool(cfg.get("copy_behavior", {}).get("overwrite_existing", False))
    
    # report_path = Path(cfg.get("report_path", "validation_report.txt"))
    # 變更：報告路徑預設跟 root 名稱走（可被 --report 或 config 覆蓋）
    # 報告路徑決策順序：CLI --report > config.report_path > 預設跟 root 名稱
    if args.report:
        report_path = Path(args.report)
    elif cfg.get("report_path"):
        # 如果設定檔有 report_path，也幫它加時間戳記避免覆蓋
        base = Path(cfg["report_path"])
        stem = base.stem
        suffix = base.suffix or ".txt"
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_path = base.with_name(f"{stem}_{ts}{suffix}")
    else:
        # 預設輸出到 <root>/<root_name>_validation_report_<timestamp>.txt
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_path = root / f"{root.name}_validation_report_{ts}.txt"

    # 統計器
    total = passed = failed = 0
    missing_nodes = []

    errors = {
        "ext": [],   # (path, reason)
        "size": [],
        "dims": [],
        "name": [],
        "missing_lang": []  # (node_path, size_folder, missing_code)
    }

    # { (node_path, size_key) : set(found_lang_codes) }
    found_lang_by_bucket: dict[tuple[str, str], set] = defaultdict(set)
    # 期待的語系集合（每個 lang_group node 用）
    expected_lang_codes_by_node: dict[str, set] = {}

    for node in nodes:
        node_type = node["type"]
        path = node["path"]
        naming_mode = node.get("naming_mode", "any")
        node_allowed_exts = [e.lower() for e in node.get("allowed_exts", [])]
        node_size_rule = node.get("size_rule_kb")
        dim_rule = node.get("dimension_rule", {"mode": "none"})
        dim_mode = dim_rule.get("mode", "none")
        sizes = node.get("sizes", {})  # dict: "WxH" -> rules

        # 先決定「要掃哪些來源根資料夾」
        base_dir = root / Path(path)
        base_dirs_to_scan: list[Path] = []

        if base_dir.exists():
            base_dirs_to_scan = [base_dir]
        else:
            if node_type == "lang_group":
                # 來源節點不存在 → 用 language_groups 中的目標分類資料夾
                alt_dirs = get_existing_lang_group_dirs(root, node)
                if alt_dirs:
                    print(f"[FALLBACK] 來源不存在，改用語系群組資料夾驗證：")
                    for d in alt_dirs:
                        print(f"          - {d}")
                    base_dirs_to_scan = alt_dirs
                    used_lang_group_fallback = True
                else:
                    # 兩個群組資料夾也都不存在才當缺失
                    missing_nodes.append(path)
                    print(f"[MISSING] 必要資料夾不存在：{base_dir}（且無任何語系群組資料夾）")
                    continue
            else:
                # 非語系節點照舊
                missing_nodes.append(path)
                print(f"[MISSING] 必要資料夾不存在：{base_dir}")
                continue

        # 語系分流節點：準備語系清單（攤平且長碼優先）
        lang_groups = {}
        lang_codes_all = []
        if node_type == "lang_group":
            lang_groups = node.get("language_groups", {})
            for g_folder in lang_groups.keys():
                ensure_dir(root / g_folder)  # 確保目標群組夾存在（複製時會用到）
            lang_codes_all = flatten_lang_codes(lang_groups)
            expected_lang_codes_by_node[path] = set(lang_codes_all)

        # 逐一掃描每個來源根
        for scan_base in base_dirs_to_scan:
            # 準備要處理的子資料夾
            size_dirs: list[Path] = []
            has_size_folders = bool(sizes)
            if has_size_folders:
                for p in scan_base.iterdir():
                    if p.is_dir() and is_wxh(p.name):
                        size_dirs.append(p)
            else:
                size_dirs = [scan_base]

            # 若宣告了 sizes 但實際沒任何尺寸子資料夾 → 直接掃根資料夾
            if has_size_folders and not size_dirs:
                print(f"[FALLBACK] 此節點未找到任何尺寸子資料夾，改用目前資料夾直接掃描：{scan_base}")
                size_dirs = [scan_base]
                has_size_folders = False

            for src_dir in size_dirs:
                # 取得此子資料夾適用的規則
                expected_dims = None
                allowed_exts = node_allowed_exts[:] if node_allowed_exts else None
                size_rule_this = node_size_rule

                if sizes:
                    key = src_dir.name  # "WxH"
                    s_rule = sizes.get(key, {})
                    if s_rule:
                        if s_rule.get("allowed_exts"):
                            allowed_exts = [e.lower() for e in s_rule["allowed_exts"]]
                        if s_rule.get("size_rule_kb") is not None:
                            size_rule_this = s_rule["size_rule_kb"]

                # 決定如何取得期望像素
                if dim_mode == "auto_from_folder":
                    wh = is_wxh(src_dir.name)
                    if wh:
                        expected_dims = wh
                elif dim_mode == "explicit_from_sizes":
                    if src_dir.name in sizes and is_wxh(src_dir.name):
                        expected_dims = is_wxh(src_dir.name)
                elif dim_mode == "from_name_suffix":
                    expected_dims = None
                else:
                    expected_dims = None

                # bucket key（語系缺失統計用）
                bucket_key = (path, src_dir.name if src_dir != scan_base else "_no_size_")
                if node_type != "lang_group":
                    bucket_key = None

                # 逐檔檢查
                for f in src_dir.iterdir():
                    if not f.is_file():
                        continue
                    if should_ignore(f.name, ignore_globs):
                        continue

                    total += 1
                    stem = f.stem
                    ext = f.suffix[1:].lower()
                    size_kb = round(f.stat().st_size / 1024, 2)

                    if stem in skip_all:
                        print(f"[SKIP-ALL] {f}")
                        passed += 1
                        # 分流統計（lang_group）
                        lang_for_copy = None
                        if node_type == "lang_group" and lang_codes_all:
                            base_part, lang_for_copy = parse_lang_with_codes(stem, lang_codes_all)
                            if bucket_key and lang_for_copy:
                                found_lang_by_bucket[bucket_key].add(lang_for_copy.lower())
                        # 目的地決定
                        if node_type == "lang_group":
                            dst_group = None
                            if lang_for_copy:
                                for g_folder, codes in lang_groups.items():
                                    if lang_for_copy.lower() in [c.lower() for c in codes]:
                                        dst_group = g_folder; break
                            if dst_group is None:
                                dst_group = list(lang_groups.keys())[0]
                            dst_base = root / dst_group
                        else:
                            dst_base = scan_base
                        rel_tail = (src_dir.relative_to(scan_base) if src_dir != scan_base else Path())
                        dst = dst_base / rel_tail / f.name
                        do_copy(f, dst, args.dry_run, overwrite, args.validate_only)
                        continue

                    # --- 檔案副檔名 ---
                    ext_ok = (allowed_exts is None) or (ext in allowed_exts)
                    if not ext_ok:
                        errors["ext"].append((str(f), f"expect one of {allowed_exts}, got .{ext}"))

                    # --- 檔案大小 ---
                    size_ok = check_size(size_kb, size_rule_this)
                    if not size_ok:
                        rng = []
                        if size_rule_this and size_rule_this.get("min_kb") is not None:
                            rng.append(f">={size_rule_this['min_kb']}KB")
                        if size_rule_this and size_rule_this.get("max_kb") is not None:
                            rng.append(f"<={size_rule_this['max_kb']}KB")
                        errors["size"].append((str(f), f"{size_kb}KB; expect " + " & ".join(rng) if rng else "rule"))

                    # --- 檔名規則 & 語系 ---
                    name_ok = False
                    lang = None
                    dims_ok = True

                    if naming_mode == "any":
                        name_ok = True

                    elif naming_mode == "base_only":
                        name_ok = (stem == expected_base) or (stem in skip_name)

                    elif naming_mode == "base_plus_lang":
                        base_part, lang = parse_lang_with_codes(stem, lang_codes_all)
                        name_ok = ((base_part == expected_base) or (stem in skip_name)) and (lang is not None)
                        if bucket_key and lang:
                            found_lang_by_bucket[bucket_key].add(lang.lower())

                    elif naming_mode == "base_plus_size":
                        m = re.search(r"_([0-9]+x[0-9]+)$", stem)
                        if m:
                            name_base = stem[:m.start()]
                            name_ok = (name_base == expected_base) or (stem in skip_name)
                            if dim_mode == "from_name_suffix":
                                wh = is_wxh(m.group(1))
                                if wh and sizes:
                                    dims_ok = (m.group(1) in sizes.keys())
                            else:
                                dims_ok = True
                        else:
                            name_ok = False
                            dims_ok = False

                    if not name_ok:
                        errors["name"].append((str(f), "expected base match (and language suffix if required)"))

                    # --- 實際像素檢查（圖片類型 & 有 expected_dims） ---
                    if expected_dims and ext in LANG_IMG_EXTS:
                        ok, w, h, err = check_dims_with_pillow(f, expected_dims)
                        if not ok:
                            dims_ok = False
                            reason = err or f"{w}x{h} != {expected_dims[0]}x{expected_dims[1]}"
                            errors["dims"].append((str(f), reason))

                    overall = ext_ok and size_ok and name_ok and dims_ok
                    if not overall:
                        failed += 1
                        why = []
                        if not ext_ok:  why.append("ext")
                        if not size_ok: why.append("size")
                        if not name_ok: why.append("name")
                        if not dims_ok: why.append("dims")

                        rows.append({
                            "file": str(f),
                            "result": "PASS" if overall else "FAIL",
                            "checks": "ok" if overall else "+".join(why)
                        })
                        print(f"[NG] {f} -> {'+'.join(why)}")
                        continue

                    # --- 複製（含語系分流） ---
                    if node_type == "lang_group":
                        dst_group = None
                        if lang:
                            for g_folder, codes in lang_groups.items():
                                if lang.lower() in [c.lower() for c in codes]:
                                    dst_group = g_folder; break
                        if dst_group is None:
                            dst_group = list(lang_groups.keys())[0]
                        dst_base = root / dst_group
                    else:
                        dst_base = scan_base

                    rel_tail = (src_dir.relative_to(scan_base) if src_dir != scan_base else Path())
                    dst = dst_base / rel_tail / f.name
                    do_copy(f, dst, args.dry_run, overwrite, args.validate_only)
                    passed += 1

    # ---------- 缺失語系統計（針對 lang_group 節點） ----------
    for node in nodes:
        if node["type"] != "lang_group":
            continue
        path = node["path"]
        expected_langs = expected_lang_codes_by_node.get(path, set())
        if not expected_langs:
            continue

        base_dir = root / Path(path)
        scan_bases = []
        if base_dir.exists():
            scan_bases = [base_dir]
        else:
            # 來源不存在 → 用語系群組資料夾集合
            alt_dirs = get_existing_lang_group_dirs(root, node)
            if alt_dirs:
                print(f"[FALLBACK] 缺少[{base_dir}]來源目錄改用語系群組資料夾直接驗證不搬移：")
                for d in alt_dirs:
                    print(f"          - {d}")
                scan_bases = alt_dirs
            else:
                continue

        sizes = node.get("sizes", {})
        has_size_folders = bool(sizes)
        all_bucket_keys = set()

        # 蒐集所有 bucket（尺寸資料夾名；若沒有則用 _no_size_）
        for scan_base in scan_bases:
            if has_size_folders:
                found_any = False
                for p in scan_base.iterdir():
                    if p.is_dir() and is_wxh(p.name):
                        all_bucket_keys.add(p.name)
                        found_any = True
                if not found_any:
                    all_bucket_keys.add("_no_size_")
            else:
                all_bucket_keys.add("_no_size_")

        # 依 bucket 計算缺失語系
        for size_key in sorted(all_bucket_keys):
            found = found_lang_by_bucket.get((path, size_key), set())
            missing = sorted(list(expected_langs - found))
            for m in missing:
                errors["missing_lang"].append((f"{path}", size_key, m))


    # ---------- 輸出摘要 ----------
    print(f"\n[SUMMARY] total={total} passed={passed} failed={failed}")
    if missing_nodes:
        print("[MISSING] 以下必要資料夾不存在：")
        for m in missing_nodes:
            print(" -", m)
    print("[ERROR COUNT] ext={}, size={}, dims={}, name={}, missing_lang={}".format(
        len(errors["ext"]), len(errors["size"]), len(errors["dims"]), len(errors["name"]), len(errors["missing_lang"])
    ))
    if not PIL_OK:
        print("[NOTE] 未安裝 Pillow：圖片像素檢查已停用（安裝：python -m pip install pillow）")

    # ---------- 簡單版搬檔案（從 出圖\01_遊戲入口圖 -> 出圖） ----------
    # py .\restructure_and_validate.py ` --root "D:\FTG資料統整異動備份\17_slots_W019_黃金骷髏島(Skull Island)" ` --validate-only
    filename = "Preview_FTG官網_遊戲列表頁.jpg"
    if used_lang_group_fallback:
        # 已確定此輪是使用 language_groups 結構：不做搬移，只檢查出圖直層是否存在
        dst = root / "出圖" / filename
        if dst.exists():
            print(f"[CHECK] 已存在檔案：{dst}")
        else:
            print(f"[MISSING] 缺少檔案：{dst}")
    else:
        # 維持舊流程：先找舊路徑，有就搬到出圖直層；沒有就檢查直層是否已經存在
        legacy_src = root / "出圖" / "01_遊戲入口圖" / filename
        dst = root / "出圖" / filename

        if legacy_src.exists():
            if args.dry_run:
                print(f"[DRY-RUN] MOVE: {legacy_src} -> {dst}")
            else:
                try:
                    if dst.exists() and not overwrite:
                        print(f"[SKIP] 目的地已存在且未允許覆蓋：{dst}")
                    else:
                        try:
                            dst.unlink(missing_ok=True)
                        except TypeError:
                            if dst.exists():
                                dst.unlink()
                        shutil.move(str(legacy_src), str(dst))
                        print(f"[MOVED] {legacy_src} -> {dst}")
                except Exception as e:
                    print(f"[ERROR] 搬移失敗: {e}")
        else:
            if dst.exists():
                print(f"[CHECK] 已存在檔案：{dst}")
            else:
                print(f"[MISSING] 缺少檔案：{dst}")

    # ---------- 輸出純文字報告 ----------
    lines = []
    lines.append(f"ROOT: {root}")
    lines.append(f"EXPECTED_BASE: {expected_base}")
    lines.append(f"TOTAL: {total}  PASSED: {passed}  FAILED: {failed}")
    if missing_nodes:
        lines.append("\n[MISSING NODES]")
        for m in missing_nodes:
            lines.append(f"- {m}")

    def dump_block(title, items, fmt):
        if not items: return
        lines.append(f"\n[{title}]  count={len(items)}")
        for it in items:
            lines.append(fmt(it))

    dump_block("EXT WRONG",  errors["ext"],  lambda t: f"- {t[0]} :: {t[1]}")
    dump_block("SIZE WRONG", errors["size"], lambda t: f"- {t[0]} :: {t[1]}")
    dump_block("DIMS WRONG", errors["dims"], lambda t: f"- {t[0]} :: {t[1]}")
    dump_block("NAME WRONG", errors["name"], lambda t: f"- {t[0]} :: {t[1]}")
    if errors["missing_lang"]:
        lines.append(f"\n[MISSING LANG]  count={len(errors['missing_lang'])}")
        for node_path, size_key, code in errors["missing_lang"]:
            lines.append(f"- {node_path} / {size_key} :: {code}")

    if rows:
        lines.append("\n[DETAILS] 每檔檢查結果")
        for r in rows:
            lines.append(f"{r['result']:4} | {r['file']} | {r['checks']}")

    report_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"[REPORT] 已輸出：{report_path.resolve()}")



if __name__ == "__main__":
    main()
