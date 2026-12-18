"""Restoran ichidagi rollar ierarxiyasi.

    platforma egasi  ->  restoran egasi (owner)  ->  admin (menejer)  ->  xodimlar

Har kim faqat o'zidan PASTDAGI rollarni yaratadi, ko'radi va boshqaradi:
- platforma egasi: faqat restoran egalarini;
- restoran egasi: adminlar va xodimlarni;
- admin: faqat xodimlarni (ofitsiant, oshxona, kassir).
"""

OWNER = "owner"
ADMIN = "admin"
STAFF_ROLES = ("waiter", "kitchen", "cashier")
MANAGEMENT_ROLES = (OWNER, ADMIN)  # qurilmasiz kiradi, /admin panelga kiradi
ALL_ROLES = (OWNER, ADMIN, *STAFF_ROLES)

ROLE_LABELS = {
    OWNER: "Restoran egasi",
    ADMIN: "Admin (menejer)",
    "waiter": "Ofitsiant",
    "kitchen": "Oshxona",
    "cashier": "Kassir",
}


def is_management_role(role: str | None) -> bool:
    return role in MANAGEMENT_ROLES


def manageable_roles(actor) -> tuple[str, ...]:
    """`actor` yaratishi/tahrirlashi mumkin bo'lgan rollar."""
    if actor is None:
        return ()
    if actor.is_platform_owner:
        return (OWNER,)
    if actor.role == OWNER:
        return (ADMIN, *STAFF_ROLES)
    if actor.role == ADMIN:
        return STAFF_ROLES
    return ()
