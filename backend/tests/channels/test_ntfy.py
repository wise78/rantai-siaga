import httpx
import respx
from app.api.security import hash_token
from app.channels.ntfy import NtfyPublisher
from app.domain.delivery import create_alerts_and_deliveries, dispatch_outbox
from app.domain.targeting import Target
from app.models import Contact, Delivery, SmsOutbox
from sqlmodel import select

from tests.conftest import T0

NTFY = "https://rantai.example/ntfy"


def publisher():
    return NtfyPublisher(base_url=NTFY, token="pub-token-123", public_base_url="https://rantai.example",
                         link_secret="s" * 40)


def setup(db, cards, event, drill=0):
    for c in db.exec(select(Contact)).all():
        c.ntfy_topic = f"rs_{c.id:032x}"
        db.add(c)
    db.commit()
    event.drill_run_id = drill
    create_alerts_and_deliveries(db, event, [Target("34.04.17.2004", "KRB3", "x")], cards, T0, "live")


@respx.mock
def test_publish_headers_and_action_url(db, cards, village, merapi_event):
    route = respx.post(url__startswith=f"{NTFY}/rs_").mock(return_value=httpx.Response(200))
    setup(db, cards, merapi_event)
    dispatch_outbox(db, T0, cards, ntfy=publisher())
    assert route.call_count == 4
    req = route.calls[0].request
    assert req.headers["Authorization"] == "Bearer pub-token-123"
    assert req.headers["Title"].startswith("Gunung Merapi")
    action = req.headers["Actions"]
    assert action.startswith("http, Diterima, https://rantai.example/api/ack/") and "method=POST" in action
    raw = action.split("/api/ack/")[1].split("?")[0]
    d = db.exec(select(Delivery).where(Delivery.ack_token_hash == hash_token(raw))).one()
    assert d.state == "TERKIRIM"
    assert "Sumber: MAGMA Indonesia, PVMBG" in req.content.decode()


@respx.mock
def test_drill_title_has_latihan(db, cards, village, merapi_event):
    route = respx.post(url__startswith=f"{NTFY}/rs_").mock(return_value=httpx.Response(200))
    setup(db, cards, merapi_event, drill=3)
    dispatch_outbox(db, T0, cards, ntfy=publisher())
    assert route.calls[0].request.headers["Title"].startswith("[LATIHAN] ")


@respx.mock
def test_ntfy_failure_does_not_block_sms_or_pwa(db, cards, village, merapi_event):
    respx.post(url__startswith=f"{NTFY}/rs_").mock(side_effect=httpx.ConnectError("down"))
    setup(db, cards, merapi_event)
    dispatch_outbox(db, T0, cards, ntfy=publisher())
    assert {d.state for d in db.exec(select(Delivery)).all()} == {"TERKIRIM"}
    assert len(db.exec(select(SmsOutbox)).all()) == 4
