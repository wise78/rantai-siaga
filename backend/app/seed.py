"""Load reference data (villages + hazard profiles) from data/ into the database."""

import json
from datetime import datetime
from pathlib import Path

from sqlmodel import Session, select

from app.models import Desa, DesaProfile


def load_reference_data(session: Session, desa_paths: list[Path | str], profiles_path: Path | str) -> int:
    count = 0
    for path in desa_paths:
        for feature in json.loads(Path(path).read_text(encoding="utf-8"))["features"]:
            p = feature["properties"]
            session.merge(Desa(kode=p["kode"], nama=p["nama"], kecamatan=p["kecamatan"], kabupaten=p["kabupaten"],
                               area=p["area"], lat=p["centroid"][0], lng=p["centroid"][1]))
            count += 1
    pairs_path = Path(desa_paths[0]).parent / "bersaudara.json" if desa_paths else None
    if pairs_path is not None and pairs_path.exists():
        from sqlmodel import delete

        from app.models import Bersaudara

        session.exec(delete(Bersaudara))
        for pair in json.loads(pairs_path.read_text(encoding="utf-8")):
            session.add(Bersaudara(**pair))
    profiles_path = Path(profiles_path)
    if profiles_path.exists():
        for kode, prof in json.loads(profiles_path.read_text(encoding="utf-8")).items():
            fetched = prof.get("fetched_at")
            session.merge(DesaProfile(
                kode=kode, krb=json.dumps(prof.get("krb") or {}),
                krb_by_sample=json.dumps(prof.get("krb_by_sample") or []),
                gm_max=prof.get("gm_max"), eq_class=prof.get("eq_class"),
                fetched_at=datetime.fromisoformat(fetched) if fetched else None,
                gm_forecast=json.dumps(prof["gm_forecast"]) if prof.get("gm_forecast") else None,
            ))
    return count


ROLES = ["KADES", "RELAWAN", "NAKES", "TAKMIR", "CADANGAN", "CAMAT"]


def _target_villages(session: Session) -> list[str]:
    """Villages any scenario can target: inside a volcano KRB, Banyumas with a Tinggi/Menengah forecast, or a
    sister-village host."""
    from app.models import Bersaudara

    kodes = [b.kode_penerima for b in session.exec(select(Bersaudara)).all()]
    for p in session.exec(select(DesaProfile)).all():
        krb = json.loads(p.krb or "{}")
        forecast = json.loads(p.gm_forecast) if p.gm_forecast else {}
        if any(v >= 1 for v in krb.values()) or forecast.get("zona_perki_max") in ("Tinggi", "Menengah") \
                or p.gm_max in ("Tinggi", "Menengah"):
            kodes.append(p.kode)
    return sorted(set(kodes))


def seed_contacts(session: Session, secret: str) -> int:
    """Synthetic staff (clearly labelled SIMULASI) for every village a scenario can reach. Idempotent."""
    from app.api.security import hash_token, petugas_token
    from app.models import Contact

    created = 0
    serial = len(session.exec(select(Contact)).all())
    for kode in _target_villages(session):
        existing = {c.role for c in session.exec(select(Contact).where(Contact.kode_desa == kode)).all()}
        for role in ROLES:
            if role in existing:
                continue
            serial += 1
            contact = Contact(kode_desa=kode, role=role, nama=f"Petugas Simulasi {serial:04d}",
                              phone=f"+62800{serial:08d}", access_token_hash="pending", is_simulated=True)
            session.add(contact)
            session.flush()
            contact.access_token_hash = hash_token(petugas_token(secret, contact.id))
            contact.ntfy_topic = "rs_" + hash_token(f"ntfy:{secret}:{contact.id}")[:32]
            session.add(contact)
            created += 1
    return created


def seed_users(session: Session, admin_password: str | None, juri_password: str | None) -> list[tuple[str, str]]:
    """Create admin and juri accounts if missing. Returns generated passwords to print once."""
    import secrets as _secrets

    from app.api.security import hash_password
    from app.models import AdminUser

    generated = []
    for username, role, password in (("admin", "admin", admin_password), ("juri", "demo", juri_password)):
        if session.exec(select(AdminUser).where(AdminUser.username == username)).first():
            continue
        if not password:
            password = _secrets.token_urlsafe(12)
            generated.append((username, password))
        session.add(AdminUser(username=username, password_hash=hash_password(password), role=role))
    return generated
