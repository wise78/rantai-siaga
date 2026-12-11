"""Event -> villages -> alerts/deliveries. Shared by the worker (real events) and Gladi (drills)."""

import json
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlmodel import Session, select

from app.domain.cards import CardLibrary
from app.domain.delivery import create_alerts_and_deliveries
from app.domain.geo import DesaIndex
from app.domain.targeting import target_villages
from app.models import Alert, Bersaudara, DesaProfile, HazardEvent


@dataclass
class Pipeline:
    index: DesaIndex
    cards: CardLibrary
    names: dict[str, str]  # volcano code -> KRB layer name, e.g. MER -> MERAPI
    delivery_mode: str = "demo"

    def profiles(self, session: Session) -> dict[str, dict[str, Any]]:
        result = {}
        for row in session.exec(select(DesaProfile)).all():
            result[row.kode] = {
                "krb": json.loads(row.krb or "{}"), "gm_max": row.gm_max, "eq_class": row.eq_class,
                "gm_forecast": json.loads(row.gm_forecast) if row.gm_forecast else None,
            }
        return result

    def pairs(self, session: Session) -> dict[str, list[str]]:
        pairs: dict[str, list[str]] = {}
        for row in session.exec(select(Bersaudara)).all():
            pairs.setdefault(row.kode_asal, []).append(row.kode_penerima)
        return pairs

    def process(self, session: Session, event: HazardEvent, now: datetime) -> list[Alert]:
        targets = target_villages(event, self.index, self.profiles(session), self.pairs(session), self.names)
        if not targets:
            return []
        return create_alerts_and_deliveries(session, event, targets, self.cards, now, self.delivery_mode)

    def hook(self, session: Session, event: HazardEvent, ctx: Any) -> None:
        self.process(session, event, ctx.clock.now())
