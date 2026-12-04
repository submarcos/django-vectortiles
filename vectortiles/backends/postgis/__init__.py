from __future__ import annotations

from typing import TYPE_CHECKING, Any

from django.contrib.gis.db.models.functions import Transform
from django.core.exceptions import FieldDoesNotExist
from django.db import connections
from django.db.models import F

from vectortiles.backends import BaseVectorLayerMixin
from vectortiles.backends.postgis.functions import (
    AsMVTGeom,
    SimplifyPreserveTopology,
    TileEnvelope,
)

if TYPE_CHECKING:
    from django.db.models import QuerySet


class VectorLayer(BaseVectorLayerMixin):
    mvt_geom_name: str = "geom_prepared"

    def can_batch_tile_sql(self) -> bool:
        """Return True if this layer can be combined with other PostGIS layers in one query."""
        return type(self).get_tile is VectorLayer.get_tile

    def get_geom_srid(self, queryset: QuerySet[Any]) -> int | None:
        try:
            field = queryset.model._meta.get_field(self.get_geom_field())
        except FieldDoesNotExist:
            return None
        return getattr(field, "srid", None)

    def get_tile_sql(self, x: int, y: int, z: int) -> tuple[str, list[Any], str] | None:
        """Return (sql, params, db_alias) for this layer's ST_AsMVT query, or None if out of zoom."""
        if not self.check_in_zoom_levels(z):
            return None
        features = self.get_vector_tile_queryset(z, x, y)
        geom_field = self.get_geom_field()
        tile_extent = self.get_tile_extent()
        tile_buffer = self.get_tile_buffer()
        clip_geom = self.get_clip_geom()
        # filter features intersecting tile envelope (including buffer margin)
        margin = tile_buffer / tile_extent if tile_buffer else None
        spatial_lookup = self.get_spatial_lookup()
        filters = {
            f"{self.get_filter_geom_field()}__{spatial_lookup}": TileEnvelope(
                z, x, y, margin=margin
            )
        }
        features = features.filter(**filters)
        # avoid redundant ST_Transform when geometry is already stored in SRID 3857
        geom_expr = (
            F(geom_field)
            if self.get_geom_srid(features) == 3857
            else Transform(geom_field, 3857)
        )
        simplify_tolerance = self.get_simplify_tolerance(z)
        if simplify_tolerance:
            geom_expr = SimplifyPreserveTopology(geom_expr, simplify_tolerance)
        # annotate prepared geometry for MVT
        features = features.annotate(
            **{
                self.mvt_geom_name: AsMVTGeom(
                    geom_expr,
                    TileEnvelope(z, x, y),
                    tile_extent,
                    tile_buffer,
                    clip_geom,
                )
            }
        )
        tile_fields = tuple(self.get_tile_fields())
        id_field = self.get_id_field()
        fields = tile_fields + (self.mvt_geom_name,)
        if id_field and id_field not in fields:
            fields = (id_field,) + fields
        # limit feature number if limit provided
        limit = self.get_queryset_limit()
        if limit:
            if spatial_lookup == "bboverlaps":
                features = features.filter(**{f"{self.mvt_geom_name}__isnull": False})
            features = features[:limit]
        elif self.clear_ordering and not features.query.order_by:
            features = features.order_by()
        # keep values to include in tile (extra included_fields + geometry)
        features = features.values(*fields)
        # generate MVT
        sql, params = features.query.get_compiler(using=features.db).as_sql()
        mvt_args: list[Any] = [self.get_id(), tile_extent, self.mvt_geom_name]
        if id_field:
            mvt_sql = (
                f"SELECT ST_ASMVT(subquery.*, %s, %s, %s, %s) FROM ({sql}) as subquery"
            )
            mvt_args.append(id_field)
        else:
            mvt_sql = (
                f"SELECT ST_ASMVT(subquery.*, %s, %s, %s) FROM ({sql}) as subquery"
            )
        return mvt_sql, [*mvt_args, *params], features.db

    def get_tile(self, x: int, y: int, z: int) -> bytes:
        tile_sql = self.get_tile_sql(x, y, z)
        if tile_sql is None:
            return b""
        sql, params, db_alias = tile_sql
        with connections[db_alias].cursor() as cursor:
            cursor.execute(sql, params=params)
            row = cursor.fetchone()[0]
            # psycopg2 returns memoryview, psycopg returns bytes
            return bytes(row) if row else b""
