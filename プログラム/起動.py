# -*- coding: utf-8 -*-
"""
起動.py

他の PC で データ集約.py を実行するための入口。このファイルは プログラム フォルダの中にある。
Windows 64bit では、1つ上の 起動.bat が、このフォルダの python で起動する。
その場合、Python も pandas もインストールしない。

生データの場所は、下の RAW_DATA_DIR を書き換える。
"""

import subprocess
import sys
from pathlib import Path

ORIGINAL_NAME = "データ集約.py"
BUNDLED_PYTHON = Path("python") / "python.exe"
MIN_PYTHON = (3, 9)
MIN_PANDAS = (2, 0)
PANDAS_SPEC = "pandas>=2"

# ============================================================
# 生データの場所（この1行を自由に書き換える）
# ============================================================
# 起動.py からの相対パスでも、絶対パスでもよい。前後の空白と " ' は無視する。
#
#   RAW_DATA_DIR = "../data"       # 起動.bat の隣にある data フォルダ
#   RAW_DATA_DIR = "/data"         # /data フォルダ
#   RAW_DATA_DIR = "C:/data"       # Windows の任意のフォルダ（\ でも / でもよい）
#   RAW_DATA_DIR = ""              # 空なら、実行時にパスを入力する
RAW_DATA_DIR = "../data"


def main():
    if sys.version_info < MIN_PYTHON:
        print("[エラー] Python 3.9 以上が必要です。")
        print(f"  今のバージョン: {sys.version.split()[0]}")
        print(f"  使用中の Python: {sys.executable}")
        print("  https://www.python.org/ から 3.9 以上を入れてください。")
        print("  Windows では、インストール時に「Add python.exe to PATH」にチェックします。")
        sys.exit(1)

    script = Path(__file__).resolve().parent / ORIGINAL_NAME
    if not script.is_file():
        print(f"[エラー] 同じフォルダに {ORIGINAL_NAME} がありません。")
        print(f"  探した場所: {script}")
        sys.exit(1)

    print("環境を確認しています...", flush=True)
    version_text = pandas_version_text()
    if not pandas_version_ok(version_text):
        if using_bundled_python():
            print("[エラー] 同梱の pandas を読み込めませんでした。")
            print(f"  使用中の Python: {sys.executable}")
            print("  プログラム\\python フォルダが欠けずにコピーされているか確認してください。")
            sys.exit(1)
        if not install_pandas():
            sys.exit(1)
        version_text = pandas_version_text()
        if not pandas_version_ok(version_text):
            print("[エラー] pandas を入れたあとも、この Python から読み込めませんでした。")
            print(f"  使用中の Python: {sys.executable}")
            print(f'  手動で入れる場合: "{sys.executable}" -m pip install "{PANDAS_SPEC}"')
            sys.exit(1)

    print(f"pandas {version_text} を使用します。")
    raw_data_dir = resolve_raw_data_dir(RAW_DATA_DIR, script.parent)
    if raw_data_dir is not None and not raw_data_dir_exists(raw_data_dir):
        sys.exit(1)
    sys.exit(run_original(script, raw_data_dir))


def bundled_python_path():
    return Path(__file__).resolve().parent / BUNDLED_PYTHON


def using_bundled_python():
    """起動.bat が同梱の python.exe で動かしているとき True。"""
    expected = bundled_python_path()
    try:
        return expected.is_file() and Path(sys.executable).resolve() == expected.resolve()
    except OSError:
        return False


def resolve_raw_data_dir(raw, base_dir):
    """設定文字列を入力フォルダの Path にする。空なら None（実行時に入力）。"""
    text = str(raw).strip().strip('"').strip("'").strip()
    if text == "":
        return None
    path = Path(text).expanduser()
    if not path.is_absolute():
        path = base_dir / path
    return path.resolve()


def raw_data_dir_exists(path):
    if path.exists() and path.is_dir():
        return True
    print("[エラー] 生データのフォルダが見つかりません。")
    print(f"  設定 RAW_DATA_DIR: {RAW_DATA_DIR}")
    print(f"  探した場所: {path}")
    print("  起動.py の RAW_DATA_DIR を、実在するフォルダに書き換えてください。")
    print("  空文字にすると、実行時にパスを入力できます。")
    return False


def run_original(script, raw_data_dir):
    """データ集約.py を起動する。raw_data_dir があればそのパスを渡す。"""
    if raw_data_dir is not None:
        print(f"生データ: {raw_data_dir}", flush=True)
    print(f"{ORIGINAL_NAME} を実行します。", flush=True)
    command = [sys.executable, str(script)]
    if raw_data_dir is None:
        completed = subprocess.run(command)
    else:
        completed = subprocess.run(command, input=str(raw_data_dir) + "\n", text=True)
    return completed.returncode


def pandas_version_ok(text):
    """pandas 2 以上なら True。"""
    parsed = parse_version(text)
    return parsed is not None and parsed >= MIN_PANDAS


def parse_version(text):
    """'3.1.2' のような文字列を (major, minor) にする。解釈できなければ None。"""
    if text is None:
        return None
    numbers = []
    for part in text.split("."):
        digits = ""
        for ch in part:
            if ch.isdigit():
                digits += ch
            else:
                break
        if digits == "":
            break
        numbers.append(int(digits))
    if not numbers:
        return None
    while len(numbers) < 2:
        numbers.append(0)
    return tuple(numbers[:2])


def pandas_version_text():
    """この Python に入っている pandas の版文字列。無ければ None。"""
    probe = "import pandas as pd\nprint(pd.__version__)\n"
    result = subprocess.run(
        [sys.executable, "-c", probe],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        return None
    lines = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    if not lines:
        return None
    return lines[-1]


def pip_install_command(user_site):
    command = [
        sys.executable,
        "-m",
        "pip",
        "install",
        "--disable-pip-version-check",
        PANDAS_SPEC,
    ]
    if user_site:
        command.append("--user")
    return command


def install_pandas():
    if not ensure_pip():
        return False
    print("pandas が入っていないか、バージョンが 2 未満です。")
    print("インストールします。ネット接続が必要です。")
    if subprocess.run(pip_install_command(False)).returncode == 0:
        return True
    print("ユーザー領域へのインストールを試みます...")
    if subprocess.run(pip_install_command(True)).returncode == 0:
        return True
    print("[エラー] pandas をインストールできませんでした。")
    print("  ネット接続を確認するか、次のコマンドを手動で実行してください。")
    print(f'  "{sys.executable}" -m pip install "{PANDAS_SPEC}"')
    print("  インストールが禁止されている PC では、管理者に pandas の導入を依頼してください。")
    return False


def ensure_pip():
    result = subprocess.run(
        [sys.executable, "-m", "pip", "--version"],
        capture_output=True,
        text=True,
    )
    if result.returncode == 0:
        return True
    print("pip が無いため、Python 標準の ensurepip で導入します...")
    made = subprocess.run([sys.executable, "-m", "ensurepip", "--upgrade"])
    if made.returncode != 0:
        print("[エラー] pip を導入できませんでした。")
        print("  python.org の Python を入れ直すか、pip を有効にしてください。")
        return False
    return True


if __name__ == "__main__":
    main()
