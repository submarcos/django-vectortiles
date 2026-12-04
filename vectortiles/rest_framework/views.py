from __future__ import annotations

from typing import Any

from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from vectortiles.mixins import BaseTileJSONView, BaseVectorTileView
from vectortiles.rest_framework.renderers import MVTRenderer


class TileJSONAPIView(BaseTileJSONView, APIView):
    def get(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        return Response(self.get_tilejson(self.get_tile_url()))


class MVTAPIView(BaseVectorTileView, APIView):
    renderer_classes = (MVTRenderer,)

    def get(
        self,
        request: Request,
        z: int,
        x: int,
        y: int,
        *args: Any,
        **kwargs: Any,
    ) -> Response:
        z, x, y = int(z), int(x), int(y)
        content, status = self.get_content_status(z, x, y)
        return Response(content, status=status)
