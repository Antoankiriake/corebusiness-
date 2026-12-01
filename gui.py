import threading
import tkinter as tk
from tkinter import ttk, scrolledtext, simpledialog, messagebox

from PIL import Image, ImageTk

import data
from corebusiness_logic import ActionId, Ability, Character, Game, GameConfig, character_from_info


class App:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        root.title("Core Business Game")
        root.geometry("820x620")
        self.game: Game | None = None
        self.pool: dict[str, Character] = {}
        self.photos = []  # keep references, otherwise images disappear

        tabs = ttk.Notebook(root)
        tabs.pack(fill="both", expand=True)
        self.cat_tab = ttk.Frame(tabs)
        self.game_tab = ttk.Frame(tabs)
        tabs.add(self.cat_tab, text="Catalog")
        tabs.add(self.game_tab, text="Game")
        self.build_catalog()
        self.build_game()
        self.reload_custom()
        self.refresh(False)

    # ---------- catalog ----------
    def build_catalog(self) -> None:
        top = ttk.Frame(self.cat_tab)
        top.pack(fill="x")
        ttk.Button(top, text="Refresh from API", command=lambda: self.refresh(True)).pack(side="left", padx=5, pady=5)
        ttk.Button(top, text="New character", command=self.create_character).pack(side="left", padx=5)
        self.status = ttk.Label(top, text="")
        self.status.pack(side="left", padx=10)

        body = ttk.Frame(self.cat_tab)
        body.pack(fill="both", expand=True)
        canvas = tk.Canvas(body)
        sb = ttk.Scrollbar(body, command=canvas.yview)
        canvas.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        self.list_frame = ttk.Frame(canvas)
        canvas.create_window((0, 0), window=self.list_frame, anchor="nw")
        self.list_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind_all("<MouseWheel>", lambda e: canvas.yview_scroll(int(-e.delta / 120), "units"))

    def refresh(self, force: bool) -> None:
        self.status.config(text="Loading... (first time can take a few minutes)")

        def work() -> None:
            try:
                chars = data.load_catalog(force)
                for c in chars:
                    c["image"] = data.get_image(c["key"])
            except Exception as ex:
                msg = str(ex)
                self.root.after(0, lambda: self.status.config(text=f"Error: {msg}"))
                return
            self.root.after(0, lambda: self.show_cards(chars))

        threading.Thread(target=work, daemon=True).start()

    def show_cards(self, chars: list[dict]) -> None:
        for w in self.list_frame.winfo_children():
            w.destroy()
        self.photos.clear()
        self.pool = {}
        for c in chars:
            card = ttk.Frame(self.list_frame, relief="ridge", padding=5)
            card.pack(fill="x", padx=5, pady=3)
            if c.get("image"):
                try:
                    img = Image.open(c["image"]).convert("RGBA")
                    img.thumbnail((90, 90))
                    ph = ImageTk.PhotoImage(img)
                    self.photos.append(ph)
                    ttk.Label(card, image=ph).pack(side="left")
                except Exception:
                    pass
            text = f'{c["name"]}\n{c["vision"]} | {c["weapon"]} | {c["rarity"]}*'
            ttk.Label(card, text=text, justify="left").pack(side="left", padx=10)
            self.pool[c["name"]] = character_from_info(c)
        self.reload_custom()
        self.status.config(text=f"{len(chars)} characters")

    def reload_custom(self) -> None:
        for ch in data.load_custom():
            self.pool[ch.name] = ch
        names = list(self.pool)
        self.combo_p["values"] = names
        self.combo_e["values"] = names

    def create_character(self) -> None:
        name = simpledialog.askstring("New character", "Name:")
        if not name:
            return
        hp = simpledialog.askfloat("New character", "Health:", minvalue=1)
        dmg = simpledialog.askfloat("New character", "Damage:", minvalue=1)
        res = simpledialog.askfloat("New character", "Magic resistance (0-0.9):", minvalue=0, maxvalue=0.9)
        if None in (hp, dmg, res):
            return
        ch = Character(name=name, health=hp, damage=dmg, magic_res=res, bonus_prof=1.2)
        ch.profile.add_ability(Ability(name="Special", dmg_flat=dmg * 1.5))
        chars = data.load_custom()
        chars.append(ch)
        data.save_custom(chars)
        self.reload_custom()
        messagebox.showinfo("Saved", f"{name} created. You can pick it in the Game tab.")

    # ---------- game ----------
    def build_game(self) -> None:
        f = self.game_tab
        row = ttk.Frame(f)
        row.pack(fill="x", pady=5)
        ttk.Label(row, text="You:").pack(side="left", padx=5)
        self.combo_p = ttk.Combobox(row, state="readonly", width=18)
        self.combo_p.pack(side="left")
        ttk.Label(row, text="Enemy:").pack(side="left", padx=5)
        self.combo_e = ttk.Combobox(row, state="readonly", width=18)
        self.combo_e.pack(side="left")
        ttk.Button(row, text="Start game", command=self.start).pack(side="left", padx=8)

        row2 = ttk.Frame(f)
        row2.pack(fill="x", pady=5)
        for text, act in (("Attack", ActionId.ATTACK), ("Heal", ActionId.HEAL), ("Ability", ActionId.ABILITY)):
            ttk.Button(row2, text=text, command=lambda a=act: self.act(a)).pack(side="left", padx=5)
        ttk.Button(row2, text="Save", command=self.save).pack(side="left", padx=(30, 5))
        ttk.Button(row2, text="Continue last save", command=self.load).pack(side="left", padx=5)

        self.hp_label = ttk.Label(f, text="")
        self.hp_label.pack(anchor="w", padx=5)
        self.log = scrolledtext.ScrolledText(f, state="disabled", height=20)
        self.log.pack(fill="both", expand=True, padx=5, pady=5)

    def clear_log(self) -> None:
        self.log.config(state="normal")
        self.log.delete("1.0", "end")
        self.log.config(state="disabled")

    def say(self, lines) -> None:
        self.log.config(state="normal")
        for ln in lines:
            self.log.insert("end", ln + "\n")
        self.log.see("end")
        self.log.config(state="disabled")

    def update_hp(self) -> None:
        if self.game:
            p, e = self.game.config.characters
            self.hp_label.config(
                text=f"{p.name}: {p.health:.0f}/{p.max_health:.0f} HP    |    {e.name}: {e.health:.0f}/{e.max_health:.0f} HP"
            )

    def start(self) -> None:
        a, b = self.combo_p.get(), self.combo_e.get()
        if not a or not b:
            messagebox.showwarning("Pick characters", "Choose both characters first.")
            return
        p = Character.from_dict(self.pool[a].to_dict())
        e = Character.from_dict(self.pool[b].to_dict())
        self.game = Game()
        self.game.start_game(GameConfig([p, e], max_turns=10))
        self.clear_log()
        self.say([f"Game started: {a} vs {b}"])
        self.update_hp()

    def act(self, action: ActionId) -> None:
        if not self.game or not self.game.is_running:
            messagebox.showinfo("No game", "Start a game or continue a save first.")
            return
        self.say(self.game.play_round(action))
        self.update_hp()
        if not self.game.is_running:
            data.save_game(self.game)

    def save(self) -> None:
        if self.game:
            data.save_game(self.game)
            self.say(["[Game saved]"])
        else:
            messagebox.showinfo("No game", "There is no game to save.")

    def load(self) -> None:
        game = data.load_game()
        if not game:
            messagebox.showinfo("No save", "No saved game found.")
            return
        self.game = game
        self.clear_log()
        self.say(["[Save loaded]"] + game.history)
        self.update_hp()
