from __future__ import annotations

from typing import TYPE_CHECKING, Any

from django.core.exceptions import FieldDoesNotExist, ImproperlyConfigured
from django.db import models

if TYPE_CHECKING:
    from django.db.models import Model, QuerySet

_NUMERIC_FIELDS = (models.IntegerField, models.FloatField, models.DecimalField)


class BaseVectorLayerMixin:
    """
    Base Mixin to handle vector tile generation
    """

    model: type[Model] | None = None
    queryset: QuerySet[Any] | None = None
    queryset_limit: int | None = None  # if you want to limit feature number per tile

    id: str = ""  # id for data layer in vector tile
    description: str = ""
    min_zoom: int = 0
    max_zoom: int = 22
    geom_field: str = "geom"  # geom field to consider in qs
    filter_geom_field: str | None = (
        None  # optional indexed geom field used for spatial WHERE filter
    )
    spatial_lookup: str | None = (
        None  # defaults to "bboverlaps" when clip_geom=True, "intersects" otherwise
    )
    clear_ordering: bool = (
        True  # strip inherited Meta.ordering unless queryset_limit or order_by is set
    )
    simplify_tolerance: float | None = (
        None  # optional opt-in simplification tolerance in tile grid units (e.g. 2)
    )
    id_field: str | None = None  # optional integer field used as MVT feature id
    layer_fields: dict[str, str] | None = None  # fields description
    tile_fields: tuple[str, ...] | None = None  # other fields to include from qs
    tile_extent: int = 4096  # define tile extent
    tile_buffer: int = (
        256  # buffer around tiles (intersected polygon display without borders)
    )
    clip_geom: bool = True  # geometry clipped in tile

    def __init__(self, **kwargs: Any) -> None:
        for key, value in kwargs.items():
            setattr(self, key, value)

    def check_in_zoom_levels(self, z: int) -> bool:
        return self.get_min_zoom() <= z <= self.get_max_zoom()

    def get_id(self) -> str:
        return self.id

    def get_description(self) -> str:
        return self.description

    def get_min_zoom(self) -> int:
        return self.min_zoom

    def get_max_zoom(self) -> int:
        return self.max_zoom

    def get_geom_field(self) -> str:
        return self.geom_field

    def get_tile_extent(self) -> int:
        return self.tile_extent

    def get_tile_buffer(self) -> int:
        return self.tile_buffer

    def get_clip_geom(self) -> bool:
        return self.clip_geom

    def _infer_field_type(self, model: type[Model], field_name: str) -> str:
        try:
            field = model._meta.get_field(field_name)
        except FieldDoesNotExist:
            return "String"
        if isinstance(field, models.BooleanField):
            return "Boolean"
        if isinstance(field, _NUMERIC_FIELDS):
            return "Number"
        return "String"

    def get_geom_srid(self, queryset: QuerySet[Any]) -> int | None:
        try:
            field = queryset.model._meta.get_field(self.get_geom_field())
        except FieldDoesNotExist:
            return None
        return getattr(field, "srid", None)

    def get_layer_fields(self) -> dict[str, str]:
        if self.layer_fields is not None:
            return self.layer_fields
        id_field = self.get_id_field()
        prop_fields = tuple(f for f in self.get_tile_fields() if f != id_field)
        if not prop_fields:
            return {}
        model = self.model or (
            self.queryset.model if self.queryset is not None else None
        )
        if model is None:
            return {field_name: "String" for field_name in prop_fields}
        return {
            field_name: self._infer_field_type(model, field_name)
            for field_name in prop_fields
        }

    def get_tile_fields(self) -> tuple[str, ...]:
        return tuple(self.tile_fields) if self.tile_fields else ()

    def get_id_field(self) -> str | None:
        return self.id_field

    def get_filter_geom_field(self) -> str:
        return self.filter_geom_field or self.get_geom_field()

    def get_spatial_lookup(self) -> str:
        if self.spatial_lookup is not None:
            return self.spatial_lookup
        if self.get_queryset_limit():
            return "intersects"
        return "bboverlaps" if self.get_clip_geom() else "intersects"

    def get_tile_resolution(self, z: int) -> float:
        """Return WebMercator ground resolution (meters per tile grid unit) at zoom z."""
        return 40075016.68557849 / (self.get_tile_extent() * (1 << z))

    def get_simplify_tolerance(self, z: int) -> float | None:
        """Return simplification tolerance in WebMercator meters at zoom z, or None."""
        if self.simplify_tolerance:
            return self.get_tile_resolution(z) * self.simplify_tolerance
        return None

    def get_tilejson_vector_layer(self) -> dict[str, Any]:
        return {
            "id": self.get_id(),
            "description": self.get_description(),
            "fields": self.get_layer_fields(),
            "minzoom": self.get_min_zoom(),
            "maxzoom": self.get_max_zoom(),
        }

    @classmethod
    def get_bounds(cls, x: int, y: int, z: int) -> tuple[float, float, float, float]:
        """
        Get extent from xyz tile extent to 3857

        :param x: longitude coordinate tile
        :type x: int
        :param y: latitude coordinate tile
        :type y: int
        :param z: zoom level
        :type z: int

        :return: xmin, ymin, xmax, ymax in 3857 coordinate system
        :rtype: tuple
        """
        import mercantile

        return mercantile.xy_bounds(x, y, z)

    def get_queryset(self, *args: Any, **kwargs: Any) -> QuerySet[Any]:
        if self.queryset is not None:
            return self.queryset.all()
        if self.model is not None:
            return self.model.objects.all()
        msg = (
            f"{self.__class__.__name__} is missing a QuerySet. Define "
            f"{self.__class__.__name__}.model, {self.__class__.__name__}.queryset, "
            f"or override {self.__class__.__name__}.get_queryset()."
        )
        raise ImproperlyConfigured(msg)

    def get_vector_tile_queryset(self, *args: Any, **kwargs: Any) -> QuerySet[Any]:
        """Get feature queryset in tile dynamically"""
        return self.get_queryset(*args, **kwargs)

    def get_queryset_limit(self) -> int | None:
        """Get feature limit by tile dynamically"""
        return self.queryset_limit

    def get_tile(self, x: int, y: int, z: int) -> bytes:
        """
        Generate a mapbox vector tile as bytes

        :param x: longitude coordinate tile
        :type x: int
        :param y: latitude coordinate tile
        :type y: int
        :param z: zoom level
        :type z: int

        :return: Mapbox Vector Tile
        :rtype: bytes
        """
        raise NotImplementedError()
