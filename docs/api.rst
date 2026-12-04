=============
API Reference
=============

Vector Layers
*************

.. py:class:: vectortiles.VectorLayer

   Alias dynamically imported from ``VECTOR_TILES_BACKEND`` (defaults to ``vectortiles.backends.postgis.VectorLayer``). Inherits from ``BaseVectorLayerMixin``.

.. py:class:: vectortiles.backends.BaseVectorLayerMixin

   Base class for defining a vector tile layer backed by a GeoDjango model or queryset.

   .. py:attribute:: model
      :type: type[django.db.models.Model] | None

      GeoDjango model class used when ``queryset`` is not set.

   .. py:attribute:: queryset
      :type: django.db.models.QuerySet | None

      Explicit queryset for the layer. Takes precedence over ``model``.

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

   .. py:attribute:: id_field
      :type: str | None

      Optional integer field name used as MVT feature ID (PostGIS ``ST_AsMVT`` ``feature_id_name`` and ``mapbox_vector_tile``). Defaults to ``None``.

   .. py:attribute:: tile_fields
      :type: tuple[str, ...] | None

      Model fields or annotations to include as feature properties inside each tile.

   .. py:attribute:: layer_fields
      :type: dict[str, str] | None

      TileJSON ``fields`` dictionary describing property names and types/descriptions.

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

      Return the base queryset for the layer.

   .. py:method:: get_vector_tile_queryset(z, x, y)

      Hook receiving tile coordinates ``(z, x, y)`` to customize filtering or annotations per zoom level. Delegates to ``get_queryset()`` by default.

   .. py:method:: get_tile(x, y, z)

      Generate and return the encoded MVT layer as ``bytes`` (or ``b""`` if empty / out of zoom range).

Views & Mixins
**************

.. py:class:: vectortiles.views.MVTView

   Django ``View`` combining ``BaseVectorTileView`` and ``django.views.View`` to serve vector tiles. Returns HTTP ``200`` when non-empty and ``204`` when empty.

   .. py:attribute:: layer_classes
      :type: list[type[BaseVectorLayerMixin]] | None

      List of ``VectorLayer`` subclasses to include in each tile.

   .. py:attribute:: layers
      :type: list[BaseVectorLayerMixin] | None

      Explicit list of instantiated ``VectorLayer`` objects.

   .. py:attribute:: prefix_url
      :type: str | None

      URL prefix used by ``get_url()``. Defaults to the lowercase class name.

   .. py:method:: get_url(prefix=None, url_name=None)
      :classmethod:

      Build a Django ``URLPattern`` serving ``<prefix>/<int:z>/<int:x>/<int:y>``.

.. py:class:: vectortiles.views.TileJSONView

   Django ``View`` combining ``BaseTileJSONView`` and ``django.views.View`` to serve a TileJSON 3.0.0 ``JsonResponse``.

Django REST Framework
*********************

.. py:class:: vectortiles.rest_framework.views.TileJSONAPIView

   DRF ``APIView`` combining ``BaseTileJSONView`` and ``rest_framework.views.APIView`` to serve TileJSON with DRF authentication, permissions, and renderers.

.. py:class:: vectortiles.rest_framework.views.MVTAPIView

   DRF ``APIView`` combining ``BaseVectorTileView`` and ``MVTRenderer``.

.. py:class:: vectortiles.rest_framework.renderers.MVTRenderer

   DRF binary renderer returning raw vector tile bytes with ``VECTOR_TILES_CONTENT_TYPE``.
