import json
from pathlib import Path

LANE_MAP = {0: "left", 1: "down", 2: "up", 3: "right"}


def _safe_float(value, default=0.0):
    try:
        if value is None or isinstance(value, bool):
            return float(default)
        return float(value)
    except (TypeError, ValueError):
        return float(default)


def _safe_int(value, default=-1):
    try:
        if value is None or isinstance(value, bool):
            return int(default)
        return int(float(value))
    except (TypeError, ValueError):
        return int(default)


def _read_json(path: Path):
    last_err = None
    for enc in ("utf-8-sig", "utf-8", "gbk", "latin-1"):
        try:
            with open(path, "r", encoding=enc, errors="ignore") as f:
                return json.load(f)
        except Exception as e:
            last_err = e
            continue
    raise last_err


def _iter_section_notes(data):
    song = data.get("song", data) if isinstance(data, dict) else {}
    sections = song.get("notes", [])
    if not isinstance(sections, list):
        return

    for sec in sections:
        if not isinstance(sec, dict):
            continue
        must_hit = bool(sec.get("mustHitSection", True))
        section_notes = sec.get("sectionNotes", [])
        if not isinstance(section_notes, list):
            continue

        for item in section_notes:
            if not isinstance(item, (list, tuple)) or len(item) < 2:
                continue
            yield must_hit, item


def _detect_dual_lane(song: dict) -> bool:
    """检测 Sabotage 这类双轨模组谱面。"""
    try:
        lanes = _safe_int(song.get("lanes", 1), 1)
    except Exception:
        lanes = 1
    if lanes >= 2:
        return True

    skins = song.get("arrowSkins")
    if isinstance(skins, list) and len(skins) >= 2:
        return True

    fmt = str(song.get("format", "")).lower()
    if fmt == "nmv2":
        return True

    return False


def load_chart(path: str, invert_side: bool = False):
    p = Path(path)
    data = _read_json(p)

    song = data.get("song", data) if isinstance(data, dict) else {}
    song_name = str(song.get("song") or p.stem)

    bpm = _safe_float(song.get("bpm", 150.0), 150.0)
    if bpm <= 0:
        bpm = 150.0

    speed = _safe_float(song.get("speed", 2.0), 2.0)
    if speed <= 0:
        speed = 2.0

    dual_lane = _detect_dual_lane(song)

    player_notes = []
    total_notes = 0
    opponent_filtered = 0

    for must_hit, item in _iter_section_notes(data):
        t = _safe_float(item[0], None)
        if t is None or t < 0:
            continue

        nd = _safe_int(item[1], -1)
        if nd < 0:
            continue

        sustain = _safe_float(item[2], 0.0) if len(item) > 2 else 0.0
        if sustain < 0:
            sustain = 0.0

        total_notes += 1
        is_high = nd >= 4

        if dual_lane:
            # 双轨模组（Sabotage）：0-3 永远是玩家，4-7 永远是人机
            # mustHitSection 只切镜头，不翻转轨道
            is_player = not is_high
        else:
            # 标准单轨 FNF：mustHitSection 与 noteData>=4 异或
            is_player = bool(must_hit) ^ is_high

        if not dual_lane and invert_side:
            is_player = not is_player

        if not is_player:
            opponent_filtered += 1
            continue

        lane = LANE_MAP.get(nd % 4)
        if not lane:
            continue

        player_notes.append({
            "strumTime": t,
            "lane": lane,
            "sustain": sustain,
            "noteData": nd,
            "mustHitSection": must_hit,
        })

    player_notes.sort(key=lambda n: n["strumTime"])

    if player_notes:
        first_ms = player_notes[0]["strumTime"]
        last_end = max(n["strumTime"] + n["sustain"] for n in player_notes)
    else:
        first_ms = 0.0
        last_end = 0.0

    return {
        "path": str(p),
        "song_name": song_name,
        "bpm": bpm,
        "speed": speed,
        "notes": player_notes,
        "note_count": len(player_notes),
        "total_notes": total_notes,
        "opponent_filtered": opponent_filtered,
        "duration_ms": last_end,
        "first_note_ms": first_ms,
        "invert_side": invert_side,
        "dual_lane": dual_lane,
    }


def scan_charts(game_dir: str, keyword: str = "", invert_side: bool = False):
    root = Path(game_dir)
    if not root.exists():
        return []

    search_roots = []
    for sub in ("mods", "assets/data", "data"):
        p = root / sub
        if p.exists():
            search_roots.append(p)
    if not search_roots:
        search_roots = [root]

    kw = keyword.strip().lower()
    files = []
    seen = set()

    for sr in search_roots:
        try:
            for f in sr.rglob("*.json"):
                if f in seen:
                    continue
                seen.add(f)
                try:
                    if f.stat().st_size < 120:
                        continue
                except Exception:
                    continue
                if kw and kw not in str(f).lower():
                    continue
                files.append(f)
        except Exception:
            continue

    if kw and not files:
        for sr in search_roots:
            try:
                for f in sr.rglob("*.json"):
                    if f in seen:
                        continue
                    try:
                        if f.stat().st_size < 120:
                            continue
                    except Exception:
                        continue
                    seen.add(f)
                    files.append(f)
            except Exception:
                continue

    results = []
    for f in files[:150]:
        try:
            info = load_chart(str(f), invert_side=invert_side)
        except Exception:
            continue

        if not info or info["note_count"] <= 0:
            continue

        if kw:
            if kw not in info["song_name"].lower() and kw not in info["path"].lower():
                continue

        results.append({
            "path": info["path"],
            "song_name": info["song_name"],
            "bpm": info["bpm"],
            "speed": info["speed"],
            "note_count": info["note_count"],
            "total_notes": info["total_notes"],
            "opponent_filtered": info["opponent_filtered"],
            "duration_ms": info["duration_ms"],
            "first_note_ms": info["first_note_ms"],
            "difficulty": Path(info["path"]).stem,
            "dual_lane": info.get("dual_lane", False),
        })

    results.sort(key=lambda x: (x["song_name"].lower(), x["path"].lower()))
    return results