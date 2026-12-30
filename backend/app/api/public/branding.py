"""Öffentliche Angaben für die Anmeldeseite: Produktname, Version, Logo (TA-O03, TA-O05)."""

from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import BrandingAsset
from app.services.kerberos import get_kerberos_settings, is_active
from app.services.passkeys import site
from app.version import PRODUCT_NAME, __version__

router = APIRouter(prefix="/branding", tags=["Öffentlich"])

# Zuschnitt des Originals ohne den breiten Rand, sonst unverändert (B-UI-06, scripts/make-app-icons.py)
ORIGINAL_LOGO = "vamireo-banking-logo.webp"


@lru_cache
def original_logo() -> bytes:
    """Das VAMIREO.banking-Produktlogo – Formen und Farben unverändert (TA-O05)."""
    for base in (Path(__file__).resolve().parents[4] / "assets" / "branding", Path("/app/assets/branding")):
        candidate = base / ORIGINAL_LOGO
        if candidate.is_file():
            return candidate.read_bytes()
    raise FileNotFoundError(ORIGINAL_LOGO)


@router.get("")
def branding(db: Session = Depends(get_db)) -> dict:
    asset = db.get(BrandingAsset, "logo")
    kerberos_cfg = get_kerberos_settings(db)
    kerberos_active = is_active(db)
    return {
        "product_name": PRODUCT_NAME,
        "version": __version__,
        "logo_url": "/api/public/v1/branding/logo" + (f"?v={asset.sha256[:12]}" if asset else ""),
        "logo_custom": asset is not None,
        # Windows-Anmeldung (Kerberos) – nur Schalter, keine technischen Details
        "windows_login": kerberos_active,
        "windows_login_auto": kerberos_active and kerberos_cfg.auto_login,
        # Nur unter dieser Adresse funktioniert die Anmeldung mit Fingerabdruck (Passkeys)
        "passkey_host": current.host if (current := site(db)) else None,
    }


@router.get("/logo")
def logo(db: Session = Depends(get_db)) -> Response:
    asset = db.get(BrandingAsset, "logo")
    if asset is not None:
        return Response(asset.data, media_type=asset.content_type, headers={"Cache-Control": "public, max-age=300"})
    return Response(original_logo(), media_type="image/webp", headers={"Cache-Control": "public, max-age=3600"})
