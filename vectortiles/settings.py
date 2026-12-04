from __future__ import annotations

from typing import Any

from django.conf import settings

DEFAULTS: dict[str, Any] = {
    "VECTOR_TILES_CONTENT_TYPE": "application/vnd.mapbox-vector-tile",
    "VECTOR_TILES_EXTENSION": "mvt",
    "VECTOR_TILES_BACKEND": "vectortiles.backends.postgis",
    "VECTOR_TILES_URLS": None,
}


def __getattr__(name: str) -> Any:
    if name in DEFAULTS:
        return getattr(settings, name, DEFAULTS[name])
    msg = f"module {__name__!r} has no attribute {name!r}"
    raise AttributeError(msg)
