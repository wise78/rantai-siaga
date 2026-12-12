"""Database tables (spec §7). Times are stored in UTC."""

from datetime import datetime

from sqlalchemy import UniqueConstraint
from sqlmodel import Field, SQLModel


class AuthState(SQLModel, table=True):
    """Single row (id=1): MAGMA token, login guard and local rate-limit counters."""

    id: int = Field(default=1, primary_key=True)
    token: str | None = None
    token_invalid: bool = False
    env_token_hash: str | None = None  # which MAGMA_TOKEN value was last adopted
    last_login_attempt_at: datetime | None = None
    retry_at: datetime | None = None
    day_utc: str | None = None
    requests_today: int = 0
    minute_window_start: datetime | None = None
    minute_count: int = 0
    last_error: str | None = None


class MagmaSnapshot(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    endpoint: str = Field(index=True)
    params: str = "{}"
    payload: str
    sha256: str = Field(index=True)
    fetched_at: datetime
    source_published_at: datetime | None = None


class PollJob(SQLModel, table=True):
    name: str = Field(primary_key=True)
    interval_s: int
    next_run_at: datetime | None = None
    last_ok_at: datetime | None = None
    last_error: str | None = None
    consecutive_failures: int = 0


class VolcanoStatus(SQLModel, table=True):
    """Latest official status per volcano (verbatim from status-date) + event gating state."""

    code: str = Field(primary_key=True)
    name: str
    level: int
    status_text: str
    since: str  # ISO date the level took effect
    fetched_at: datetime
    event_level: int  # level for which the last VOLCANO_LEVEL event was emitted (baseline = first seen)
    pending_since: datetime | None = None
    consistency_hold: bool = False
    var_level: int | None = None
    var_noticenumber: str | None = None
    var_published_at: datetime | None = None
    var_fetched_at: datetime | None = None
    rekomendasi: str | None = None


class Desa(SQLModel, table=True):
    kode: str = Field(primary_key=True)
    nama: str
    kecamatan: str
    kabupaten: str
    area: str = Field(index=True)
    lat: float
    lng: float


class DesaProfile(SQLModel, table=True):
    kode: str = Field(primary_key=True)
    krb: str = "{}"  # JSON {volcano name: max indga}
    krb_by_sample: str = "[]"
    gm_max: str | None = None
    eq_class: str | None = None
    fetched_at: datetime | None = None
    gm_forecast: str | None = None  # JSON {month, layer, zona_perki_max, fetched_at}


class Bersaudara(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    kode_asal: str = Field(index=True)
    kode_penerima: str
    sumber_url: str


class Contact(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    kode_desa: str = Field(index=True)
    role: str  # KADES, RELAWAN, NAKES, TAKMIR, CADANGAN, CAMAT
    nama: str
    phone: str
    channels: str = '["pwa","sms"]'
    access_token_hash: str = Field(index=True)
    ntfy_topic: str | None = None
    active: bool = True
    is_simulated: bool = True


class AdminUser(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    username: str = Field(unique=True, index=True)
    password_hash: str
    role: str  # admin, bpbd, demo
    failed_attempts: int = 0
    locked_until: datetime | None = None


class HazardEvent(SQLModel, table=True):
    __table_args__ = (UniqueConstraint("kind", "source_ref", "drill_run_id"),)

    id: int | None = Field(default=None, primary_key=True)
    kind: str = Field(index=True)  # VOLCANO_LEVEL, VEN, GROUND_MOVEMENT, EARTHQUAKE, BMKG_RAIN, GM_FORECAST
    source_ref: str
    volcano_code: str | None = None
    level: int | None = None
    status_text: str | None = None
    title: str | None = None
    rekomendasi_asli: str | None = None
    published_at: datetime | None = None
    fetched_at: datetime
    lat: float | None = None
    lng: float | None = None
    url: str | None = None
    extra: str = "{}"
    drill_run_id: int = Field(default=0, index=True)  # 0 = real event


class Alert(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    event_id: int = Field(index=True)
    kode_desa: str = Field(index=True)
    zone: str
    reason: str
    created_at: datetime
    tidak_terjangkau: bool = False
    escalation_level: int = 0  # 0 none, 1 T1 done, 2 T2 done, 3 T3 (unreachable)
    drill_run_id: int = Field(default=0, index=True)


class Delivery(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    alert_id: int = Field(index=True)
    contact_id: int = Field(index=True)
    role: str
    card_id: str | None = None
    state: str = "ANTRE"
    ref_code: str
    ack_token_hash: str | None = Field(default=None, index=True)
    ack_token_used: bool = False
    created_at: datetime
    sent_at: datetime | None = None
    ack_at: datetime | None = None
    progress_at: datetime | None = None
    done_at: datetime | None = None
    help_at: datetime | None = None
    next_escalation_at: datetime | None = None
    escalation_level: int = 0
    drill_run_id: int = Field(default=0, index=True)


class DeliveryLog(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    delivery_id: int = Field(index=True)
    from_state: str | None
    to_state: str
    via: str
    at: datetime


class CallLog(SQLModel, table=True):
    """BPBD phoned a village that had not answered; what came of the call (spec §6.6, the end of the chain)."""

    id: int | None = Field(default=None, primary_key=True)
    alert_id: int = Field(index=True)
    kode_desa: str = Field(index=True)
    outcome: str  # TERSAMBUNG, TIDAK_DIANGKAT, NOMOR_SALAH
    by_user: str
    at: datetime
    drill_run_id: int = Field(default=0, index=True)


class SmsOutbox(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    phone: str
    body: str
    segments: int
    status: str = "SIM"  # SIM (simulator), ANTRE (gateway queue), TERKIRIM, GAGAL
    delivery_id: int | None = None
    drill_run_id: int = 0
    created_at: datetime
    sent_at: datetime | None = None


class SmsInbox(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    phone: str
    body: str
    received_at: datetime
    result: str | None = None
    drill_run_id: int = 0


class DrillRun(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    scenario_id: str
    started_by: int | None = None
    started_at: datetime
    ended_at: datetime | None = None
    clock_factor: float = 30.0
    purged: bool = False


class EventsSeq(SQLModel, table=True):
    seq: int | None = Field(default=None, primary_key=True)
    topic: str
    payload: str
    drill_run_id: int = Field(default=0, index=True)
    at: datetime


class AuditLog(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    at: datetime
    actor: str
    action: str
    target: str | None = None
    ip: str | None = None


class BmkgWarning(SQLModel, table=True):
    identifier: str = Field(primary_key=True)
    event: str
    severity: str | None = None
    areas: str = "[]"
    kecamatan: str = "[]"
    effective: datetime | None = None
    expires: datetime | None = None
    raw: str
    fetched_at: datetime
