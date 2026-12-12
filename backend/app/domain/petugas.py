"""Registering the real people who receive the cards (BPBD admin). Synthetic contacts come from the seed instead."""

import re
import secrets

from sqlmodel import Session, select

from app.api.security import hash_token, new_token
from app.models import Contact, Desa

# Indonesian mobile numbers only: the card also goes out by SMS, and a landline cannot answer one.
_MOBILE = re.compile(r"^(?:\+62|62|0)(8\d{8,11})$")


class RegistrationError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


def normalize_phone(raw: str) -> str | None:
    match = _MOBILE.match(re.sub(r"[\s\-().]", "", raw))
    return f"+62{match.group(1)}" if match else None


def register_contact(session: Session, kode_desa: str, role: str, nama: str, phone: str) -> tuple[Contact, str]:
    """Create the person with a random personal link (returned once; only its hash is kept) and a secret push topic."""
    if session.get(Desa, kode_desa) is None:
        raise RegistrationError(422, "Desa tidak ditemukan")
    number = normalize_phone(phone)
    if number is None:
        raise RegistrationError(422, "Nomor HP harus nomor seluler Indonesia, misalnya 0812 3456 7890")
    if session.exec(select(Contact).where(Contact.phone == number, Contact.active == True)).first():  # SMS replies find the person by number
        raise RegistrationError(409, "Nomor ini sudah terdaftar untuk petugas lain")
    raw = new_token()
    contact = Contact(kode_desa=kode_desa, role=role, nama=nama, phone=number, access_token_hash=hash_token(raw),
                      ntfy_topic="rs_" + secrets.token_hex(16), is_simulated=False)
    session.add(contact)
    session.flush()
    return contact, raw


def relink_contact(session: Session, contact: Contact) -> str:
    """A fresh personal link; the old one stops working at once."""
    raw = new_token()
    contact.access_token_hash = hash_token(raw)
    session.add(contact)
    return raw
