import random
from abc import ABC, abstractmethod
from dataclasses import dataclass, field, asdict
from enum import Enum


class ActionId(str, Enum):
    ATTACK = "attack"
    HEAL = "heal"
    ABILITY = "ability"


@dataclass
class Item:
    name: str
    bonus_flat: float = 0.0
    res_pen: float = 0.0


@dataclass
class Ability:
    name: str
    dmg_flat: float
    bonus_flat: float = 0.0
    res_pen: float = 0.0


@dataclass
class CharacterProfile:
    items: list[Item] = field(default_factory=list)
    abilities: list[Ability] = field(default_factory=list)

    def add_item(self, item: Item) -> None:
        self.items.append(item)

    def add_ability(self, ability: Ability) -> None:
        self.abilities.append(ability)


class DamageCalculator(ABC):
    @abstractmethod
    def calculate_magic_damage(
        self,
        ability: Ability,
        target_res: float,
        bonus_prof: float,
        debuffs: list[float],
    ) -> float:
        pass


class StandardDamageCalculator(DamageCalculator):
    def calculate_magic_damage(
        self,
        ability: Ability,
        target_res: float,
        bonus_prof: float,
        debuffs: list[float],
    ) -> float:
        dmg_ability = sum(debuffs)
        res_factor = max(0.0, 1.0 - target_res + ability.res_pen)
        prof_factor = max(0.0, bonus_prof - dmg_ability)
        raw_damage = (ability.dmg_flat * res_factor + ability.bonus_flat) * prof_factor
        return max(0.0, raw_damage)


@dataclass
class Character:
    name: str
    health: float
    damage: float
    magic_res: float = 0.0
    bonus_prof: float = 0.0
    debuffs: list[float] = field(default_factory=list)
    profile: CharacterProfile = field(default_factory=CharacterProfile)
    max_health: float = 0.0

    def __post_init__(self) -> None:
        if self.max_health <= 0:
            self.max_health = self.health

    def check_status(self) -> str:
        return "ALIVE" if self.health > 0 else "DEFEATED"

    def is_alive(self) -> bool:
        return self.health > 0

    def receive_damage(self, amount: float) -> None:
        self.health = max(0.0, self.health - max(0.0, amount))

    def attack(self, target: "Character") -> float:
        if not self.is_alive() or not target.is_alive():
            return 0.0
        target.receive_damage(self.damage)
        return self.damage

    def heal(self, target: "Character", amount: float = 15.0) -> float:
        if not self.is_alive() or not target.is_alive():
            return 0.0
        before = target.health
        target.health = min(target.max_health, target.health + max(0.0, amount))
        return target.health - before

    def action(self, action_id: int, target: "Character", calculator: DamageCalculator) -> float:
        if not self.is_alive() or not target.is_alive():
            return 0.0
        if action_id < 0 or action_id >= len(self.profile.abilities):
            raise ValueError("Invalid ability index")
        ability = self.profile.abilities[action_id]
        effective = Ability(
            name=ability.name,
            dmg_flat=ability.dmg_flat,
            bonus_flat=ability.bonus_flat + sum(i.bonus_flat for i in self.profile.items),
            res_pen=ability.res_pen + sum(i.res_pen for i in self.profile.items),
        )
        dmg = calculator.calculate_magic_damage(effective, target.magic_res, self.bonus_prof, self.debuffs)
        target.receive_damage(dmg)
        return dmg

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "Character":
        p = d.get("profile", {})
        profile = CharacterProfile(
            items=[Item(**i) for i in p.get("items", [])],
            abilities=[Ability(**a) for a in p.get("abilities", [])],
        )
        return cls(
            name=d["name"], health=d["health"], damage=d["damage"],
            magic_res=d.get("magic_res", 0.0), bonus_prof=d.get("bonus_prof", 0.0),
            debuffs=list(d.get("debuffs", [])), profile=profile,
            max_health=d.get("max_health", 0.0),
        )


def character_from_info(info: dict) -> Character:
    """Turns parsed API data into game stats (documented in DESIGN.md)."""
    try:
        r = int(info.get("rarity", 3))
    except (TypeError, ValueError):
        r = 3
    c = Character(
        name=info["name"],
        health=100 + r * 20,
        damage=10 + r * 3,
        magic_res=0.05 * r,
        bonus_prof=1.0 + 0.1 * r,
    )
    c.profile.add_ability(Ability(
        name=f'{info.get("vision", "Elemental")} Burst',
        dmg_flat=15 + r * 5, bonus_flat=r, res_pen=0.05,
    ))
    return c


