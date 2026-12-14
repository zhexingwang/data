# -*- coding: utf-8 -*-
"""
データ集約.py

前段階で生成された結果フォルダ内の result/postcheck_predictions.csv を読み込み、
「ロット番号・工程・計測チャンネル」ごとに pred 列を横に並べた csv を output フォルダへ出力する。
仕様の詳細は同じフォルダの readme.md を参照。
"""

import re
import sys
from pathlib import Path

import pandas as pd

# ============================================================
# 設定
# ============================================================
TARGET_CSV = Path("result") / "postcheck_predictions.csv"
OUTPUT_DIR = Path(__file__).resolve().parent.parent / "output"   # data と同じ階層
SUBSTANCE_ORDER = ["Toc-g", "Toc-a", "T3-a", "T3-g", "LA", "OA", "OH", "AA"]
CURVE_PROCESS_ORDER = ["ad", "de", "ester"]
PROCESSES = ["吸着", "脱離", "再生"]
CHANNELS = ["ch2", "ch3"]
TIME_FORMAT = "%Y/%m/%d %H:%M:%S"

# フォルダ名の正規表現
#   YYYYMMDD_HHMM_postcheck_ロット_日付_工程[_ch]_物質種_検量線何工程用_検量線HHMM_ハッシュ
FOLDER_PATTERN = re.compile(
    r"^(?P<run_date>\d{8})_(?P<run_time>\d{4})_postcheck_"
    r"(?P<lot>ESX\d{3})_"
    r"(?P<date>\d{6})_"
    r"(?P<process>[^_]+)_"
    r"(?:(?P<channel>ch\d+)_)?"
    r"(?P<substance>[^_]+)_"
    r"(?P<curve_proc>[^_]+)_"
    r"(?P<curve_hhmm>\d{4})_"
    r"(?P<hash>[0-9A-Za-z]+)$"
)


# ============================================================
# 入力フォルダの指定
# ============================================================
def ask_input_dir() -> Path:
    raw = input("入力フォルダのパスを入力してください: ")
    path_str = raw.strip().strip('"').strip("'").strip()
    path = Path(path_str)
    if not path_str or not path.exists() or not path.is_dir():
        print(f"[エラー] フォルダが見つかりません: {path_str}")
        sys.exit(1)
    return path


# ============================================================
# フォルダ名の解析
# ============================================================
def parse_folder_name(name: str):
    """(情報の辞書, None) または (None, スキップ理由) を返す"""
    m = FOLDER_PATTERN.match(name)
    if not m:
        return None, "命名規則に合わない"

    info = m.groupdict()

    if info["process"] not in PROCESSES:
        return None, f"工程が不正: {info['process']}"
    if info["substance"] not in SUBSTANCE_ORDER:
        return None, f"物質種が不正（ハイフン付きで指定）: {info['substance']}"
    if info["curve_proc"] not in CURVE_PROCESS_ORDER:
        return None, f"検量線何工程用が不正: {info['curve_proc']}"

    if info["process"] == "吸着":
        if info["channel"] is None:
            return None, "吸着工程なのに計測チャンネルがない"
        if info["channel"] not in CHANNELS:
            return None, f"計測チャンネルが不正: {info['channel']}"
    else:
        if info["channel"] is not None:
            return None, "吸着工程以外なのに計測チャンネルがある"

    try:
        pd.to_datetime(info["date"], format="%y%m%d")
    except ValueError:
        return None, f"日付が不正: {info['date']}"

    return info, None


# ============================================================
# csv の読み込みと前処理
# ============================================================
def load_predictions(csv_path: Path, folder_name: str):
    """(DataFrame[time, pred], 変換失敗行数) を返す。読めなければ (None, 理由)"""
    try:
        df = pd.read_csv(csv_path, usecols=["index", "pred"], dtype={"index": str})
    except pd.errors.EmptyDataError:
        return None, "csv の中身が空"
    except ValueError as e:
        return None, f"必要な列（index, pred）がない: {e}"

    if df.empty:
        return None, "csv の中身が空"

    # index → datetime（文字列として変換）
    df["index"] = df["index"].str.strip().str.replace(r"\.0$", "", regex=True)
    df["time"] = pd.to_datetime(df["index"], format="%Y%m%d%H%M%S", errors="coerce")
    n_fail = int(df["time"].isna().sum())
    df = df.dropna(subset=["time"])

    # pred → 数値（変換できない値は空欄）
    df["pred"] = pd.to_numeric(df["pred"], errors="coerce")

    # time 基準で重複除去（最初の1行を残す）
    df = df[["time", "pred"]].drop_duplicates(subset="time", keep="first")

    if df.empty:
        return None, "有効な行がない"
    return (df, n_fail), None


