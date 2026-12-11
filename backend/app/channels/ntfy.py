"""Self-hosted ntfy push (open-source alternative to FCM) with a one-tap "Diterima" HTTP action (spec §6.5)."""

import logging
from dataclasses import dataclass

import httpx

from app.channels.sms import event_summary, to_ascii
from app.domain.attribution import attribution_sms
from app.domain.cards import Card
from app.models import Contact, Delivery, HazardEvent

log = logging.getLogger(__name__)


@dataclass
class NtfyPublisher:
    base_url: str
    token: str | None
    public_base_url: str
    link_secret: str

    @classmethod
    def from_settings(cls, settings) -> "NtfyPublisher | None":
        if not (settings.ntfy_url and settings.jwt_secret):
            return None
        token = settings.ntfy_publish_token.get_secret_value() if settings.ntfy_publish_token else None
        return cls(base_url=settings.ntfy_url.rstrip("/"), token=token,
                   public_base_url=settings.public_base_url.rstrip("/"),
                   link_secret=settings.jwt_secret.get_secret_value())

    def publish(self, contact: Contact, delivery: Delivery, card: Card | None, event: HazardEvent,
                ack_token_raw: str, is_drill: bool) -> bool:
        from app.api.security import petugas_token

        if not contact.ntfy_topic:
            return False
        title = ("[LATIHAN] " if is_drill else "") + (event.title or event_summary(event))
        click = (f"{self.public_base_url}/d/{petugas_token(self.link_secret, contact.id)}"
                 if contact.is_simulated else self.public_base_url)
        body = (f"{card.judul if card else 'Kartu tugas baru'}: {card.sms_ringkas if card else 'buka aplikasi'}. "
                f"{attribution_sms(event.fetched_at, source='BMKG' if event.kind == 'BMKG_RAIN' else 'MAGMA')}")
        headers = {
            "Title": to_ascii(title)[:200],
            "Tags": "warning",
            "Priority": "high",
            "Click": click,
            "Actions": f"http, Diterima, {self.public_base_url}/api/ack/{ack_token_raw}?a=1, method=POST, clear=true",
        }
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        try:
            resp = httpx.post(f"{self.base_url}/{contact.ntfy_topic}", content=body.encode("utf-8"),
                              headers=headers, timeout=5)
            return resp.status_code < 300
        except httpx.HTTPError as exc:  # push is best-effort; PWA and SMS still carry the card
            log.warning("ntfy publish failed: %s", type(exc).__name__)
            return False
