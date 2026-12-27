"""Dateien als Download ausliefern."""

from collections.abc import Iterator
from urllib.parse import quote

from fastapi import Response
from fastapi.responses import StreamingResponse


def download_stream(data: Iterator[bytes], name: str, mime: str) -> Response:
    headers = {"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}"}
    return StreamingResponse(data, media_type=mime, headers=headers)


def attachment(data: bytes, name: str, mime: str) -> Response:
    """Immer als Download: Dateien werden nie im Kontext der Anwendung angezeigt (TA-X02)."""
    disposition = f"attachment; filename*=UTF-8''{quote(name)}"
    return Response(data, media_type=mime, headers={"Content-Disposition": disposition})
