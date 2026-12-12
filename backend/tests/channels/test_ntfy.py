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
def test_deferred_pushes_are_prepared_but_not_sent_inside_dispatch(db, cards, village, merapi_event):
    # Starting a Gladi must not wait on ~500 network calls: the request prepares the pushes, a background task sends.
    route = respx.post(url__startswith=f"{NTFY}/rs_").mock(return_value=httpx.Response(200))
    setup(db, cards, merapi_event, drill=3)
    jobs: list = []
    dispatch_outbox(db, T0, cards, ntfy=publisher(), defer_pushes=jobs)
    assert route.call_count == 0 and len(jobs) == 4
    assert {d.state for d in db.exec(select(Delivery)).all()} == {"TERKIRIM"}
    assert publisher().send_all(jobs) == 4 and route.call_count == 4
    assert route.calls[0].request.headers["Title"].startswith("[LATIHAN] ")


@respx.mock
def test_send_all_counts_only_successes(db, cards, village, merapi_event):
    respx.post(url__startswith=f"{NTFY}/rs_").mock(side_effect=httpx.ConnectError("down"))
    setup(db, cards, merapi_event)
    jobs: list = []
    dispatch_outbox(db, T0, cards, ntfy=publisher(), defer_pushes=jobs)
    assert publisher().send_all(jobs) == 0


@respx.mock
def test_ntfy_failure_does_not_block_sms_or_pwa(db, cards, village, merapi_event):
    respx.post(url__startswith=f"{NTFY}/rs_").mock(side_effect=httpx.ConnectError("down"))
    setup(db, cards, merapi_event)
    dispatch_outbox(db, T0, cards, ntfy=publisher())
    assert {d.state for d in db.exec(select(Delivery)).all()} == {"TERKIRIM"}
    assert len(db.exec(select(SmsOutbox)).all()) == 4


@respx.mock
def test_tapping_a_push_opens_the_card_saved_on_that_phone_for_registered_people(db, cards, village, merapi_event):
    # A registered person's personal link is random and only its hash is stored, so the push cannot carry it:
    # it opens /d, which forwards to the card the phone already knows. Synthetic contacts keep their direct link.
    route = respx.post(url__startswith=f"{NTFY}/rs_").mock(return_value=httpx.Response(200))
    setup(db, cards, merapi_event)
    real = db.exec(select(Contact).where(Contact.role == "KADES")).one()
    real.is_simulated = False
    db.add(real)
    db.commit()
    dispatch_outbox(db, T0, cards, ntfy=publisher())
    clicks = sorted(call.request.headers["Click"] for call in route.calls)
    assert clicks.count("https://rantai.example/d") == 1
    assert sum(c.startswith("https://rantai.example/d/") for c in clicks) == 3
