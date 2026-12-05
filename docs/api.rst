=============
API Reference
=============

Vector Layers
*************

.. py:class:: vectortiles.VectorLayer

   Alias lazily imported from ``VECTOR_TILES_BACKEND`` (defaults to ``vectortiles.backends.postgis.VectorLayer``). Inherits from ``BaseVectorLayerMixin``.

.. py:class:: vectortiles.backends.BaseVectorLayerMixin

   Base class for defining a vector tile layer backed by a GeoDjango model or queryset.
   Accepts arbitrary keyword arguments in ``__init__(**kwargs)`` (for example, ``request=request`` passed via ``BaseVectorView.get_layer_class_kwargs()``).

   .. py:attribute:: model
      :type: type[django.db.models.Model] | None

      GeoDjango model class used when ``queryset`` is not set.

   .. py:attribute:: queryset
      :type: django.db.models.QuerySet | None

      Explicit queryset for the layer (cloned via ``.all()``). Takes precedence over ``model``.

   .. py:attribute:: queryset_limit
      :type: int | None

      Optional maximum number of features included per tile.

   .. py:attribute:: id
      :type: str

      Layer identifier embedded in the MVT protobuf and TileJSON ``vector_layers``.

   .. py:attribute:: description
      :type: str

      Human-readable layer description exposed in TileJSON.

   .. py:attribute:: min_zoom
      :type: int

      Minimum zoom level (inclusive) for this layer. Defaults to ``0``.

   .. py:attribute:: max_zoom
      :type: int

      Maximum zoom level (inclusive) for this layer. Defaults to ``22``.

   .. py:attribute:: geom_field
      :type: str

      Name of the geometry field or geometry annotation on the queryset. Defaults to ``"geom"``.

   .. py:attribute:: filter_geom_field
      :type: str | None

      Optional indexed geometry field used for the spatial ``WHERE`` filter while rendering an annotation in ``geom_field`` (e.g. ``Centroid("geom")``). Defaults to ``None`` (falls back to ``geom_field``).

   .. py:attribute:: spatial_lookup
      :type: str | None

      GeoDjango spatial lookup used in the PostGIS backend (e.g. ``"bboverlaps"`` or ``"intersects"``). Defaults to ``None``: uses ``"bboverlaps"`` when ``clip_geom=True`` and ``queryset_limit`` is unset, and ``"intersects"`` otherwise.

   .. py:attribute:: clear_ordering
      :type: bool

      When ``True`` (default), strips inherited ``Meta.ordering`` unless ``queryset_limit`` or an explicit ``.order_by(...)`` is present on the queryset.

   .. py:attribute:: simplify_tolerance
      :type: float | None

      Optional opt-in geometry simplification tolerance expressed in tile grid units (e.g. ``2``), automatically scaled by ``get_tile_resolution(z)``. Defaults to ``None``.

   .. py:attribute:: id_field
      :type: str | None

      Optional integer field name used as MVT feature ID (PostGIS ``ST_AsMVT`` ``feature_id_name`` and ``mapbox_vector_tile``). Defaults to ``None``.

   .. py:attribute:: tile_fields
      :type: tuple[str, ...] | None

      Model fields or annotations to include as feature properties inside each tile.

   .. py:attribute:: layer_fields
      :type: dict[str, str] | None

      TileJSON ``fields`` dictionary describing property names and types/descriptions. When ``None`` and ``tile_fields`` is set, field types (``"String"``, ``"Number"``, ``"Boolean"``) are automatically inferred from the Django model.

   .. py:attribute:: tile_extent
      :type: int

      Coordinate grid extent of the generated vector tile. Defaults to ``4096``.

   .. py:attribute:: tile_buffer
      :type: int

      Buffer size around the tile border (in tile extent units). Defaults to ``256``.

   .. py:attribute:: clip_geom
      :type: bool

      Whether geometries are clipped to the tile (+ buffer) extent. Defaults to ``True``.

   .. py:method:: get_queryset(*args, **kwargs)

      Return the base queryset for the layer. Raises ``ImproperlyConfigured`` if neither ``queryset`` nor ``model`` is set.

   .. py:method:: get_vector_tile_queryset(z, x, y)

      Hook receiving tile coordinates ``(z, x, y)`` to customize filtering or annotations per zoom level. Delegates to ``get_queryset()`` by default.

   .. py:method:: get_tile_resolution(z)

      Return WebMercator ground resolution (meters per tile grid unit) at zoom ``z``.

   .. py:method:: get_simplify_tolerance(z)

      Return simplification tolerance in WebMercator meters at zoom ``z``, or ``None``.

   .. py:method:: get_tile(x, y, z)

      Generate and return the encoded MVT layer as ``bytes`` (or ``b""`` if empty / out of zoom range).

PostGIS Backend & Functions
***************************

