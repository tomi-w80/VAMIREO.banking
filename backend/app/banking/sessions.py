"""Auswahl des Adapters nach Art der Bank."""

from app.banking.base import BankError, BankSession, Credentials, Dialogue


def open_session(kind: str, credentials: Credentials, dialogue: Dialogue) -> BankSession:
    if kind == "simulation":
        from app.banking.simulation import SimulationSession

        return SimulationSession(credentials, dialogue)
    if kind == "fints":
        from app.banking.fints_adapter import FintsSession

        return FintsSession(credentials, dialogue)
    raise BankError("unsupported")
