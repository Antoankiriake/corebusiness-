# Design Document: Core Business Game

## 1. Overview

Core Business Game is a small turn-based duel game with a catalog of Genshin Impact characters.
The user can browse characters (with portraits), create their own character, start a 1v1 duel against
another character, save the game, and continue it later.

Goals:
- Keep game rules independent from input/output (CORE layer).
- Load and cache external data so the app works with fewer server requests and survives API outages.
- Provide both a graphical interface (GUI) and a text interface (CLI) on top of the same logic.
- Ship a ready-to-use Windows executable.

## 2. Architecture

```
        +---------+      +---------+
        |   GUI   |      |   CLI   |      presentation
        | gui.py  |      | cli.py  |
        +----+----+      +----+----+
             |                |
             +--------+-------+
                      |
          +-----------+-----------+
          |                       |
   +------v------+        +-------v-------+
   |    CORE     |<-------|     DATA      |
   | corebusiness|        |    data.py    |
   | _logic.py   |        | API, cache,   |
   | rules, state|        | save / load   |
   +-------------+        +-------+-------+
                                  |
                      genshin.jmp.blue API, local files
```

- **CORE** (`corebusiness_logic.py`): rules, state and domain logic. It does no file, network or console I/O.
  Classes: `Character`, `CharacterProfile`, `Item`, `Ability`, `Game`, `Turn`, `GameConfig`.
- **DATA** (`data.py`): API requests, JSON parsing, image cache, save/load of the game and custom characters.
- **CLI** (`cli.py`) and **GUI** (`gui.py`): user interfaces. They call CORE for game logic and DATA for persistence.
- **Entry point** (`main.py`): starts the GUI; `--cli` starts the text interface.

Design patterns:
- **Strategy**: `DamageCalculator` / `StandardDamageCalculator` encapsulates magic damage, so the rule can be replaced without changing `Character`.
- **Action dispatch**: `Turn.act` routes `ActionId.ATTACK`, `HEAL` and `ABILITY` to the right behavior.
- **Repository interface**: `GameConfigRepository` is the contract between CORE and DATA.

## 3. Game Mechanics and Math

### 3.1 Character stats

| Stat | Meaning |
| --- | --- |
| `health` / `max_health` | Current and maximum hit points. A character is alive while `health > 0`. |
| `damage` | Damage dealt by a basic attack. |
| `magic_res` | Magic resistance of the target (reduces ability damage). |
| `bonus_prof` | Proficiency multiplier for abilities. |
| `debuffs` | List of values that reduce the proficiency multiplier. Empty by default. |
| `profile.items` | Items with `bonus_flat` and `res_pen`. |
| `profile.abilities` | Abilities with `dmg_flat`, `bonus_flat`, `res_pen`. |

### 3.2 Stats from API data

A catalog character is converted to game stats from its rarity `r` (rarity is taken from the API):

```
health     = 100 + 20 * r
damage     = 10 + 3 * r
magic_res  = 0.05 * r
bonus_prof = 1.0 + 0.1 * r
ability    = "<Vision> Burst": dmg_flat = 15 + 5 * r, bonus_flat = r, res_pen = 0.05
```

Example: a 5-star character gets 200 HP, 25 damage, 0.25 magic resistance, proficiency 1.5.

Custom characters are created from a dialog: the user enters name, health, damage and magic resistance.
They get `bonus_prof = 1.2` and one ability "Special" with `dmg_flat = 1.5 * damage`.

### 3.3 Actions

- **Attack**: the target loses `damage` HP (HP never goes below 0).
- **Heal**: the actor restores 15 HP to itself, capped at `max_health`.
- **Ability**: magic damage, calculated as below.

### 3.4 Ability damage formula

```
dmg_ability = sum(debuffs)
bonus_flat  = ability.bonus_flat + sum(item.bonus_flat for items)
res_pen     = ability.res_pen    + sum(item.res_pen    for items)

damage = max(0, (dmg_flat * max(0, 1 - target_res + res_pen) + bonus_flat)
                 * max(0, bonus_prof - dmg_ability))
```

Example (default Hero, Fireball vs Enemy with `magic_res = 0.2`):
`dmg_flat = 25`, `bonus_flat = 5 + 5 = 10`, `res_pen = 0.1 + 0.1 = 0.2`, `bonus_prof = 1.5`
-> `(25 * (1 - 0.2 + 0.2) + 10) * 1.5 = 52.5`.

### 3.5 Turn order and enemy behavior