.. py:class:: vectortiles.backends.postgis.VectorLayer

   PostGIS 3.1+ backend using ``ST_TileEnvelope``, ``ST_AsMVTGeom``, and ``ST_AsMVT``.

   .. py:attribute:: mvt_geom_name
      :type: str

      Internal annotation column name passed to ``ST_AsMVT``. Defaults to ``"geom_prepared"``.

   .. py:method:: get_tile_sql(x, y, z)

      Return ``(sql, params, db_alias)`` for this layer's ``ST_AsMVT`` query, or ``None`` if out of zoom range.

   .. py:method:: can_batch_tile_sql()

      Return ``True`` when the layer can be batched with other PostGIS layers sharing the same database alias into a single SQL query.

.. py:class:: vectortiles.backends.postgis.functions.TileEnvelope(z, x, y, *, margin=None)

   GeoDjango ``Func`` wrapping PostGIS ``ST_TileEnvelope(z, x, y[, margin => ...])`` with ``SRID=3857``.

.. py:class:: vectortiles.backends.postgis.functions.AsMVTGeom

   GeoDjango ``GeoFunc`` wrapping PostGIS ``ST_AsMVTGeom``.

.. py:class:: vectortiles.backends.postgis.functions.MakeEnvelope

   GeoDjango ``Func`` wrapping PostGIS ``ST_MakeEnvelope``.

.. py:class:: vectortiles.backends.postgis.functions.Simplify

   GeoDjango ``GeomOutputGeoFunc`` wrapping PostGIS ``ST_Simplify``.

.. py:class:: vectortiles.backends.postgis.functions.SimplifyPreserveTopology

   GeoDjango ``GeomOutputGeoFunc`` wrapping PostGIS ``ST_SimplifyPreserveTopology``.

Views & Mixins
**************

.. py:class:: vectortiles.views.MVTView

   Django ``View`` combining ``BaseVectorTileView`` and ``django.views.View`` to serve vector tiles. Returns HTTP ``200`` when non-empty, ``204`` when empty, and ``400`` (``invalid_tile_status``) on invalid coordinates.

   .. py:attribute:: layer_classes
      :type: Sequence[type[BaseVectorLayerMixin]] | None

      Sequence of ``VectorLayer`` subclasses to include in each tile.

   .. py:attribute:: layers
      :type: Sequence[BaseVectorLayerMixin] | None

      Explicit sequence of instantiated ``VectorLayer`` objects.

   .. py:attribute:: prefix_url
      :type: str | None

      URL prefix used by ``get_url()``. Defaults to the lowercase class name.

   .. py:attribute:: invalid_tile_status
      :type: int

      HTTP status code returned on out-of-bounds ``(z, x, y)`` tile coordinates. Defaults to ``400``.

   .. py:method:: get_content_type()

      Return ``self.content_type`` or ``VECTOR_TILES_CONTENT_TYPE`` dynamically from Django settings.

   .. py:method:: validate_tile_coordinates(z, x, y)
      :classmethod:

      Validate that ``0 <= z <= 30`` and ``0 <= x, y < 2**z``.

   .. py:method:: get_url(prefix=None, url_name=None)
      :classmethod:

      Build a Django ``URLPattern`` serving ``<prefix>/<int:z>/<int:x>/<int:y>``.

.. py:class:: vectortiles.views.TileJSONView

   Django ``View`` combining ``BaseTileJSONView`` and ``django.views.View`` to serve a TileJSON 3.0.0 ``JsonResponse``.

   .. py:attribute:: tile_url
      :type: str | None

      Tile URL template (e.g. ``"/cities/{z}/{x}/{y}"``). Automatically defaults to relative ``"{z}/{x}/{y}"`` when registered via ``get_url()``.

   .. py:attribute:: tilejson_filename
      :type: str

      Filename used by ``get_url()``. Defaults to ``"tiles.json"``.

   .. py:method:: validate_zoom(min_zoom=None, max_zoom=None)

      Validate ``min_zoom`` and ``max_zoom`` bounds according to TileJSON 3.0.0.

   .. py:method:: get_url(prefix=None, tile_url=None, url_name=None, filename=None)
      :classmethod:

      Build a Django ``URLPattern`` serving ``<prefix>/<filename>``.

Django REST Framework
*********************

.. py:class:: vectortiles.rest_framework.views.TileJSONAPIView

   DRF ``APIView`` combining ``BaseTileJSONView`` and ``rest_framework.views.APIView`` to serve TileJSON with DRF authentication, permissions, and renderers.

.. py:class:: vectortiles.rest_framework.views.MVTAPIView

   DRF ``APIView`` combining ``BaseVectorTileView`` and ``MVTRenderer``.

.. py:class:: vectortiles.rest_framework.renderers.MVTRenderer

   DRF binary renderer returning raw vector tile bytes with ``VECTOR_TILES_CONTENT_TYPE``.
