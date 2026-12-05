from __future__ import annotations

from typing import Any

import mapbox_vector_tile
from django.contrib.gis.db.models.functions import Intersection, Transform
from django.contrib.gis.geos import Polygon
from django.db.models import F

from vectortiles.backends import BaseVectorLayerMixin

WEBMERCATOR_MAX: float = 20037508.342789244


class VectorLayer(BaseVectorLayerMixin):
    def get_tile(self, x: int, y: int, z: int) -> bytes:
        if not self.check_in_zoom_levels(z):
            return b""

        features = self.get_vector_tile_queryset(z, x, y)
        geom_field = self.get_geom_field()
        tile_extent = self.get_tile_extent()
        tile_buffer = self.get_tile_buffer()
        clip_geom = self.get_clip_geom()

        # get tile coordinates from x, y and z
        west, south, east, north = self.get_bounds(x, y, z)
        buffer_size = (east - west) * (tile_buffer / tile_extent)
        clip_bbox = Polygon.from_bbox(
            (
                max(-WEBMERCATOR_MAX, west - buffer_size),
                max(-WEBMERCATOR_MAX, south - buffer_size),
                min(WEBMERCATOR_MAX, east + buffer_size),
                min(WEBMERCATOR_MAX, north + buffer_size),
            )
        )
        clip_bbox.srid = 3857

        filters = {f"{self.get_filter_geom_field()}__intersects": clip_bbox}
        features = features.filter(**filters)
        # limit feature number if limit provided
        limit = self.get_queryset_limit()
        if limit:
            features = features[:limit]
        elif self.clear_ordering and not features.query.order_by:
            features = features.order_by()

        geom_expr = (
            F(geom_field)
            if self.get_geom_srid(features) == 3857
            else Transform(geom_field, 3857)
        )
        features = features.annotate(
            clipped=(Intersection(geom_expr, clip_bbox) if clip_geom else geom_expr)
        )
        id_field = self.get_id_field()
        prop_fields = tuple(key for key in self.get_tile_fields() if key != id_field)
        value_fields = ("clipped", *prop_fields, *((id_field,) if id_field else ()))
        simplify_tolerance = self.get_simplify_tolerance(z)
        tile_features: list[dict[str, Any]] = []
        for row in features.values(*value_fields):
            geom = row["clipped"]
            if geom is not None and not geom.empty:
                if simplify_tolerance:
                    geom = geom.simplify(simplify_tolerance, preserve_topology=True)
                if not geom.empty:
                    feat: dict[str, Any] = {
                        "geometry": bytes(geom.wkb),
                        "properties": {key: row[key] for key in prop_fields},
                    }
                    if id_field:
                        feat["id"] = row[id_field]
                    tile_features.append(feat)
        if tile_features:
            tile = {
                "name": self.get_id(),
                "features": tile_features,
            }
            return (
                mapbox_vector_tile.encode(
                    tile,
                    default_options={
                        "quantize_bounds": (west, south, east, north),
                        "extents": tile_extent,
                    },
                )
                or b""
            )
        return b""
