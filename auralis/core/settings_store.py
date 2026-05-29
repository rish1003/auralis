from __future__ import annotations

import json
from pathlib import Path


DEFAULT_SETTINGS: dict[str, object] = {
    "theme_mode": "Light",
    "focus_minutes": 25,
    "reminders": True,
    "monitoring": True,
    "compact_sidebar": True,
    "blocked_apps": ["Discord.exe", "Chrome.exe", "Spotify.exe"],
    "blocked_websites": ["youtube.com", "instagram.com", "reddit.com"],
    "music_folder": "",
}


class SettingsStore:
    def __init__(self, path: str = "auralis_settings.json") -> None:
        base_dir = Path(__file__).resolve().parents[2]
        path_obj = Path(path)
        self.path = path_obj if path_obj.is_absolute() else base_dir / path_obj

    def load(self) -> dict[str, object]:
        if not self.path.exists():
            return dict(DEFAULT_SETTINGS)
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except Exception:
            return dict(DEFAULT_SETTINGS)
        merged = dict(DEFAULT_SETTINGS)
        merged.update(data)
        return merged

    def save(self, settings: dict[str, object]) -> dict[str, object]:
        merged = dict(DEFAULT_SETTINGS)
        merged.update(settings)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(merged, indent=2), encoding="utf-8")
        return merged

    def reset(self) -> dict[str, object]:
        return self.save(dict(DEFAULT_SETTINGS))
