=========
Changelog
=========

2.0.0        (2026-12-05)
-------------------------

**Quality & Packaging**

  - Add Python 3.11+ type annotations across ``vectortiles`` and ship the PEP 561 ``py.typed`` marker.
  - Modernize ``pyproject.toml`` (replace ``flake8``/``isort``/``black`` with ``ruff``, add ``[project.urls]``, include ``LICENSE`` and ``py.typed`` in sdist).
  - Enforce 100% test coverage (``--fail-under=100``) in CI.

**Documentation**

  - Fix outdated v0.x examples in ``docs/usage.rst`` (dynamic related model view, DRF ``MVTAPIView`` / ``ModelViewSet``, MapLibre GL JS v5).
  - Complete the ``Cache policy`` section and add ``Settings`` and ``API Reference`` documentation pages.
  - Update requirements and typos across ``README.md``, ``docs/installation.rst``, and ``docs/development.rst``.

**Bugfixes**

  - Exclude ``id_field`` from auto-inferred TileJSON ``layer_fields`` so TileJSON matches emitted MVT feature properties.
  - Ensure ``BaseVectorLayerMixin.get_tile_fields()`` always returns a ``tuple`` (even when ``tile_fields`` is defined as a ``list``).
  - Fix buffer size calculation in the Python backend (including ``tile_buffer = 0``), apply the buffer to the spatial filter with a clamped rectangular envelope, use ``values()`` instead of hydrating full model instances, and safely ignore empty clipped geometries.
  - Validate ``(z, x, y)`` tile coordinates in ``BaseVectorTileView`` and return HTTP ``400`` (configurable via ``invalid_tile_status``) on out-of-bounds requests without hitting the database.
  - Fix ``BaseTileJSONView.get_max_zoom()`` returning the minimum instead of the maximum zoom level across layers.
  - Defer ``BaseTileJSONView`` zoom validation from ``__init__()`` to ``get_tilejson()`` / ``validate_zoom()`` so ``as_view()`` kwargs and request-dependent ``get_layers()`` work properly, and evaluate ``get_layers()`` only once per TileJSON request.
  - Make ``BaseTileJSONView.bounds`` an immutable tuple.
  - Fix missing ``get_url`` method (#56).

**Enhancements**

  - Align Python backend parity with PostGIS backend: support ``filter_geom_field``, ``clear_ordering``, ``simplify_tolerance``, and skipping redundant ``ST_Transform`` on ``SRID=3857`` geometries.
  - Default ``get_spatial_lookup()`` to ``"intersects"`` when ``queryset_limit`` is set (avoiding duplicate ``ST_AsMVTGeom`` evaluation).

  - Read ``VECTOR_TILES_*`` settings dynamically via PEP 562 module ``__getattr__`` (full ``@override_settings`` support) and lazily load ``vectortiles.VectorLayer``.
  - Add missing getters on ``BaseVectorLayerMixin`` (``get_geom_field()``, ``get_tile_extent()``, ``get_tile_buffer()``, ``get_clip_geom()``), accept ``**kwargs`` in ``__init__()``, clone ``self.queryset.all()`` in ``get_queryset()``, and raise ``ImproperlyConfigured`` when model/queryset or layers are missing.
  - Auto-infer TileJSON ``fields`` types from Django model fields when ``layer_fields`` is not explicitly provided.
  - Add ``TileJSONAPIView`` in ``vectortiles.rest_framework.views``.
  - Add ``spatial_lookup`` (defaults to ``"bboverlaps"`` for pure GiST ``&&`` filtering when ``clip_geom=True``, and ``"intersects"`` when ``clip_geom=False``), ``filter_geom_field`` (to keep GiST index usage when ``geom_field`` is an annotation), ``clear_ordering = True`` by default (strips inherited ``Meta.ordering`` while preserving explicit ``.order_by()`` and ``queryset_limit``), ``get_tile_resolution(z)``, and opt-in ``simplify_tolerance`` / ``get_simplify_tolerance(z)`` (PostGIS ``ST_SimplifyPreserveTopology``) on ``BaseVectorLayerMixin``.
  - Export ``Simplify`` and ``SimplifyPreserveTopology`` GeoDjango expressions in ``vectortiles.backends.postgis.functions``.
  - Add a dedicated PostGIS performance guide (``docs/performance.rst``).
  - Combine multiple PostGIS ``VectorLayer`` classes sharing the same database alias into a single SQL query via ``COALESCE(..., ''::bytea) || ...`` in ``BaseVectorTileView.get_layer_tiles()``, while preserving fallback to ``get_tile()`` for custom overrides and non-PostGIS backends.
  - Add ``id_field`` (and ``get_id_field()``) on ``BaseVectorLayerMixin`` to populate MVT feature IDs via PostGIS ``ST_AsMVT(..., feature_id_name)`` and ``mapbox_vector_tile`` (enables client-side ``setFeatureState`` in MapLibre / Mapbox GL JS).
  - Add ``TileEnvelope`` (``ST_TileEnvelope``) GeoDjango expression (PostGIS 3.1+) and use it in the PostGIS backend with ``margin`` matching ``tile_buffer / tile_extent`` so buffered features near tile edges are included.
  - Make ``mercantile`` an optional dependency (only required by the ``[python]`` backend extra), since PostGIS 3.1+ computes tile bounds natively with ``ST_TileEnvelope``.
  - Skip redundant ``ST_Transform(..., 3857)`` in the PostGIS backend when the model geometry field is already in ``SRID=3857``.
  - Make the internal MVT geometry annotation column configurable via ``mvt_geom_name`` (defaults to ``"geom_prepared"``).
  - Compile PostGIS SQL using ``features.query.get_compiler(using=features.db).as_sql()`` for multi-database compatibility.
  - Allow ``MakeEnvelope`` to accept 4 arguments (no SRID) and respect an explicit ``output_field``.


1.0.2        (2025-07-09)
-------------------------

**Enhancements**

  * Add python 3.13 and Django 5.2 in test matrix

**Bugfixes**

  - Fix python backend not loaded from settings and use with spatialite

1.0.1    (2024-11-04)
---------------------

**Bugfixes**

  - Fix `get_url` view method. Use class name in lower format as default prefix.


1.0.0    (2024-09-04)
---------------------

**Breaking changes**

  * Refactor PostGIS and Python (old named MapBox) backends usage. Use setting to set (default postgis)
  * No DetailView anymore. As Tile can have many layers, declare VectorLayer on MVTView (one or many).

**Enhancements**

  * Add compatibility to use with psycopg v3
  * Drop python 3.6 and Django 2.2, 3.2
  * Add python 3.11, 3.12 and Django 4.2, 5.0, 5.1

* Features

  * Native MVTRenderer for django-rest-framework

* Quality

  * Black-ified
  * iSort-ed

* Documentation

  * Add DRF and MapLibre examples


0.2.0       (2022-10-17)
------------------------

* Possibly breaking change:
  * Base Mixin method get_tile use now class attributes for extent / buffer or clip_geom. Remove this parameters in your sub class method if needed.

* Bug fixes:
  * Correct usage for vector_tile_extent / vector_tile_buffer and vector_tile_clip_geom
  * Clipped geom is now working for mapbox

* Support Python 3.10 and django 4.1
  

0.1.0       (2021-02-25)
------------------------

First beta release

* Add attribute to limit features in tile (unable to use a sliced queryset)


0.0.3       (2021-02-18)
------------------------

* Delete useless Envelope transformation because django implicitly transform on intersects lookup (thanks to StefanBrand)
* Avoid useless queryset evaluation in some cases (thanks to StefanBrand)


0.0.2       (2021-02-12)
------------------------

* Fix required 'fields' key in tilejson. Will be filled later
* Fix generated subquery to deal with DateField (thanks to StefanBrand)


0.0.1       (2020-10-22)
------------------------

# First Release

  * Generate Vector Tiles from django models
      * in python
      * with PostGIS
  * Generate associated TileJSON
  * Default views to handle Vector tiles and tilejson
 
