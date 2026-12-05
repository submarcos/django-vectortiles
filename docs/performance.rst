=================
Performance Guide
=================

Generating vector tiles dynamically from PostGIS is fast when queries are structured to leverage spatial indexes and avoid unnecessary work.

1. Fast GiST bounding-box filtering by default (``spatial_lookup``)
*******************************************************************

Following PostGIS ``ST_AsMVT`` best practices, ``VectorLayer`` defaults to ``bboverlaps`` (pure GiST ``&&`` operator) when ``clip_geom = True`` and ``queryset_limit`` is not set, and falls back to ``intersects`` (``ST_Intersects``) when ``clip_geom = False`` or ``queryset_limit`` is set (avoiding duplicate ``ST_AsMVTGeom`` evaluation in the ``WHERE`` clause).

With ``clip_geom = True``, ``ST_AsMVTGeom`` already performs fast rectangular clipping and returns ``NULL`` for out-of-tile geometries (ignored by ``ST_AsMVT``), avoiding a redundant exact GEOS ``ST_Intersects`` check in the ``WHERE`` clause. If you explicitly set ``spatial_lookup = "bboverlaps"`` together with ``queryset_limit``, ``django-vectortiles`` automatically filters out ``NULL`` prepared geometries before slicing so empty geometries do not consume the limit quota.

If a layer contains very large diagonal or non-subdivided ``MultiPolygon`` / ``MultiLineString`` geometries stored in a non-3857 SRID (where bounding-box false positives would trigger expensive ``ST_Transform`` calls), consider subdividing them with ``ST_Subdivide`` or explicitly overriding ``spatial_lookup = "intersects"``:

.. code-block:: python

    from vectortiles import VectorLayer


    class HugeRegionVectorLayer(VectorLayer):
        model = Region
        id = "regions"
        spatial_lookup = "intersects"

2. Keep GiST index usage with ``filter_geom_field``
***************************************************

If ``geom_field`` points to a computed annotation (such as ``Centroid("geom")``), filtering directly on ``centroid__intersects`` prevents PostgreSQL from using the GiST index on ``geom`` and triggers a full table scan.

Set ``filter_geom_field = "geom"`` so the ``WHERE`` clause uses your indexed geometry column while ``ST_AsMVTGeom`` renders the computed annotation:

.. code-block:: python

    from django.contrib.gis.db.models.functions import Centroid
    from vectortiles import VectorLayer


    class CityCentroidVectorLayer(VectorLayer):
        queryset = City.objects.annotate(centroid=Centroid("geom"))
        geom_field = "centroid"
        filter_geom_field = "geom"  # preserves GiST index on City.geom
        id = "city_centroids"
        tile_fields = ("name",)

For very large tables, consider storing the centroid in a Django 5+ ``GeneratedField`` with a dedicated GiST index.

3. Automatic stripping of inherited ``Meta.ordering`` (``clear_ordering``)
**************************************************************************

If your Django model defines ``Meta.ordering`` (e.g. ``ordering = ("id",)``), sorting thousands of features per tile inside the MVT subquery is usually unnecessary. By default, ``clear_ordering = True`` automatically strips inherited ``Meta.ordering`` while preserving:

* any explicit ``.order_by(...)`` call on your queryset (for instance, z-ordering roads by priority), and
* ordering when ``queryset_limit`` is set.

If you explicitly want to keep ``Meta.ordering`` without setting ``queryset_limit``, opt out with ``clear_ordering = False``:

.. code-block:: python

    class OrderedBuildingVectorLayer(VectorLayer):
        model = Building
        id = "buildings"
        clear_ordering = False

4. Opt-in geometry simplification by zoom level (``simplify_tolerance``)
************************************************************************

At low/medium zoom levels (typically ``z <= 12``), simplifying high-vertex linear or organic polygon layers (trails, rivers, forests, natural reserves) before ``ST_AsMVTGeom`` significantly reduces tile byte size.

Set ``simplify_tolerance`` (expressed in **tile grid units**, e.g. ``2`` out of ``4096`` = 0.25 screen pixel on a 512px tile) to automatically apply topology-preserving simplification scaled to ``get_tile_resolution(z)`` (``ST_SimplifyPreserveTopology`` on PostGIS, GEOS ``simplify(preserve_topology=True)`` on Python backend):

.. code-block:: python

    from vectortiles import VectorLayer


    class RiverVectorLayer(VectorLayer):
        model = River
        id = "rivers"
        simplify_tolerance = 2  # automatically scaled by zoom via get_tile_resolution(z)

Or override ``get_simplify_tolerance(z)`` to simplify only below a zoom threshold:

.. code-block:: python

    class TrailVectorLayer(VectorLayer):
        model = Trail
        id = "trails"

        def get_simplify_tolerance(self, z):
            return self.get_tile_resolution(z) * 2 if z < 12 else None

.. note::

    Simplification is **opt-in** (``simplify_tolerance = None`` by default) because ``ST_AsMVTGeom`` already quantizes geometries to the tile grid, and per-feature simplification can introduce slivers between adjacent polygons (such as administrative boundaries or parcels) or add unnecessary CPU overhead on point layers. If you prefer ``ST_Simplify`` instead of ``ST_SimplifyPreserveTopology``, both expressions are exported in ``vectortiles.backends.postgis.functions``.

5. Additional PostGIS tips
**************************

* **Always set appropriate ``min_zoom`` / ``max_zoom``** per layer to match your map style.
* **Store geometries in SRID 3857** when tiles are the primary consumer so ``ST_Transform`` is skipped automatically.
* **Include only needed ``tile_fields``** — avoid passing raw ``JSONField`` columns directly; extract specific keys via ``KeyTextTransform`` / ``Cast`` annotations.
* **Watch out for duplicate column names** when using foreign-key lookups in ``tile_fields`` (e.g. ``("name", "layer__name")``); alias them via ``annotate(layer_name=F("layer__name"))`` so ``ST_AsMVT(subquery.*, ...)`` receives unique column names.