@dataclass
class GameConfig:
    characters: list[Character]
    max_turns: int = 10


class GameConfigRepository(ABC):
    @abstractmethod
    def load_config(self) -> GameConfig:
        pass


class Turn:
    def __init__(self, calculator: DamageCalculator) -> None:
        self.calculator = calculator
        self.turn_number = 0

    def begin_turn(self) -> int:
        self.turn_number += 1
        return self.turn_number

    def act(self, action_id: ActionId, actor: Character, target: Character, ability_index: int = 0) -> str:
        if not actor.is_alive():
            return f"{actor.name} cannot act (status: {actor.check_status()})."

        if action_id == ActionId.ATTACK:
            dealt = actor.attack(target)
            return f"{actor.name} attacks {target.name} for {dealt:.1f} damage (target HP: {target.health:.1f})."

        if action_id == ActionId.HEAL:
            healed = actor.heal(target)
            return f"{actor.name} heals {target.name} for {healed:.1f} HP (target HP: {target.health:.1f})."

        if action_id == ActionId.ABILITY:
            if not actor.profile.abilities:
                return f"{actor.name} has no abilities."
            dmg = actor.action(ability_index, target, self.calculator)
            name = actor.profile.abilities[ability_index].name
            return f"{actor.name} uses {name} on {target.name} for {dmg:.1f} damage (target HP: {target.health:.1f})."

        raise ValueError(f"Unknown action: {action_id}")


class Game:
    def __init__(self, calculator: DamageCalculator | None = None) -> None:
        self.calculator = calculator or StandardDamageCalculator()
        self.config: GameConfig | None = None
        self.turn = Turn(self.calculator)
        self.is_running = False
        self.history: list[str] = []

    def setup_game(self) -> GameConfig:
        c1 = Character(name="Hero", health=100.0, damage=20.0, magic_res=0.1, bonus_prof=1.5)
        c1.profile.add_item(Item(name="Mage Ring", bonus_flat=5.0, res_pen=0.1))
        c1.profile.add_ability(Ability(name="Fireball", dmg_flat=25.0, bonus_flat=5.0, res_pen=0.1))
        c2 = Character(name="Enemy", health=100.0, damage=15.0, magic_res=0.2, bonus_prof=1.2)
        self.config = GameConfig(characters=[c1, c2], max_turns=10)
        return self.config

    def start_game(self, config: GameConfig) -> None:
        self.config = config
        self.turn = Turn(self.calculator)
        self.is_running = True
        self.history = []

    def is_game_over(self) -> bool:
        if not self.config:
            return True
        alive = sum(1 for c in self.config.characters if c.is_alive())
        return alive <= 1 or self.turn.turn_number >= self.config.max_turns

    def play_round(self, action_id: ActionId, ability_index: int = 0) -> list[str]:
        """One round: the player (character 0) acts, then the enemy (character 1)."""
        player, enemy = self.config.characters[0], self.config.characters[1]
        start = len(self.history)
        n = self.turn.begin_turn()
        self.history.append(f"--- Turn {n} ---")
        target = player if action_id == ActionId.HEAL else enemy
        self.history.append(self.turn.act(action_id, player, target, ability_index))
        if enemy.is_alive():
            if enemy.profile.abilities:
                enemy_action = random.choice([ActionId.ATTACK, ActionId.ABILITY])
            else:
                enemy_action = ActionId.ATTACK
            self.history.append(self.turn.act(enemy_action, enemy, player, 0))
        if self.is_game_over():
            self.is_running = False
            self.history.append(f"GAME OVER. Winner: {self.get_winner()}")
        return self.history[start:]

    def get_winner(self) -> str | None:
        chars = self.config.characters
        alive = [c for c in chars if c.is_alive()]
        if len(alive) == 1:
            return alive[0].name
        if len(alive) == 0:
            return "Draw"
        if self.turn.turn_number >= self.config.max_turns:
            a, b = chars[0], chars[1]
            if a.health == b.health:
                return "Draw"
            return a.name if a.health > b.health else b.name
        return None

    def to_dict(self) -> dict:
        return {
            "characters": [c.to_dict() for c in self.config.characters],
            "max_turns": self.config.max_turns,
            "turn_number": self.turn.turn_number,
            "is_running": self.is_running,
            "history": self.history,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Game":
        game = cls()
        config = GameConfig([Character.from_dict(c) for c in d["characters"]], d["max_turns"])
        game.start_game(config)
        game.turn.turn_number = d["turn_number"]
        game.is_running = d["is_running"]
        game.history = d["history"]
        return game
