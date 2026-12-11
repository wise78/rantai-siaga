from datetime import timedelta

from app.domain.delivery import apply_action, create_alerts_and_deliveries, dispatch_outbox
from app.domain.escalation import escalation_tick
from app.domain.targeting import Target
from app.models import Alert, Contact, Delivery, Desa, DrillRun, EventsSeq, SmsOutbox
from sqlalchemy import event as sa_event
from sqlmodel import Session, select

from tests.conftest import T0

TARGET = [Target("34.04.17.2004", "KRB3", "x")]


def start(db, cards, event, mode="live", drill=0):
    event.drill_run_id = drill
    create_alerts_and_deliveries(db, event, TARGET, cards, T0, delivery_mode=mode)
    dispatch_outbox(db, T0, cards)


def roles(db):
    return sorted(d.role for d in db.exec(select(Delivery)).all())


def test_t1_resend_and_cadangan_once(db, cards, village, merapi_event):
    start(db, cards, merapi_event)
    sms_before = len(db.exec(select(SmsOutbox)).all())
    assert escalation_tick(db, T0 + timedelta(minutes=14)) == 0
    assert escalation_tick(db, T0 + timedelta(minutes=15, seconds=1)) == 1
    assert escalation_tick(db, T0 + timedelta(minutes=16)) == 0
    assert "CADANGAN" in roles(db)
    resent = [m for m in db.exec(select(SmsOutbox)).all() if m.body.startswith("[ULANG]")]
    assert len(resent) == 4 and len(db.exec(select(SmsOutbox)).all()) > sms_before


def test_t2_camat_and_telepon_event(db, cards, village, merapi_event):
    start(db, cards, merapi_event)
    escalation_tick(db, T0 + timedelta(minutes=16))
    assert escalation_tick(db, T0 + timedelta(minutes=31)) == 1
    assert "CAMAT" in roles(db)
    topics = [e.topic for e in db.exec(select(EventsSeq)).all()]
    assert "telepon" in topics


def test_t3_unreachable(db, cards, village, merapi_event):
    start(db, cards, merapi_event)
    assert escalation_tick(db, T0 + timedelta(minutes=61)) == 3  # catches up after downtime
    assert db.exec(select(Alert)).one().tidak_terjangkau is True


def test_ack_before_t1_stops_escalation(db, cards, village, merapi_event):
    start(db, cards, merapi_event)
    relawan = next(d for d in db.exec(select(Delivery)).all() if d.role == "RELAWAN")
    apply_action(db, relawan, 1, "pwa", T0 + timedelta(minutes=5))
    assert escalation_tick(db, T0 + timedelta(minutes=61)) == 0


def test_restart_does_not_double_escalate(db, cards, village, merapi_event):
    start(db, cards, merapi_event)
    at = T0 + timedelta(minutes=16)
    assert escalation_tick(db, at) == 1
    assert escalation_tick(db, at) == 0
    with Session(db.get_bind()) as fresh:
        assert escalation_tick(fresh, at) == 0
    assert roles(db).count("CADANGAN") == 1


def test_drill_clock_factor_scales_thresholds(db, cards, village, merapi_event):
    run = DrillRun(scenario_id="s", started_at=T0, clock_factor=30.0)
    db.add(run)
    db.commit()
    start(db, cards, merapi_event, mode="demo", drill=run.id)
    assert escalation_tick(db, T0 + timedelta(seconds=29)) == 0   # 14.5 drill minutes
    assert escalation_tick(db, T0 + timedelta(seconds=31)) == 1   # 15.5 drill minutes


def test_demo_mode_never_escalates(db, cards, village, merapi_event):
    start(db, cards, merapi_event, mode="demo", drill=0)
    assert escalation_tick(db, T0 + timedelta(hours=2)) == 0


def test_escalation_commits_per_alert_so_the_write_lock_is_not_held_for_the_whole_round(db, cards, village,
                                                                                         merapi_event):
    # One transaction over every alert of every Gladi held SQLite's write lock for seconds on the VM; logins then
    # failed with "database is locked" (HTTP 500). Each alert must be its own short transaction.
    db.add(Desa(kode="34.04.17.2005", nama="Umbulharjo", kecamatan="Cangkringan", kabupaten="Kabupaten Sleman",
                area="merapi", lat=-7.61, lng=110.46))
    for i, role in enumerate(["KADES", "RELAWAN", "NAKES", "TAKMIR", "CADANGAN", "CAMAT"]):
        db.add(Contact(kode_desa="34.04.17.2005", role=role, nama=f"Petugas B {i}", phone=f"+62800001{i:04d}",
                       access_token_hash=f"b{i}"))
    db.commit()
    targets = [Target("34.04.17.2004", "KRB3", "x"), Target("34.04.17.2005", "KRB3", "x")]
    create_alerts_and_deliveries(db, merapi_event, targets, cards, T0, delivery_mode="live")
    dispatch_outbox(db, T0, cards)
    commits: list[int] = []
    sa_event.listen(db, "after_commit", lambda _s: commits.append(1))
    assert escalation_tick(db, T0 + timedelta(minutes=15, seconds=1)) == 2
    assert len(commits) >= 2