# ============================================================
# 列名の決定と並び順
# ============================================================
def build_column_names(keys):
    """keys: (物質種, 検量線何工程用, HHMM) のリスト → {key: 列名}（並び順どおり）"""
    def sort_key(k):
        sub, proc, hhmm = k
        return (SUBSTANCE_ORDER.index(sub), hhmm, CURVE_PROCESS_ORDER.index(proc))

    keys = sorted(set(keys), key=sort_key)

    count = {}
    for sub, proc, hhmm in keys:
        count[(sub, hhmm)] = count.get((sub, hhmm), 0) + 1

    names = {}
    for sub, proc, hhmm in keys:
        if count[(sub, hhmm)] > 1:
            names[(sub, proc, hhmm)] = f"{sub}_{proc}_{hhmm}"   # 重複した列だけ変更
        else:
            names[(sub, proc, hhmm)] = f"{sub}_{hhmm}"
    return names


def output_file_name(lot, process, channel):
    if process == "吸着":
        return f"{lot}_{process}_{channel}.csv"
    return f"{lot}_{process}.csv"


# ============================================================
# メイン
# ============================================================
def main():
    input_dir = ask_input_dir()
    print(f"\n入力フォルダ: {input_dir.resolve()}")

    folders = sorted(p for p in input_dir.iterdir() if p.is_dir())   # ファイルは無視

    skipped = []        # (フォルダ名, 理由)
    warnings = []       # 警告メッセージ
    fail_counts = []    # (フォルダ名, 変換失敗行数)
    # groups[(lot, process, channel)][(substance, curve_proc, hhmm)] = [df, ...]
    groups = {}
    seen = {}           # 再実行による重複検出用

    for folder in folders:
        info, reason = parse_folder_name(folder.name)
        if reason:
            skipped.append((folder.name, reason))
            continue

        csv_path = folder / TARGET_CSV
        if not csv_path.is_file():
            skipped.append((folder.name, f"{TARGET_CSV.as_posix()} がない"))
            continue

        result, reason = load_predictions(csv_path, folder.name)
        if reason:
            skipped.append((folder.name, reason))
            continue
        df, n_fail = result
        fail_counts.append((folder.name, n_fail))

        # 日付の食い違いチェック（index の日付に含まれているか）
        folder_date = pd.to_datetime(info["date"], format="%y%m%d").date()
        if folder_date not in set(df["time"].dt.date):
            warnings.append(
                f"日付の食い違い: {folder.name}（フォルダ名の日付 {folder_date} が index に含まれない）"
            )

        group_key = (info["lot"], info["process"], info["channel"])
        col_key = (info["substance"], info["curve_proc"], info["curve_hhmm"])

        dup_key = (group_key, info["date"], col_key)
        if dup_key in seen:
            warnings.append(
                f"重複フォルダ: {folder.name}（{seen[dup_key]} と同じロット・日付・物質種・検量線）"
            )
        else:
            seen[dup_key] = folder.name

        groups.setdefault(group_key, {}).setdefault(col_key, []).append(df)

    n_target = len(folders) - len(skipped)
    print(f"読み込んだフォルダ数: {n_target} / {len(folders)}")

    if skipped:
        print(f"\nスキップしたフォルダ: {len(skipped)} 件")
        for name, reason in skipped:
            print(f"  - {name}: {reason}")

    if fail_counts:
        print("\nindex の変換に失敗した行数:")
        for name, n in fail_counts:
            print(f"  - {name}: {n} 行")

    if warnings:
        print(f"\n警告: {len(warnings)} 件")
        for w in warnings:
            print(f"  - {w}")

    if not groups:
        print("\n処理対象のフォルダがありません。処理を終了します。")
        return

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    print(f"\n出力先: {OUTPUT_DIR}")

    def group_sort(k):
        lot, process, channel = k
        return (lot, PROCESSES.index(process), channel or "")

    for group_key in sorted(groups, key=group_sort):
        lot, process, channel = group_key
        columns = groups[group_key]
        names = build_column_names(columns.keys())

        merged = None
        for col_key, col_name in names.items():
            # 日付が異なるデータを縦に連結 → time 基準で重複除去
            s = (
                pd.concat(columns[col_key], ignore_index=True)
                .drop_duplicates(subset="time", keep="first")
                .rename(columns={"pred": col_name})
            )
            # time の完全一致で結合（outer join）
            merged = s if merged is None else merged.merge(s, on="time", how="outer")

        merged = merged.sort_values("time").reset_index(drop=True)
        merged = merged[["time"] + list(names.values())]

        t_first = merged["time"].iloc[0].strftime(TIME_FORMAT)
        t_last = merged["time"].iloc[-1].strftime(TIME_FORMAT)
        merged["time"] = merged["time"].dt.strftime(TIME_FORMAT)

        out_path = OUTPUT_DIR / output_file_name(lot, process, channel)
        merged.to_csv(out_path, index=False, encoding="utf-8-sig")   # 上書き

        print(f"\n[出力] {out_path.name}")
        print(f"  行数: {len(merged)}")
        print(f"  列名: {', '.join(merged.columns)}")
        print(f"  期間: {t_first} ～ {t_last}")

    print("\n処理が完了しました。")


if __name__ == "__main__":
    main()
