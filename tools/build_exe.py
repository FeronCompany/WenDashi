"""打包 文大师 为可分发的单文件 exe。

用法：
    python tools\\build_exe.py                # 输出到 用户文档\\文大师发布
    python tools\\build_exe.py --out D:\\发布   # 指定输出目录
    python tools\\build_exe.py --no-zip        # 不生成 zip

产物（均在输出目录内，不进仓库）：
    文大师.exe                 单文件程序
    使用说明.txt               面向普通用户的三分钟上手说明
    文大师_v<版本>.zip         上述文件的压缩包，便于直接分发
"""
import argparse
import os
import shutil
import subprocess
import sys
import zipfile

VERSION = "1.0.0"
APP_NAME = "文大师"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
ASSETS = os.path.join(ROOT, "assets")
ICON = os.path.join(ASSETS, "app.ico")
VERSION_FILE = os.path.join(ROOT, "tools", "version_info.txt")
ENTRY = os.path.join(SRC, "main.py")

GUIDE = """文大师 · Windows 系统管家 v{ver}
========================================

【启动】双击 文大师.exe 即可运行，无需安装 Python 或其它运行库。
【权限】右键“以管理员身份运行”可获得完整能力：清理系统临时目录与
        Windows 更新缓存、修复 HKLM 下的服务与注册表项。
【功能】系统概览 / 磁盘清理 / 性能监控 / 注册表体检 / 启动项 /
        应用管理 / 设置（深浅色主题）
【数据】全部在本机处理，不联网：
        配置  %LOCALAPPDATA%\\文大师\\settings.json
        备份  %LOCALAPPDATA%\\文大师\\backup\\*.reg
        启动项存档  注册表 HKCU\\Software\\文大师\\Startup
【注意】1. 单文件版首次启动需解包，约 2-3 秒，之后启动更快。
        2. 程序未做代码签名，若出现 SmartScreen 提示，请选择“仍要运行”。
        3. 体检/清理等操作均先备份或可逆，但仍建议先确认项目来源。
【卸载】绿色软件，删除 文大师.exe 即可；如需清干净，同时删除
        %LOCALAPPDATA%\\文大师 目录。
"""


def default_out():
    base = os.path.join(os.path.expanduser("~"), "Documents")
    if not os.path.isdir(base):
        base = os.path.expanduser("~")
    return os.path.join(base, APP_NAME + "发布")


def ensure_pyinstaller():
    try:
        import PyInstaller  # noqa: F401
        return True
    except ImportError:
        print("未检测到 PyInstaller，正在安装…")
        for extra in ([], ["-i", "https://pypi.tuna.tsinghua.edu.cn/simple"]):
            cmd = [sys.executable, "-m", "pip", "install", "--disable-pip-version-check",
                   "--no-input", "pyinstaller"] + extra
            if subprocess.run(cmd).returncode == 0:
                return True
            print("安装失败，尝试备用镜像…")
        return False


def build(out_dir):
    build_dir = os.path.join(out_dir, ".build")
    dist_dir = os.path.join(build_dir, "dist")
    work_dir = os.path.join(build_dir, "work")
    os.makedirs(build_dir, exist_ok=True)

    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean", "--onefile", "--windowed",
        "--name", APP_NAME,
        "--icon", ICON,
        "--add-data", ASSETS + ";assets",
        "--paths", SRC,
        "--version-file", VERSION_FILE,
        "--distpath", dist_dir,
        "--workpath", work_dir,
        "--specpath", build_dir,
        ENTRY,
    ]
    print("执行打包：")
    print("  " + " ".join(cmd[2:]))
    if subprocess.run(cmd).returncode != 0:
        return False

    exe_src = os.path.join(dist_dir, APP_NAME + ".exe")
    if not os.path.isfile(exe_src):
        print("打包失败：未找到生成的 exe")
        return False

    exe_dst = os.path.join(out_dir, APP_NAME + ".exe")
    shutil.copyfile(exe_src, exe_dst)
    guide = os.path.join(out_dir, "使用说明.txt")
    with open(guide, "w", encoding="utf-8-sig") as fp:
        fp.write(GUIDE.format(ver=VERSION))

    icons_dir = os.path.join(out_dir, "assets")
    os.makedirs(icons_dir, exist_ok=True)
    for name in ("app.ico", "app.png"):
        src = os.path.join(ASSETS, name)
        if os.path.isfile(src):
            shutil.copyfile(src, os.path.join(icons_dir, name))
    print("已输出：%s（%.1f MB）" % (exe_dst, os.path.getsize(exe_dst) / 1024 / 1024))
    print("已输出：%s" % guide)
    return True


def make_zip(out_dir):
    zip_path = os.path.join(out_dir, "%s_v%s.zip" % (APP_NAME, VERSION))
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for rel in (APP_NAME + ".exe", "使用说明.txt", "assets/app.ico", "assets/app.png"):
            path = os.path.join(out_dir, rel.replace("/", os.sep))
            if os.path.isfile(path):
                zf.write(path, os.path.join(APP_NAME, rel.replace("/", os.sep)))
    print("已输出：%s（%.1f MB）" % (zip_path, os.path.getsize(zip_path) / 1024 / 1024))
    return zip_path


def main():
    parser = argparse.ArgumentParser(description="打包 文大师 为单文件 exe")
    parser.add_argument("--out", default=None, help="输出目录，默认 用户文档\\文大师发布")
    parser.add_argument("--no-zip", action="store_true", help="不生成 zip 压缩包")
    parser.add_argument("--keep-build", action="store_true", help="保留中间构建目录")
    args = parser.parse_args()

    raw = (args.out or default_out()).replace("\ufeff", "").strip().strip('"')
    out_dir = os.path.abspath(raw)
    os.makedirs(out_dir, exist_ok=True)
    print("输出目录：%s" % out_dir)

    for path, label in ((ENTRY, "src\\main.py"), (ICON, "assets\\app.ico"),
                        (VERSION_FILE, "tools\\version_info.txt")):
        if not os.path.isfile(path):
            print("缺少 %s，无法打包" % label)
            return 1
    if not ensure_pyinstaller():
        print("PyInstaller 安装失败，请检查网络或手动 pip install pyinstaller")
        return 1

    if not build(out_dir):
        return 1
    if not args.no_zip:
        make_zip(out_dir)

    build_dir = os.path.join(out_dir, ".build")
    if not args.keep_build:
        shutil.rmtree(build_dir, ignore_errors=True)
    else:
        print("中间目录保留：%s" % build_dir)

    print("\n完成，可直接把整个目录或 zip 发给用户。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
