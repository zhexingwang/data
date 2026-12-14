# -*- coding: utf-8 -*-
"""
起動.py

他の PC で データ集約.py を実行するための入口。
Python のバージョンを確認し、pandas が無ければこの Python へ入れたあと、
同じフォルダの データ集約.py を、書き換えずにそのまま起動する。
"""

import subprocess
import sys
from pathlib import Path

ORIGINAL_NAME = "データ集約.py"
MIN_PYTHON = (3, 9)
MIN_PANDAS = (2, 0)
PANDAS_SPEC = "pandas>=2"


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
        if not install_pandas():
            sys.exit(1)
        version_text = pandas_version_text()
        if not pandas_version_ok(version_text):
            print("[エラー] pandas を入れたあとも、この Python から読み込めませんでした。")
            print(f"  使用中の Python: {sys.executable}")
            print(f'  手動で入れる場合: "{sys.executable}" -m pip install "{PANDAS_SPEC}"')
            sys.exit(1)

    print(f"pandas {version_text} を使用します。")
    print(f"{ORIGINAL_NAME} を実行します。", flush=True)
    completed = subprocess.run([sys.executable, str(script)])
    sys.exit(completed.returncode)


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
