"""Berechtigungskatalog und Standardrollen (docs/ROLLEN_RECHTE.md).

Der Katalog ist die einzige Quelle für Rechte. Er wird bei jeder Migration in die Tabelle
`permissions` synchronisiert. Standardrollen werden nur angelegt, wenn sie fehlen; ihre Rechte
können danach in der Administration angepasst werden und werden nicht überschrieben.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class PermissionDef:
    key: str
    category: str
    description: str
    kind: str  # "system" (objektunabhängig) | "object" (gegen Geltungsbereich geprüft)


def _p(key: str, category: str, description: str, kind: str = "object") -> PermissionDef:
    return PermissionDef(key, category, description, kind)


_SYS = "system"
_ACCOUNTS = "Konten"
_ASSIGN = "Zuordnung"

# Rechte für noch nicht umgesetzte Funktionen kommen mit der jeweiligen
# Phase hinzu, damit nichts ohne Wirkung sichtbar ist (TA-G09).
CATALOG: tuple[PermissionDef, ...] = (
    # Welche Konten eine Person sieht, entscheidet die Freigabe je Konto (app/authz/accounts.py, B-R-02).
    _p("accounts.read", _ACCOUNTS, "Zugeordnete Konten sehen"),
    _p(
        "accounts.write",
        _ACCOUNTS,
        "Zugeordnete Konten bearbeiten und verwalten, soweit die Freigabe es erlaubt (sonst höchstens Sehen)",
    ),
    _p("accounts.create", _ACCOUNTS, "Neue Konten anlegen"),
    _p("accounts.share", _ACCOUNTS, "Kontenfreigaben vergeben und entziehen (für Konten mit der Stufe Verwalten)"),
    _p("accounts.all", _ACCOUNTS, "Alle Konten des Haushalts, auch künftige, mit der Stufe Verwalten"),
    _p("categories.manage", _ASSIGN, "Kategorien des Haushalts anlegen, ändern, zusammenführen und deaktivieren"),
    _p("rules.manage", _ASSIGN, "Regeln für Konten pflegen, die die Person bearbeiten darf"),
    # Wer alle Konten sieht, pflegt die Budgets des Haushalts, sonst nur eigene für die zugeordneten Konten (B-A-06).
    _p("budgets.manage", "Auswertungen", "Budgets festlegen"),
    # Einen Zugang verwaltet und benutzt nur, wer ihn angelegt hat; andere sehen nur seinen Stand (B-F-10).
    _p("connections.manage", _ACCOUNTS, "Eigene Bankzugänge einrichten und abrufen, Stand der übrigen Zugänge sehen"),
    _p("system.users.read", "System", "Benutzer ansehen (Liste, Details, Rollenzuweisungen)", _SYS),
    _p(
        "system.users.manage",
        "System",
        "Benutzer anlegen, sperren, aus dem AD übernehmen, Zwei-Faktor zurücksetzen (schließt Ansehen ein)",
        _SYS,
    ),
    _p("system.roles.read", "System", "Rollen und Einzelrechte ansehen", _SYS),
    _p(
        "system.roles.manage",
        "System",
        "Rollen und Einzelrechte pflegen, Rollen zuweisen und entziehen (schließt Ansehen ein)",
        _SYS,
    ),
    _p("system.org.read", "System", "Stammdaten des Haushalts und Logo ansehen (Sys → Organisation)", _SYS),
    _p("system.org.manage", "System", "Stammdaten des Haushalts und Logo ändern (schließt Ansehen ein)", _SYS),
    _p("system.ldap.read", "System", "Einstellungen von Verzeichnisdienst und Windows-Anmeldung ansehen", _SYS),
    _p(
        "system.ldap.manage",
        "System",
        "Verzeichnisdienst (LDAP/AD) und Windows-Anmeldung ändern, Verbindungstest (schließt Ansehen ein)",
        _SYS,
    ),
    _p("system.smtp.read", "System", "E-Mail-Versand und Versandprotokoll ansehen", _SYS),
    _p("system.smtp.manage", "System", "E-Mail-Versand ändern, Testmail, erneut senden (schließt Ansehen ein)", _SYS),
    _p("system.settings.read", "System", "Allgemeine Einstellungen ansehen", _SYS),
    _p(
        "system.settings.manage",
        "System",
        "Allgemeine Einstellungen, Sitzungen, VAMIREO-Anwendungen ändern (schließt Ansehen ein)",
        _SYS,
    ),
    _p("system.banking.read", "System", "Bankenliste und Einstellungen des Bankabrufs ansehen", _SYS),
    _p(
        "system.banking.manage",
        "System",
        "Bankenliste, FinTS-Produktnummer und Simulation ändern (schließt Ansehen ein)",
        _SYS,
    ),
    _p("system.info.read", "System", "System- und Versionsinformationen", _SYS),
    _p("system.logs.read", "System", "Technische Systemprotokolle (ohne personenbezogene Daten)", _SYS),
    _p("system.api_docs.read", "System", "Interne API-Dokumentation", _SYS),
    _p("config.templates.read", "Konfiguration", "E-Mail-Vorlagen ansehen, Vorschau", _SYS),
    _p("config.templates.manage", "Konfiguration", "E-Mail-Vorlagen ändern (schließt Ansehen ein)", _SYS),
    _p("audit.read", "Protokoll", "Audit-Protokoll lesen (Referenzen, keine Inhalte)", _SYS),
    _p("audit.export", "Protokoll", "Audit-Protokoll exportieren", _SYS),
)

BY_KEY: dict[str, PermissionDef] = {p.key: p for p in CATALOG}
SYSTEM_PERMISSIONS = frozenset(p.key for p in CATALOG if p.kind == "system")
OBJECT_PERMISSIONS = frozenset(p.key for p in CATALOG if p.kind == "object")
# Rechte, deren Vergabe die Finanzen des ganzen Haushalts öffnet – Vergabe erfordert eine Begründung.
PERSONAL_DATA_PERMISSIONS: frozenset[str] = frozenset({"accounts.all"})
#: Administrationsrechte: nur für lokale Konten wirksam (TA-P01).
ADMIN_PERMISSION_PREFIX = "system."
ADMIN_ONLY_LOCAL_MESSAGE = (
    "Rollen mit Administrationsrechten können nur lokalen Konten zugewiesen werden. Die Anmeldung als "
    "Administration muss auch ohne Active Directory funktionieren. Legen Sie dafür ein eigenes lokales Konto an."
)


def admin_permissions(perms: frozenset[str] | set[str]) -> set[str]:
    """Administrationsrechte innerhalb einer Rechtemenge."""
    return {p for p in perms if p.startswith(ADMIN_PERMISSION_PREFIX)}


def _with_prefix(prefix: str) -> set[str]:
    return {p.key for p in CATALOG if p.key.startswith(prefix)}


@dataclass(frozen=True)
class RoleDef:
    key: str
    name: str
    description: str
    permissions: frozenset[str]


DEFAULT_ROLES: tuple[RoleDef, ...] = (
    RoleDef(
        "administrator",
        "Systemadministration",
        "Technische Administration und Benutzerverwaltung – keine fachlichen Rechte (TA-A04).",
        frozenset(_with_prefix("system.") | {"config.templates.read", "config.templates.manage", "audit.read"}),
    ),
    RoleDef(
        "eltern",
        "Eltern",
        "Alle Konten des Haushalts, auch künftige, mit der Stufe Verwalten; Konten anlegen und freigeben; "
        "Kategorien, Regeln und Budgets pflegen; eigene Bankzugänge (B-R-03).",
        frozenset(
            {
                "accounts.read",
                "accounts.write",
                "accounts.create",
                "accounts.share",
                "accounts.all",
                "connections.manage",
                "categories.manage",
                "rules.manage",
                "budgets.manage",
            }
        ),
    ),
    RoleDef(
        "kind",
        "Kind",
        "Nur ausdrücklich zugeordnete Konten mit der je Konto vergebenen Stufe; keine Freigaben (B-R-03).",
        frozenset({"accounts.read", "accounts.write", "rules.manage", "budgets.manage"}),
    ),
    RoleDef(
        "mitlesen",
        "Mitlesen",
        "Nur ausdrücklich zugeordnete Konten, höchstens Stufe Sehen (B-R-03).",
        frozenset({"accounts.read"}),
    ),
)

assert all(p in BY_KEY for r in DEFAULT_ROLES for p in r.permissions), "Unbekanntes Recht in Standardrolle"
