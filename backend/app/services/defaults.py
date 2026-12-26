"""Standarddaten, die nach jeder Migration ergänzt werden, falls sie fehlen (nie überschrieben)."""

from sqlalchemy import Connection, inspect, text

from app.core.ids import uuid7

# Vorlagen der Grundausstattung. Fachliche Vorlagen folgen mit ihren Phasen.
TEMPLATES = (
    (
        "benachrichtigung",
        "Benachrichtigung per E-Mail (intern)",
        "intern",
        "{{haushalt}}: {{betreff}}",
        "Guten Tag {{vorname}} {{nachname}},\n\n"
        "{{hinweis}}\n\n"
        "Nach der Anmeldung finden Sie den Vorgang unter:\n{{link}}\n\n"
        "Diese Nachricht wurde automatisch von VAMIREO.banking erzeugt.\n",
        ["hinweis"],
    ),
)


#: Startbestand der Kategorien (B-C-02): Name, Richtung, Farbe, Symbol, Unterkategorien
CATEGORIES: tuple[tuple[str, str, str, str, tuple[str, ...]], ...] = (
    ("Einkommen", "in", "gruen", "euro", ("Gehalt", "Rente", "Kindergeld", "Taschengeld", "Zinsen", "Erstattungen")),
    ("Wohnen", "out", "blau", "home", ("Miete", "Strom und Heizung", "Wasser und Müll", "Einrichtung", "Garten")),
    ("Lebensmittel", "out", "tuerkis", "cart", ("Supermarkt", "Bäckerei", "Drogerie")),
    ("Mobilität", "out", "orange", "car", ("Tanken und Laden", "Werkstatt", "Bus und Bahn", "Kfz-Steuer")),
    ("Versicherungen", "out", "grau", "shield", ("Haftpflicht", "Hausrat", "Kfz-Versicherung", "Vorsorge")),
    ("Gesundheit", "out", "rot", "heart", ("Apotheke", "Arzt")),
    ("Kinder", "out", "gelb", "child", ("Kita und Schule", "Kleidung", "Spielzeug", "Vereine")),
    ("Freizeit", "out", "violett", "ball", ("Restaurant und Café", "Sport", "Kultur", "Bücher und Medien")),
    ("Reisen", "out", "tuerkis", "plane", ("Unterkunft", "Anreise")),
    ("Einkäufe", "out", "orange", "shirt", ("Kleidung", "Elektronik", "Geschenke")),
    ("Kommunikation", "out", "blau", "phone", ("Mobilfunk", "Internet", "Rundfunkbeitrag", "Abonnements")),
    ("Haustiere", "out", "gruen", "paw", ()),
    ("Finanzen", "both", "grau", "organization", ("Bankgebühren", "Kreditzinsen", "Steuern", "Spenden")),
    ("Bargeld", "both", "gelb", "wallet", ()),
    ("Sonstiges", "both", "grau", "tag", ()),
)
_SEEDED = "categories_seeded"


def _ensure_categories(conn: Connection) -> None:
    """Startbestand genau einmal anlegen: Er ist frei änderbar, Gelöschtes kommt nicht zurück."""
    if conn.execute(text("SELECT 1 FROM settings WHERE key = :k"), {"k": _SEEDED}).scalar():
        return
    rows = []
    for name, direction, color, icon, children in CATEGORIES:
        parent = uuid7()
        base = {"d": direction, "c": color, "s": icon}
        rows.append({"i": parent, "p": None, "n": name, **base})
        rows += [{"i": uuid7(), "p": parent, "n": child, **base} for child in children]
    conn.execute(
        text(
            "INSERT INTO categories (id, parent_id, name, direction, color, icon, is_active, version) "
            "VALUES (:i, :p, :n, :d, :c, :s, true, 1) ON CONFLICT DO NOTHING"
        ),
        rows,
    )
    conn.execute(text("INSERT INTO settings (key, value, version) VALUES (:k, 'true'::jsonb, 1)"), {"k": _SEEDED})


def ensure_defaults(conn: Connection) -> None:
    for key, name, audience, subject, body, required in TEMPLATES:
        conn.execute(
            text(
                "INSERT INTO email_templates (id, key, name, audience, subject, body_text, required_placeholders, "
                "version) VALUES (:i, :k, :n, :a, :s, :b, :r, 1) ON CONFLICT (key) DO NOTHING"
            ),
            {"i": uuid7(), "k": key, "n": name, "a": audience, "s": subject, "b": body, "r": required},
        )
    if inspect(conn).has_table("categories"):
        _ensure_categories(conn)
    conn.execute(
        text(
            "INSERT INTO smtp_config (id, enabled, host, port, security, from_address, from_name, "
            "ca_certificates_pem, timeout_seconds, max_attempts, version) "
            "VALUES (1, false, '', 587, 'starttls', '', '', '', 20, 6, 1) ON CONFLICT (id) DO NOTHING"
        )
    )
