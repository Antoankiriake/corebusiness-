# Core Business Game

A turn-based duel game with a character catalog based on Genshin Impact data (API: https://genshin.jmp.blue).
It has a graphical interface (tkinter) and a text interface (CLI).

## Features

- Character catalog: scrollable cards with portrait, name, vision, weapon and rarity
- Character data is parsed from the API's JSON and cached locally (`cache/catalog.json`)
- Portraits are downloaded once and stored in `cache/images/` (fewer requests to the server)
- If the API is unreachable, the cached catalog is used; if nothing is cached, a small built-in list is used
- Create your own character through a dialog (saved in `saves/custom_characters.json`)
- Step-by-step game: attack, heal, ability, with a turn history
- Save the game and continue from the last save (`saves/last_save.json`)

## Run the release (no Python needed)

1. Download `CoreBusinessGame.exe` from the **Releases** page of this repository.
2. Put it in any folder and double-click it.
3. The folders `saves/` and `cache/` are created next to the exe.

An internet connection is needed on first launch to download characters and portraits.
If Windows SmartScreen warns about an unknown app, choose **More info -> Run anyway** (the exe is not code-signed).

## Run from source

Requires Python 3.10+.

```bash
pip install -r requirements.txt
python main.py          # graphical interface
python main.py --cli    # text interface
```

## Build the exe

```bash
pip install pyinstaller pillow
python -m PyInstaller --onefile --windowed --clean --name CoreBusinessGame main.py
```

The result is `dist/CoreBusinessGame.exe`.

## How to play

1. Open the **Game** tab, choose your character and an enemy, press **Start game**.
2. Each button press is one round: you act first, then the enemy acts.
3. Press **Save** at any time; **Continue last save** restores the game and its history.
4. The game ends when one character reaches 0 HP or after 10 turns (more HP wins).

## Project structure

| File | Layer | Purpose |
| --- | --- | --- |
| `corebusiness_logic.py` | CORE | Game rules, characters, damage, turns, history, (de)serialization |
| `data.py` | DATA | API client and parser, image cache, save/load |
| `cli.py` | CLI | Text menu |
| `gui.py` | GUI | tkinter window: catalog cards and game console |
| `main.py` | entry | Starts the GUI, or the CLI with `--cli` |

See `DESIGN.md` for the design document, including the game mechanics and formulas.
