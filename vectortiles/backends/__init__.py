class BaseVectorLayerMixin:
    """
    Base Mixin to handle vector tile generation
    """

    model = None
    queryset = None
    queryset_limit = None  # if you want to limit feature number per tile

    id = ""  # id for data layer in vector tile
    description = ""
    min_zoom = 0
    max_zoom = 22
    geom_field = "geom"  # geom field to consider in qs
    filter_geom_field = (
        None  # optional indexed geom field used for spatial WHERE filter
    )
    spatial_lookup = (
        None  # defaults to "bboverlaps" when clip_geom=True, "intersects" otherwise
    )
    clear_ordering = (
        True  # strip inherited Meta.ordering unless queryset_limit or order_by is set
    )
    simplify_tolerance = (
        None  # optional opt-in simplification tolerance in tile grid units (e.g. 2)
    )
    id_field = None  # optional integer field used as MVT feature id
    layer_fields = None  # fields description
    tile_fields = None  # other fields to include from qs
    tile_extent = 4096  # define tile extent
    tile_buffer = (
        256  # buffer around tiles (intersected polygon display without borders)
    )
    clip_geom = True  # geometry clipped in tile

    def check_in_zoom_levels(self, z):
        return self.get_min_zoom() <= z <= self.get_max_zoom()

    def get_id(self):
        return self.id

    def get_description(self):
        return self.description

    def get_min_zoom(self):
        return self.min_zoom

    def get_max_zoom(self):
        return self.max_zoom

    def get_layer_fields(self):
        return self.layer_fields or {}

    def get_tile_fields(self):
        return self.tile_fields or ()

    def get_id_field(self):
        return self.id_field

    def get_filter_geom_field(self):
        return self.filter_geom_field or self.geom_field

    def get_spatial_lookup(self):
        if self.spatial_lookup is not None:
            return self.spatial_lookup
        return "bboverlaps" if self.clip_geom else "intersects"

    def get_tile_resolution(self, z):
        """Return WebMercator ground resolution (meters per tile grid unit) at zoom z."""
        return 40075016.68557849 / (self.tile_extent * (1 << z))

    def get_simplify_tolerance(self, z):
        """Return simplification tolerance in WebMercator meters at zoom z, or None."""
        if self.simplify_tolerance:
            return self.get_tile_resolution(z) * self.simplify_tolerance
        return None

    def get_tilejson_vector_layer(self):
        return {
            "id": self.get_id(),
            "description": self.get_description(),
            "fields": self.get_layer_fields(),
            "minzoom": self.get_min_zoom(),
            "maxzoom": self.get_max_zoom(),
        }

    @classmethod
    def get_bounds(cls, x, y, z):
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

    def get_queryset(self, *args, **kwargs):
        if self.queryset is not None:
            return self.queryset
        return self.model.objects.all()

    def get_vector_tile_queryset(self, *args, **kwargs):
        """Get feature queryset in tile dynamically"""
        return self.get_queryset(*args, **kwargs)

    def get_queryset_limit(self):
        """Get feature limit by tile dynamically"""
        return self.queryset_limit

    def get_tile(self, x, y, z):
        """
        Generate a mapbox vector tile as bytearray

        :param x: longitude coordinate tile
        :type x: int
        :param y: latitude coordinate tile
        :type y: int
        :param z: zoom level
        :type z: int

        :return: Mapbox Vector Tile
        :rtype: bytearray
        """
        raise NotImplementedError()
