from __future__ import annotations

from typing import Any

from rest_framework import renderers

from vectortiles import settings as app_settings


class MVTRenderer(renderers.BaseRenderer):
    media_type: str | None = None
    format: str | None = None
    charset: str | None = None
    render_style: str = "binary"

    def __init__(self) -> None:
        if self.media_type is None:
            self.media_type = app_settings.VECTOR_TILES_CONTENT_TYPE
        if self.format is None:
            self.format = app_settings.VECTOR_TILES_EXTENSION

    def render(
        self,
        data: bytes,
        accepted_media_type: str | None = None,
        renderer_context: dict[str, Any] | None = None,
    ) -> bytes:
        return data
