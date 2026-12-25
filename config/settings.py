import copy
import json
from pathlib import Path

DEFAULT_CONFIG = {
    "keymap": {"left": "a", "down": "s", "up": "w", "right": "d"},
    "fixed_layout_note": "右侧玩家轨 / 顶部接收器 / 上飞音符（只读锁定）",
    "latency_ms": 0,
    "invert_side": True,  # True=反转谱面侧过滤，修正按成人机的问题
    "game_dir": "",
    "song_name": "",
    "chart_path": "",
    "theme": "glass_light",
}


class ConfigManager:
    def __init__(self):
        self.path = Path.home() / ".fnf_visual_bot" / "settings.json"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.config = copy.deepcopy(DEFAULT_CONFIG)
        self.load()

    def load(self):
        if self.path.exists():
            try:
                with open(self.path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                for k, v in data.items():
                    if k == "keymap" and isinstance(v, dict):
                        self.config["keymap"].update(v)
                    else:
                        self.config[k] = v
            except Exception:
                pass

    def save(self):
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(self.config, f, ensure_ascii=False, indent=2)

    def get(self, key, default=None):
        return self.config.get(key, default)

    def set(self, key, value):
        self.config[key] = value