One round is one step in the game:
1. The turn counter increases and `--- Turn N ---` is written to the history.
2. The player (first character) performs the chosen action.
3. If the enemy (second character) is still alive, it acts: it chooses randomly between attack and ability
   (only attack if it has no abilities). The enemy never heals.
4. The game-over check runs.

### 3.6 End of the game

The game ends when:
- one character has 0 HP: the other one wins; or
- the turn limit (10) is reached: the character with more HP wins; equal HP is a draw.

### 3.7 History

Every action is appended to `Game.history` as a text line, including `GAME OVER. Winner: ...`.
The history is shown in the GUI log and is stored in the save file.

## 4. Data Formats

### 4.1 API

Base URL: `https://genshin.jmp.blue` (a second address, `https://api.genshin.dev`, is tried if the first fails).

- `GET /characters` -> list of character keys, for example `["amber", "kaeya", ...]`
- `GET /characters/{key}` -> JSON with the fields `name`, `vision`, `weapon`, `nation`, `rarity`, `description`, ...
- `GET /characters/{key}/card` -> portrait image

### 4.2 Parsed character (used by GUI and CLI)

```json
{
  "key": "amber",
  "name": "Amber",
  "vision": "Pyro",
  "weapon": "Bow",
  "nation": "Mondstadt",
  "rarity": 4,
  "description": "...",
  "image_url": "https://genshin.jmp.blue/characters/amber/card"
}
```

Missing fields get defaults (`"?"`, rarity 3), so one incomplete record does not break the catalog.

### 4.3 Save file `saves/last_save.json`

```json
{
  "characters": [ { "name": "...", "health": 80.0, "max_health": 100.0, "damage": 20.0,
                    "magic_res": 0.1, "bonus_prof": 1.5, "debuffs": [],
                    "profile": { "items": [], "abilities": [ ... ] } }, { ... } ],
  "max_turns": 10,
  "turn_number": 3,
  "is_running": true,
  "history": ["--- Turn 1 ---", "..."]
}
```

Custom characters are stored as a list of the same character objects in `saves/custom_characters.json`.

## 5. Persistence and Caching

| What | Where |
| --- | --- |
| Catalog (parsed JSON) | `cache/catalog.json` |
| Portraits | `cache/images/<key>.png` |
| Last game | `saves/last_save.json` |
| Custom characters | `saves/custom_characters.json` |

- Portraits: a file is downloaded only if it is not already in `cache/images/`. After that it is read from disk.
- Catalog: the local file is used on start. **Refresh from API** downloads it again.
- If the API fails, the cached catalog is used. If there is no cache, a small built-in list of 12 characters is used
  (it is not saved, so a later refresh still loads the real data).
- If the server fails repeatedly, portrait downloads are skipped for the rest of the session to avoid long waits.
- A finished game is saved automatically. On quit, the CLI saves the game.
- All folders are created next to the executable (or next to the scripts when run from source).

## 6. User Interface

### GUI (tkinter)

- **Catalog tab**: scrollable list of cards. Each card shows the portrait, name, vision, weapon and rarity.
  Buttons: *Refresh from API*, *New character* (dialog for name, health, damage, resistance).
  Network work runs in a background thread so the window does not freeze.
- **Game tab**: dropdowns to choose both characters, *Start game*, action buttons *Attack*, *Heal*, *Ability*,
  *Save*, *Continue last save*. A text field works as the game console and shows the history; a label shows HP.

![Catalog tab](screenshots/catalog.png)
![Game tab](screenshots/game.png)

### CLI

```
1 List characters  2 Refresh from API  3 Character info  4 Create character
5 New game  6 Continue last save  7 Exit
```

Info shows the character data, the local image file path and the image link.
During a game the commands are `attack`, `heal`, `ability`, `save`, `quit`.

## 7. Build and Deployment

- Python 3.10+, dependency: Pillow (images in the GUI). The built exe needs no Python.
- Build: `python -m PyInstaller --onefile --windowed --clean --name CoreBusinessGame main.py`
- Result: `dist/CoreBusinessGame.exe`, published as an asset of a GitHub Release.
- The exe stores `saves/` and `cache/` next to itself.

## 8. Known Limitations

- Only 1v1 duels; the second character is controlled by a simple random AI.
- Stat mapping from the API is a simplified formula based on rarity, not real game stats.
- Debuffs exist in the formula but no action applies them yet. Items are used by the default Hero character only.
- Portraits and the full catalog need the API; while it is unreachable only cached data or the built-in list is available.
- The exe is not code-signed, so Windows SmartScreen may show a warning.
