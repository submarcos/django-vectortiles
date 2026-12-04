from __future__ import annotations

from typing import Any

from django.http import HttpRequest, HttpResponse, JsonResponse
from django.views import View

from vectortiles.mixins import BaseTileJSONView, BaseVectorTileView


class TileJSONView(BaseTileJSONView, View):
    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> JsonResponse:
        return JsonResponse(self.get_tilejson(self.get_tile_url()))


class MVTView(BaseVectorTileView, View):
    def get(
        self,
        request: HttpRequest,
        z: int,
        x: int,
        y: int,
        *args: Any,
        **kwargs: Any,
    ) -> HttpResponse:
        """
        Handle GET request to serve tile

        :param request:
        :type request: HttpRequest
        :param x: longitude coordinate tile
        :type x: int
        :param y: latitude coordinate tile
        :type y: int
        :param z: zoom level
        :type z: int

        :rtype HTTPResponse
        """
        content, status = self.get_content_status(int(z), int(x), int(y))
        return HttpResponse(
            content, content_type=self.get_content_type(), status=status
        )
