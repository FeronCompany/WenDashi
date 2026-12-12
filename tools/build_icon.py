"""把 assets/png/app_<size>.png 合成为多尺寸 Windows 图标 assets/app.ico。

用法：
    powershell -ExecutionPolicy Bypass -File tools\\make_icon.ps1
    python tools\\build_icon.py
ICO 采用 PNG 压缩条目（Vista 及以上支持），无需额外依赖。
"""
import os
import shutil
import struct
import sys

SIZES = [256, 128, 64, 48, 32, 24, 16]
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PNG_DIR = os.path.join(ROOT, "assets", "png")
ICO_PATH = os.path.join(ROOT, "assets", "app.ico")
PNG_PATH = os.path.join(ROOT, "assets", "app.png")


def main():
    entries = []
    for size in SIZES:
        path = os.path.join(PNG_DIR, "app_%d.png" % size)
        if not os.path.isfile(path):
            print("缺少 PNG：%s" % path)
            return 1
        with open(path, "rb") as fp:
            entries.append((size, fp.read()))

    header = struct.pack("<HHH", 0, 1, len(entries))
    offset = 6 + 16 * len(entries)
    dirs = b""
    blobs = b""
    for size, data in entries:
        dim = 0 if size >= 256 else size
        dirs += struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
        blobs += data

    with open(ICO_PATH, "wb") as fp:
        fp.write(header + dirs + blobs)
    shutil.copyfile(os.path.join(PNG_DIR, "app_256.png"), PNG_PATH)
    print("已生成 %s（%d 字节，%d 个尺寸）" % (ICO_PATH, os.path.getsize(ICO_PATH), len(entries)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
