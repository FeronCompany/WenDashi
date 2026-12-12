"""本地配置读写（主题、窗口偏好等），保存在 %LOCALAPPDATA%\\文大师。"""
import json
import os

APP_NAME = "文大师"
DEFAULTS = {"theme": "dark", "last_page": "overview"}


def config_dir():
    base = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), APP_NAME)
    try:
        os.makedirs(base, exist_ok=True)
    except OSError:
        pass
    return base


def config_path():
    return os.path.join(config_dir(), "settings.json")


def load():
    data = dict(DEFAULTS)
    try:
        with open(config_path(), encoding="utf-8") as fp:
            raw = json.load(fp)
        if isinstance(raw, dict):
            data.update(raw)
    except Exception:
        pass
    return data


def save(patch):
    data = load()
    data.update(patch or {})
    try:
        with open(config_path(), "w", encoding="utf-8") as fp:
            json.dump(data, fp, ensure_ascii=False, indent=2)
    except OSError:
        pass
    return data
