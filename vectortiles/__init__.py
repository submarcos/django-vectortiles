from __future__ import annotations

from typing import Any

from django.utils.module_loading import import_string

from vectortiles import settings as app_settings
from vectortiles._version import __version__

__all__ = ["VectorLayer", "__version__"]


def __getattr__(name: str) -> Any:
    if name == "VectorLayer":
        return import_string(f"{app_settings.VECTOR_TILES_BACKEND}.VectorLayer")
    msg = f"module {__name__!r} has no attribute {name!r}"
    raise AttributeError(msg)
