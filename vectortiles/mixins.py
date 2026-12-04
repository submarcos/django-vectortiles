from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any
from urllib.parse import unquote, urljoin, urlsplit

from django.core.exceptions import ImproperlyConfigured
from django.db import connections
from django.urls import URLPattern, path

from vectortiles import settings as app_settings

if TYPE_CHECKING:
    from collections.abc import Sequence

    from django.http import HttpRequest

    from vectortiles.backends import BaseVectorLayerMixin


class BaseVectorView:
    layer_classes: Sequence[type[BaseVectorLayerMixin]] | None = None
    layers: Sequence[BaseVectorLayerMixin] | None = None
    prefix_url: str | None = None
    request: HttpRequest

    @classmethod
    def get_default_prefix_tiles_url(cls) -> str:
        return cls.prefix_url if cls.prefix_url else cls.__name__.lower()

    def get_layer_classes(self) -> Sequence[type[BaseVectorLayerMixin]]:
        return self.layer_classes or []

    def get_layer_class_kwargs(self) -> dict[str, Any]:
        return {}

    def get_layers(self) -> Sequence[BaseVectorLayerMixin]:
        return (
            self.layers
            if self.layers
            else [
                layer_class(**self.get_layer_class_kwargs())
                for layer_class in self.get_layer_classes()
            ]
        )


class BaseTileJSONView(BaseVectorView):
    # https://github.com/mapbox/tilejson-spec/tree/master/3.0.0
    name: str | None = None
    attribution: str | None = None
    description: str | None = None
    min_zoom: int | None = (
        None  # 0 - 30 range. lower than equal than max_zoom. By default, it's min_zoom of all layers.
    )
    max_zoom: int | None = (
        None  # 0 - 30 range. greater than equal than min_zoom. By default, it's max_zoom of all layers.
    )
    fill_zoom: int | None = None
    legend: str | None = None
    bounds: tuple[float, float, float, float] = (
        -180,
        -85.05112877980659,
        180,
        85.0511287798066,
    )
    center: Sequence[float] | None = None
    scheme: str = "xyz"
    version: str = "1.0.0"
    tile_url: str | None = None
    tilejson_filename: str = "tiles.json"

    def validate_zoom(
        self, min_zoom: int | None = None, max_zoom: int | None = None
    ) -> None:
        """Validate min_zoom and max_zoom bounds according to TileJSON 3.0.0."""
        if min_zoom is None:
            min_zoom = self.get_min_zoom()
        if max_zoom is None:
            max_zoom = self.get_max_zoom()
        if min_zoom > max_zoom:
            msg = "min_zoom must be lower than equal than max_zoom"
            raise ValueError(msg)
        if not (0 <= min_zoom <= 30):
            msg = "min_zoom should be in range 0 - 30"
            raise ValueError(msg)
        if not (0 <= max_zoom <= 30):
            msg = "max_zoom should be in range 0 - 30"
            raise ValueError(msg)

    def get_min_zoom(self, layers: Sequence[BaseVectorLayerMixin] | None = None) -> int:
        """Get tilejson minzoom from layers or self.min_zoom"""
        layers = self.get_layers() if layers is None else layers
        try:
            # minimum zoom level from layers
            layers_min_zoom = min(layer.get_min_zoom() for layer in layers)
        except ValueError:
            # case there is no layer defined ...
            layers_min_zoom = None

        if self.min_zoom is not None:
            # if defined, return max of layers_min_zoom and self.min_zoom
            return (
                max(layers_min_zoom, self.min_zoom)
                if layers_min_zoom is not None
                else self.min_zoom
            )
        # if self.min_zoom not defined, return layers_min_zoom or 0
        return layers_min_zoom if layers_min_zoom is not None else 0

    def get_max_zoom(self, layers: Sequence[BaseVectorLayerMixin] | None = None) -> int:
        """Get tilejson maxzoom from layers or self.max_zoom"""
        layers = self.get_layers() if layers is None else layers
        try:
            # maximum zoom level from layers
            layers_max_zoom = max(layer.get_max_zoom() for layer in layers)
        except ValueError:
            # case there is no layer defined ...
            layers_max_zoom = None

        if self.max_zoom is not None:
            # if defined, return min of layers_max_zoom and self.max_zoom
            return (
                min(layers_max_zoom, self.max_zoom)
                if layers_max_zoom is not None
                else self.max_zoom
            )
        # if self.max_zoom not defined, return layers_max_zoom or 30
        return layers_max_zoom if layers_max_zoom is not None else 30

    def get_fill_zoom(self) -> int | None:
        return self.fill_zoom

    def get_attribution(self) -> str | None:
        return self.attribution

    def get_legend(self) -> str | None:
        return self.legend

    def get_description(self) -> str | None:
        return self.description

    def get_name(self) -> str | None:
        return self.name

    def get_bounds(self) -> tuple[float, float, float, float]:
        return self.bounds

    def get_center(self) -> Sequence[float] | None:
        return self.center

    def get_scheme(self) -> str:
        return self.scheme

    def get_version(self) -> str:
        return self.version

    def get_tile_url(self) -> str | None:
        return self.tile_url

    def get_tile_urls(self, tile_url: str | None) -> list[str]:
        if app_settings.VECTOR_TILES_URLS:
            tile_path = (
                urlsplit(self.request.build_absolute_uri(tile_url)).path
                if getattr(self, "request", None) is not None
                else tile_url
            )
            return [
                unquote(urljoin(hostname, tile_path))
                for hostname in app_settings.VECTOR_TILES_URLS
            ]
        return [unquote(self.request.build_absolute_uri(tile_url))]

    @classmethod
    def get_default_tilejson_filename(cls) -> str:
        return cls.tilejson_filename

    @classmethod
    def get_url(
        cls,
        prefix: str | None = None,
        tile_url: str | URLPattern | None = None,
        url_name: str | None = None,
        filename: str | None = None,
    ) -> URLPattern:
        """Generate URL to serve TileJSON"""
        prefix = prefix or cls.get_default_prefix_tiles_url()
        filename = filename or cls.get_default_tilejson_filename()

        initkwargs: dict[str, Any] = {}
        if tile_url is not None:
            if isinstance(tile_url, URLPattern):
                route = re.sub(r"<(?:\w+:)?(\w+)>", r"{\1}", str(tile_url.pattern))
                initkwargs["tile_url"] = f"/{route.lstrip('/')}"
            else:
                initkwargs["tile_url"] = tile_url
        elif cls.tile_url is None:
            initkwargs["tile_url"] = BaseVectorTileView.get_default_url_pattern()

        return path(
            f"{prefix}/{filename}",
            cls.as_view(**initkwargs),
            name=url_name,
        )

    def get_tilejson(
        self, tile_url: str | None, version: str = "3.0.0"
    ) -> dict[str, Any]:
        # https://github.com/mapbox/tilejson-spec/tree/master/3.0.0
        layers = self.get_layers()
        min_zoom = self.get_min_zoom(layers=layers)
        max_zoom = self.get_max_zoom(layers=layers)
        self.validate_zoom(min_zoom=min_zoom, max_zoom=max_zoom)
        return {
            "tilejson": version,
            "name": self.get_name(),
            "description": self.get_description(),
            "legend": self.get_legend(),
            "attribution": self.get_attribution(),
            "tiles": self.get_tile_urls(tile_url),
            "minzoom": min_zoom,
            "maxzoom": max_zoom,
            "fillzoom": self.get_fill_zoom(),
            "bounds": self.get_bounds(),
            "center": self.get_center(),
            "scheme": self.get_scheme(),
            "version": self.get_version(),
            "vector_layers": [layer.get_tilejson_vector_layer() for layer in layers],
        }


