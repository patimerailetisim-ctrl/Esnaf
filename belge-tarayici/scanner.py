"""Belge Tarayıcı'yı başlatır.

Kullanım:  python scanner.py [fotoğraf ...]
"""

import sys


def start() -> int:
    try:
        from belge_tarayici.ui.app import main
    except ImportError as error:
        print(f"Eksik kütüphane: {error.name}", file=sys.stderr)
        if error.name in ("tkinter", "_tkinter"):
            print("Tkinter gerekli. Debian/Ubuntu: sudo apt install python3-tk", file=sys.stderr)
        else:
            print(f'Kurulum: "{sys.executable}" -m pip install -r requirements.txt', file=sys.stderr)
        return 1
    main(sys.argv[1:])
    return 0


if __name__ == "__main__":
    sys.exit(start())
