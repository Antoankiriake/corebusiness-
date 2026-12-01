import data
from corebusiness_logic import ActionId, Ability, Character, Game, GameConfig, character_from_info


def get_pool() -> dict[str, Character]:
    pool = {c["name"]: character_from_info(c) for c in data.load_catalog()}
    for ch in data.load_custom():
        pool[ch.name] = ch
    return pool


def list_characters(refresh: bool = False) -> None:
    try:
        for i, c in enumerate(data.load_catalog(refresh), 1):
            print(f'{i}. {c["name"]} ({c["vision"]}, {c["weapon"]}, {c["rarity"]}*)')
    except Exception as ex:
        print("Could not load characters:", ex)


def show_info() -> None:
    name = input("Character name: ").strip().lower()
    for c in data.load_catalog():
        if c["name"].lower() == name:
            print(f'{c["name"]} | {c["vision"]} | {c["weapon"]} | {c["nation"]} | {c["rarity"]}*')
            print(c["description"])
            print("Image file:", data.get_image(c["key"]))
            print("Image link:", c["image_url"])
            return
    print("Not found.")


def create_character() -> None:
    name = input("Name: ").strip()
    if not name:
        print("Name is required.")
        return
    try:
        hp = float(input("Health: "))
        dmg = float(input("Damage: "))
        res = float(input("Magic resistance (0 to 0.9): "))
    except ValueError:
        print("Please enter numbers.")
        return
    ch = Character(name=name, health=hp, damage=dmg, magic_res=res, bonus_prof=1.2)
    ch.profile.add_ability(Ability(name="Special", dmg_flat=dmg * 1.5))
    chars = data.load_custom()
    chars.append(ch)
    data.save_custom(chars)
    print("Saved.")


def play(game: Game) -> None:
    p, e = game.config.characters
    while game.is_running:
        print(f"\n{p.name}: {p.health:.0f}/{p.max_health:.0f} HP | {e.name}: {e.health:.0f}/{e.max_health:.0f} HP")
        cmd = input("attack / heal / ability / save / quit > ").strip().lower()
        if cmd in ("attack", "heal", "ability"):
            print("\n".join(game.play_round(ActionId(cmd))))
        elif cmd == "save":
            data.save_game(game)
            print("Saved.")
        elif cmd == "quit":
            data.save_game(game)
            print("Progress saved. Bye.")
            return
    data.save_game(game)


def new_game() -> None:
    try:
        pool = get_pool()
    except Exception as ex:
        print("Could not load characters:", ex)
        return
    names = list(pool)
    for i, n in enumerate(names, 1):
        print(i, n)
    try:
        a = int(input("Your character #: ")) - 1
        b = int(input("Enemy #: ")) - 1
        if a < 0 or b < 0:
            raise IndexError
        p = Character.from_dict(pool[names[a]].to_dict())  # copy
        e = Character.from_dict(pool[names[b]].to_dict())
    except (ValueError, IndexError):
        print("Invalid choice.")
        return
    game = Game()
    game.start_game(GameConfig([p, e], max_turns=10))
    play(game)


def continue_game() -> None:
    game = data.load_game()
    if not game:
        print("No save found.")
    elif not game.is_running:
        print("The last game is already finished.")
    else:
        print("\n".join(game.history[-6:]))
        play(game)


def run() -> None:
    while True:
        print("\n1 List characters  2 Refresh from API  3 Character info  4 Create character")
        print("5 New game  6 Continue last save  7 Exit")
        c = input("> ").strip()
        if c == "1":
            list_characters()
        elif c == "2":
            list_characters(True)
        elif c == "3":
            show_info()
        elif c == "4":
            create_character()
        elif c == "5":
            new_game()
        elif c == "6":
            continue_game()
        elif c == "7":
            break