class BaseVectorTileView(BaseVectorView):
    """Base mixin to handle vector tile in a django View"""

    content_type: str | None = None
    invalid_tile_status: int = 400

    def get_content_type(self) -> str:
        return self.content_type or app_settings.VECTOR_TILES_CONTENT_TYPE

    @classmethod
    def validate_tile_coordinates(cls, z: int, x: int, y: int) -> bool:
        """Return True if (z, x, y) are valid XYZ tile coordinates."""
        if not (0 <= z <= 30):
            return False
        max_coord = (1 << z) - 1
        return 0 <= x <= max_coord and 0 <= y <= max_coord

    def get_layer_tiles(self, z: int, x: int, y: int) -> bytes:
        layers = self.get_layers()
        if not layers:
            msg = "No layers defined"
            raise ImproperlyConfigured(msg)

        batched_by_db: dict[str, list[tuple[str, list[Any]]]] = {}
        parts: list[bytes] = []
        for layer in layers:
            can_batch = getattr(layer, "can_batch_tile_sql", None)
            if callable(can_batch) and can_batch():
                tile_sql = layer.get_tile_sql(x, y, z)
                if tile_sql is not None:
                    sql, params, db_alias = tile_sql
                    batched_by_db.setdefault(db_alias, []).append((sql, params))
            else:
                parts.append(layer.get_tile(x, y, z))

        for db_alias, queries in batched_by_db.items():
            combined_sql = " || ".join(
                f"COALESCE(({sql}), ''::bytea)" for sql, _ in queries
            )
            combined_params = [param for _, params in queries for param in params]
            with connections[db_alias].cursor() as cursor:
                cursor.execute(f"SELECT {combined_sql}", params=combined_params)
                row = cursor.fetchone()[0]
                if row:
                    parts.append(bytes(row))

        return b"".join(parts)

    def get_content_status(self, z: int, x: int, y: int) -> tuple[bytes, int]:
        if not self.validate_tile_coordinates(z, x, y):
            return b"", self.invalid_tile_status
        content = self.get_layer_tiles(z, x, y)
        return (content, 200) if content else (content, 204)

    def get_base_url(self) -> None:
        pass

    @classmethod
    def get_default_url_pattern(cls) -> str:
        return "{z}/{x}/{y}"

    @classmethod
    def get_default_url_matrix(cls) -> str:
        pattern = cls.get_default_url_pattern()
        return f"{pattern.replace('{z}', '<int:z>').replace('{x}', '<int:x>').replace('{y}', '<int:y>')}"

    @classmethod
    def get_url(
        cls, prefix: str | None = None, url_name: str | None = None
    ) -> URLPattern:
        """Generate URL to serve vector tiles with required parameters"""
        return path(
            f"{prefix or cls.get_default_prefix_tiles_url()}/{cls.get_default_url_matrix()}",
            cls.as_view(),
            name=url_name,
        )
