"""Role action cards (local guidance from Renkon/SOP documents; never presented as PVMBG's advice)."""

from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass(frozen=True)
class Card:
    id: str
    hazard: str
    level: int | None
    zone: str
    role: str
    judul: str
    aksi: tuple[str, ...]
    sms_ringkas: str
    sumber_panduan: str


class CardLibrary:
    def __init__(self, cards: list[Card]) -> None:
        self.cards = cards
        self._by_key = {(c.hazard, c.level, c.zone, c.role): c for c in cards}

    @classmethod
    def load(cls, directory: Path | str) -> "CardLibrary":
        cards: list[Card] = []
        for path in sorted(Path(directory).glob("*.yaml")):
            for raw in yaml.safe_load(path.read_text(encoding="utf-8")) or []:
                cards.append(Card(
                    id=raw["id"], hazard=raw["hazard"], level=raw.get("level"), zone=raw["zone"],
                    role=raw["role"], judul=raw["judul"], aksi=tuple(raw["aksi"]),
                    sms_ringkas=raw["sms_ringkas"], sumber_panduan=raw["sumber_panduan"],
                ))
        return cls(cards)

    def select(self, hazard: str, level: int | None, zone: str, role: str) -> Card:
        return self._by_key[(hazard, level, zone, role)]
