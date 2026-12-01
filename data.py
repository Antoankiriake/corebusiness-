import json
import os
import sys
import urllib.request

from corebusiness_logic import Character, Game

BASES = ["https://genshin.jmp.blue", "https://api.genshin.dev"]
BASE = BASES[0]

# Used only if every API server is unreachable and nothing is cached yet.
FALLBACK = [
    ("amber", "Amber", "Pyro", "Bow", "Mondstadt", 4),
    ("kaeya", "Kaeya", "Cryo", "Sword", "Mondstadt", 4),
    ("lisa", "Lisa", "Electro", "Catalyst", "Mondstadt", 4),
    ("diluc", "Diluc", "Pyro", "Claymore", "Mondstadt", 5),
    ("jean", "Jean", "Anemo", "Sword", "Mondstadt", 5),
    ("venti", "Venti", "Anemo", "Bow", "Mondstadt", 5),
    ("xiangling", "Xiangling", "Pyro", "Polearm", "Liyue", 4),
    ("zhongli", "Zhongli", "Geo", "Polearm", "Liyue", 5),
    ("hu-tao", "Hu Tao", "Pyro", "Polearm", "Liyue", 5),
    ("raiden-shogun", "Raiden Shogun", "Electro", "Polearm", "Inazuma", 5),
    ("nahida", "Nahida", "Dendro", "Catalyst", "Sumeru", 5),
    ("furina", "Furina", "Hydro", "Sword", "Fontaine", 5),
]
_image_failures = 0


def app_dir() -> str:
    # Next to the .exe when built, next to this file otherwise
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


SAVE_DIR = os.path.join(app_dir(), "saves")
CACHE_DIR = os.path.join(app_dir(), "cache")
IMG_DIR = os.path.join(CACHE_DIR, "images")
CATALOG_FILE = os.path.join(CACHE_DIR, "catalog.json")
os.makedirs(SAVE_DIR, exist_ok=True)
os.makedirs(IMG_DIR, exist_ok=True)


def _get(path: str) -> bytes:
    """Tries each API server in turn. `path` starts with '/'."""
    last = None
    for base in BASES:
        try:
            req = urllib.request.Request(base + path, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=8) as r:
                return r.read()
        except Exception as ex:
            last = ex
    raise last


# ---------- API parsing ----------
def parse_character(key: str, raw: dict) -> dict:
    """Raw API JSON -> clean dict that the GUI/CLI can use."""
    return {
        "key": key,
        "name": raw.get("name", key),
        "vision": raw.get("vision", "?"),
        "weapon": raw.get("weapon", "?"),
        "nation": raw.get("nation", "?"),
        "rarity": raw.get("rarity", 3),
        "description": raw.get("description", ""),
        "image_url": f"{BASE}/characters/{key}/card",
    }


def _read_catalog_file() -> list[dict] | None:
    if os.path.exists(CATALOG_FILE):
        with open(CATALOG_FILE, encoding="utf-8") as f:
            return json.load(f)
    return None


def load_catalog(force_refresh: bool = False) -> list[dict]:
    """Returns the character list. Uses the local cache unless a refresh is forced."""
    if not force_refresh:
        cached = _read_catalog_file()
        if cached:
            return cached
    try:
        keys = json.loads(_get("/characters"))
        result = []
        for key in keys:
            try:
                raw = json.loads(_get(f"/characters/{key}"))
                result.append(parse_character(key, raw))
            except Exception:
                continue  # skip one broken character, keep the rest
        if not result:
            raise RuntimeError("API returned no characters")
        with open(CATALOG_FILE, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        return result
    except Exception:
        cached = _read_catalog_file()  # offline: fall back to the cache
        if cached:
            return cached
        # nothing cached and API down: built-in list (not saved, so a later refresh still works)
        return [
            {"key": k, "name": n, "vision": v, "weapon": w, "nation": na, "rarity": r,
             "description": "(built-in data: API was unreachable)",
             "image_url": f"{BASE}/characters/{k}/card"}
            for k, n, v, w, na, r in FALLBACK
        ]


# ---------- image cache ----------
def get_image(key: str) -> str | None:
    """Returns the local image path. Downloads only if it is not cached yet."""
    global _image_failures
    path = os.path.join(IMG_DIR, f"{key}.png")
    if os.path.exists(path):
        return path
    if _image_failures >= 2:  # server is clearly down: stop waiting this session
        return None
    try:
        content = _get(f"/characters/{key}/card")
        with open(path, "wb") as f:
            f.write(content)
        _image_failures = 0
        return path
    except Exception:
        _image_failures += 1
        return None


# ---------- saves ----------
def save_game(game: Game) -> None:
    with open(os.path.join(SAVE_DIR, "last_save.json"), "w", encoding="utf-8") as f:
        json.dump(game.to_dict(), f, indent=2)


def load_game() -> Game | None:
    path = os.path.join(SAVE_DIR, "last_save.json")
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        return Game.from_dict(json.load(f))


def save_custom(chars: list[Character]) -> None:
    with open(os.path.join(SAVE_DIR, "custom_characters.json"), "w", encoding="utf-8") as f:
        json.dump([c.to_dict() for c in chars], f, indent=2)


def load_custom() -> list[Character]:
    path = os.path.join(SAVE_DIR, "custom_characters.json")
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [Character.from_dict(d) for d in json.load(f)]
