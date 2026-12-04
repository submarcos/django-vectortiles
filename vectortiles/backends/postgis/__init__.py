from django.contrib.gis.db.models.functions import Transform
from django.core.exceptions import FieldDoesNotExist
from django.db import connections
from django.db.models import F

from vectortiles.backends import BaseVectorLayerMixin
from vectortiles.backends.postgis.functions import AsMVTGeom, TileEnvelope


class VectorLayer(BaseVectorLayerMixin):
    mvt_geom_name = "geom_prepared"

    def get_geom_srid(self, queryset):
        try:
            field = queryset.model._meta.get_field(self.geom_field)
        except FieldDoesNotExist:
            return None
        return getattr(field, "srid", None)

    def get_tile(self, x, y, z):
        if not self.check_in_zoom_levels(z):
            return b""
        features = self.get_vector_tile_queryset(z, x, y)
        # filter features intersecting tile envelope (including buffer margin)
        margin = self.tile_buffer / self.tile_extent if self.tile_buffer else None
        filters = {
            f"{self.geom_field}__intersects": TileEnvelope(z, x, y, margin=margin)
        }
        features = features.filter(**filters)
        # avoid redundant ST_Transform when geometry is already stored in SRID 3857
        geom_expr = (
            F(self.geom_field)
            if self.get_geom_srid(features) == 3857
            else Transform(self.geom_field, 3857)
        )
        # annotate prepared geometry for MVT
        features = features.annotate(
            **{
                self.mvt_geom_name: AsMVTGeom(
                    geom_expr,
                    TileEnvelope(z, x, y),
                    self.tile_extent,
                    self.tile_buffer,
                    self.clip_geom,
                )
            }
        )
        fields = (
            self.get_tile_fields() + (self.mvt_geom_name,)
            if self.get_tile_fields()
            else (self.mvt_geom_name,)
        )
        # limit feature number if limit provided
        limit = self.get_queryset_limit()
        if limit:
            features = features[:limit]
        # keep values to include in tile (extra included_fields + geometry)
        features = features.values(*fields)
        # generate MVT
        sql, params = features.query.get_compiler(using=features.db).as_sql()
        with connections[features.db].cursor() as cursor:
            cursor.execute(
                f"SELECT ST_ASMVT(subquery.*, %s, %s, %s) FROM ({sql}) as subquery",
                params=[
                    self.get_id(),
                    self.tile_extent,
                    self.mvt_geom_name,
                    *params,
                ],
            )
            row = cursor.fetchone()[0]
            # psycopg2 returns memoryview, psycopg returns bytes
            return bytes(row) if row else b""
