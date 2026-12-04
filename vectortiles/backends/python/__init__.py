import mapbox_vector_tile
from django.contrib.gis.db.models.functions import Intersection, Transform
from django.contrib.gis.geos import Polygon

from vectortiles.backends import BaseVectorLayerMixin

WEBMERCATOR_MAX = 20037508.342789244


class VectorLayer(BaseVectorLayerMixin):
    def get_tile(self, x, y, z):
        if not self.check_in_zoom_levels(z):
            return b""

        features = self.get_vector_tile_queryset(z, x, y)

        # get tile coordinates from x, y and z
        west, south, east, north = self.get_bounds(x, y, z)
        buffer_size = (east - west) * (self.tile_buffer / self.tile_extent)
        clip_bbox = Polygon.from_bbox(
            (
                max(-WEBMERCATOR_MAX, west - buffer_size),
                max(-WEBMERCATOR_MAX, south - buffer_size),
                min(WEBMERCATOR_MAX, east + buffer_size),
                min(WEBMERCATOR_MAX, north + buffer_size),
            )
        )
        clip_bbox.srid = 3857

        filters = {f"{self.geom_field}__intersects": clip_bbox}
        features = features.filter(**filters)
        # limit feature number if limit provided
        limit = self.get_queryset_limit()
        if limit:
            features = features[:limit]
        features = features.annotate(
            clipped=(
                Intersection(Transform(self.geom_field, 3857), clip_bbox)
                if self.clip_geom
                else Transform(self.geom_field, 3857)
            )
        )
        tile_fields = self.get_tile_fields()
        tile_features = [
            {
                "geometry": bytes(row["clipped"].wkb),
                "properties": {key: row[key] for key in tile_fields},
            }
            for row in features.values("clipped", *tile_fields)
            if row["clipped"] is not None and not row["clipped"].empty
        ]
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
                        "extents": self.tile_extent,
                    },
                )
                or b""
            )
        return b""
