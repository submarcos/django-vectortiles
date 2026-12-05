from unittest.mock import MagicMock, patch

import mapbox_vector_tile
from django.contrib.gis.db.models import GeometryField
from django.contrib.gis.db.models.functions import Centroid
from django.contrib.gis.geos import GeometryCollection
from django.db import connection
from django.db.models import Value
from django.test import TestCase
from django.test.utils import CaptureQueriesContext

from test_vectortiles.test_app.models import Feature, Layer
from vectortiles.backends.postgis import VectorLayer as PostGISVectorLayer
from vectortiles.backends.python import VectorLayer as PythonVectorLayer


class BackendVectorLayerBaseTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.layer = Layer.objects.create(name="features")
        Feature.objects.create(
            name="feat1", geom="POINT(0 0)", layer=cls.layer, date="2020-07-07"
        )
        Feature.objects.create(
            name="feat2",
            geom="LINESTRING(0 0, 1 1)",
            layer=cls.layer,
            date="2020-08-08",
        )


class PostGISVectorLayerTestCase(BackendVectorLayerBaseTest):
    def test_returns_empty_bytes_when_zoom_out_of_range(self):
        class RestrictedZoomLayer(PostGISVectorLayer):
            model = Feature
            id = "features"
            min_zoom = 5
            max_zoom = 10

        layer = RestrictedZoomLayer()
        self.assertEqual(layer.get_tile(0, 0, 0), b"")
        self.assertEqual(layer.get_tile(0, 0, 11), b"")

    def test_returns_empty_bytes_when_no_features_intersect(self):
        class SimplePostGISLayer(PostGISVectorLayer):
            model = Feature
            id = "features"

        self.assertEqual(SimplePostGISLayer().get_tile(0, 0, 10), b"")

    def test_generates_tile_without_tile_fields_or_limit(self):
        class MinimalPostGISLayer(PostGISVectorLayer):
            model = Feature
            id = "features"
            tile_fields = None
            queryset_limit = None

        tile = MinimalPostGISLayer().get_tile(0, 0, 0)
        decoded = mapbox_vector_tile.decode(tile)
        self.assertEqual(len(decoded["features"]["features"]), 2)
        self.assertEqual(decoded["features"]["features"][0]["properties"], {})

    def test_respects_queryset_limit(self):
        class LimitedPostGISLayer(PostGISVectorLayer):
            model = Feature
            id = "features"
            tile_fields = ("name",)
            queryset_limit = 1

        tile = LimitedPostGISLayer().get_tile(0, 0, 0)
        decoded = mapbox_vector_tile.decode(tile)
        self.assertEqual(len(decoded["features"]["features"]), 1)
        self.assertEqual(
            decoded["features"]["features"][0]["properties"], {"name": "feat1"}
        )

    def test_includes_features_in_tile_buffer_margin(self):
        # Tile (x=0, y=0, z=1) covers lon [-180, 0], lat [0, 85.05].
        # Point at lon=5, lat=10 is outside the tile, inside a 256/4096 buffer (~11.25 deg).
        Feature.objects.create(
            name="in_buffer",
            geom="POINT(5 10)",
            layer=self.layer,
            date="2020-09-09",
        )

        class BufferPostGISLayer(PostGISVectorLayer):
            queryset = Feature.objects.filter(name="in_buffer")
            id = "features"
            tile_fields = ("name",)

        no_buffer = BufferPostGISLayer()
        no_buffer.tile_buffer = 0
        self.assertEqual(no_buffer.get_tile(0, 0, 1), b"")

        with_buffer = BufferPostGISLayer()
        with_buffer.tile_buffer = 256
        decoded = mapbox_vector_tile.decode(with_buffer.get_tile(0, 0, 1))
        self.assertEqual(
            [f["properties"]["name"] for f in decoded["features"]["features"]],
            ["in_buffer"],
        )

    def test_skips_st_transform_when_geom_field_is_already_srid_3857(self):
        class SRID3857Layer(PostGISVectorLayer):
            model = Feature
            id = "features"
            mvt_geom_name = "_mvt_geom"

            def get_geom_srid(self, queryset):
                return 3857

        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = (b"raw-mvt",)
        mock_conn = MagicMock()
        mock_conn.cursor.return_value.__enter__.return_value = mock_cursor

        with patch("vectortiles.backends.postgis.connections", {"default": mock_conn}):
            tile = SRID3857Layer().get_tile(0, 0, 0)

        self.assertEqual(tile, b"raw-mvt")
        executed_sql = mock_cursor.execute.call_args.args[0]
        executed_params = mock_cursor.execute.call_args.kwargs["params"]
        mvt_geom_clause = executed_sql.split("ST_ASMVTGEOM(")[1].split(" FROM ")[0]
        self.assertNotIn("ST_Transform(", mvt_geom_clause)
        self.assertEqual(executed_params[2], "_mvt_geom")

    def test_annotated_geom_field_falls_back_to_transform(self):
        class CentroidPostGISLayer(PostGISVectorLayer):
            queryset = Feature.objects.annotate(centroid=Centroid("geom"))
            geom_field = "centroid"
            id = "centroids"
            tile_fields = ("name",)

        tile = CentroidPostGISLayer().get_tile(0, 0, 0)
        decoded = mapbox_vector_tile.decode(tile)
        self.assertEqual(len(decoded["centroids"]["features"]), 2)

    def test_postgis_backend_does_not_require_mercantile(self):
        class SimplePostGISLayer(PostGISVectorLayer):
            model = Feature
            id = "features"
            tile_fields = ("name",)

        with patch.dict("sys.modules", {"mercantile": None}):
            tile = SimplePostGISLayer().get_tile(0, 0, 0)
        decoded = mapbox_vector_tile.decode(tile)
        self.assertEqual(len(decoded["features"]["features"]), 2)

    def test_compiles_sql_using_queryset_database_alias(self):
        class SimplePostGISLayer(PostGISVectorLayer):
            model = Feature
            id = "features"

        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = (b"raw-mvt",)
        mock_conn = MagicMock()
        mock_conn.cursor.return_value.__enter__.return_value = mock_cursor

        with (
            patch(
                "django.db.models.query.QuerySet.db",
                new_callable=lambda: property(lambda self: "gis_replica"),
            ),
            patch("django.db.models.sql.query.Query.get_compiler") as mock_get_compiler,
            patch(
                "vectortiles.backends.postgis.connections",
                {"gis_replica": mock_conn},
            ),
        ):
            mock_get_compiler.return_value.as_sql.return_value = ("SELECT 1", [])
            tile = SimplePostGISLayer().get_tile(0, 0, 0)

        mock_get_compiler.assert_called_once_with(using="gis_replica")
        self.assertEqual(tile, b"raw-mvt")

    def test_sets_mvt_feature_id_with_id_field(self):
        feat1 = Feature.objects.get(name="feat1")

        class IdentifiedPostGISLayer(PostGISVectorLayer):
            model = Feature
            id = "features"
            id_field = "id"
            tile_fields = ("name",)

        decoded = mapbox_vector_tile.decode(IdentifiedPostGISLayer().get_tile(0, 0, 0))
        first = decoded["features"]["features"][0]
        self.assertEqual(first["id"], feat1.pk)
        self.assertEqual(first["properties"], {"name": "feat1"})

    def test_sets_mvt_feature_id_when_also_in_tile_fields(self):
        feat1 = Feature.objects.get(name="feat1")

        class DuplicateIdPostGISLayer(PostGISVectorLayer):
            model = Feature
            id = "features"
            id_field = "id"
            tile_fields = ("id", "name")

        decoded = mapbox_vector_tile.decode(DuplicateIdPostGISLayer().get_tile(0, 0, 0))
        first = decoded["features"]["features"][0]
        self.assertEqual(first["id"], feat1.pk)
        self.assertEqual(first["properties"], {"name": "feat1"})

    def test_bboverlaps_default_and_explicit_intersects_spatial_lookup(self):
        class DefaultBBoxPostGISLayer(PostGISVectorLayer):
            model = Feature
            id = "features"
            tile_fields = ("name",)

        with CaptureQueriesContext(connection) as ctx:
            tile = DefaultBBoxPostGISLayer().get_tile(0, 0, 0)
        self.assertIn(" && ", ctx[0]["sql"])
        decoded = mapbox_vector_tile.decode(tile)
        self.assertEqual(len(decoded["features"]["features"]), 2)

        class LimitedDefaultLayer(DefaultBBoxPostGISLayer):
            queryset_limit = 1

        with CaptureQueriesContext(connection) as ctx:
            limited_tile = LimitedDefaultLayer().get_tile(0, 0, 0)
        self.assertIn("ST_Intersects(", ctx[0]["sql"])
        self.assertNotIn("IS NOT NULL", ctx[0]["sql"])
        decoded_limited = mapbox_vector_tile.decode(limited_tile)
        self.assertEqual(len(decoded_limited["features"]["features"]), 1)

        class ExplicitLimitedBBoxLayer(DefaultBBoxPostGISLayer):
            spatial_lookup = "bboverlaps"
            queryset_limit = 1

        with CaptureQueriesContext(connection) as ctx:
            explicit_tile = ExplicitLimitedBBoxLayer().get_tile(0, 0, 0)
        self.assertIn(" && ", ctx[0]["sql"])
        self.assertIn("IS NOT NULL", ctx[0]["sql"])
        self.assertEqual(
            len(mapbox_vector_tile.decode(explicit_tile)["features"]["features"]), 1
        )

        class UnclippedPostGISLayer(DefaultBBoxPostGISLayer):
            clip_geom = False

        with CaptureQueriesContext(connection) as ctx:
            UnclippedPostGISLayer().get_tile(0, 0, 0)
        self.assertIn("ST_Intersects(", ctx[0]["sql"])

    def test_filter_geom_field_uses_indexed_column_for_where_clause(self):
        class CentroidIndexedLayer(PostGISVectorLayer):
            queryset = Feature.objects.annotate(centroid=Centroid("geom"))
            geom_field = "centroid"
            filter_geom_field = "geom"
            id = "centroids"
            tile_fields = ("name",)

        with CaptureQueriesContext(connection) as ctx:
            tile = CentroidIndexedLayer().get_tile(0, 0, 0)
        where_clause = ctx[0]["sql"].split("WHERE ")[1]
        self.assertNotIn("ST_Centroid(", where_clause)
        self.assertIn('"test_app_feature"."geom"', where_clause)
        decoded = mapbox_vector_tile.decode(tile)
        self.assertEqual(len(decoded["centroids"]["features"]), 2)

    def test_clear_ordering_strips_meta_ordering_by_default_and_preserves_explicit(
        self,
    ):
        class DefaultPostGISLayer(PostGISVectorLayer):
            model = Feature
            id = "features"

        with CaptureQueriesContext(connection) as ctx:
            tile = DefaultPostGISLayer().get_tile(0, 0, 0)
        self.assertNotIn("ORDER BY", ctx[0]["sql"])
        decoded = mapbox_vector_tile.decode(tile)
        self.assertEqual(len(decoded["features"]["features"]), 2)

        class ExplicitOrderLayer(PostGISVectorLayer):
            queryset = Feature.objects.order_by("-name")
            id = "features"
            tile_fields = ("name",)

        with CaptureQueriesContext(connection) as ctx:
            tile = ExplicitOrderLayer().get_tile(0, 0, 0)
        self.assertIn("ORDER BY", ctx[0]["sql"])
        decoded = mapbox_vector_tile.decode(tile)
        self.assertEqual(
            [f["properties"]["name"] for f in decoded["features"]["features"]],
            ["feat2", "feat1"],
        )

        class KeepMetaOrderingLayer(PostGISVectorLayer):
            model = Feature
            id = "features"
            clear_ordering = False

        with CaptureQueriesContext(connection) as ctx:
            KeepMetaOrderingLayer().get_tile(0, 0, 0)
        self.assertIn("ORDER BY", ctx[0]["sql"])

    def test_simplify_tolerance_applies_st_simplify_preserve_topology(self):
        class SimplifiedPostGISLayer(PostGISVectorLayer):
            model = Feature
            id = "features"
            tile_fields = ("name",)
            simplify_tolerance = 2

        with CaptureQueriesContext(connection) as ctx:
            tile = SimplifiedPostGISLayer().get_tile(0, 0, 0)
        self.assertIn("ST_SimplifyPreserveTopology(", ctx[0]["sql"])
        decoded = mapbox_vector_tile.decode(tile)
        self.assertEqual(len(decoded["features"]["features"]), 2)

        class DynamicSimplifyLayer(PostGISVectorLayer):
            model = Feature
            id = "features"

            def get_simplify_tolerance(self, z):
                return self.get_tile_resolution(z) * 2 if z < 1 else None

        with CaptureQueriesContext(connection) as ctx:
            DynamicSimplifyLayer().get_tile(0, 0, 1)
        self.assertNotIn("ST_SimplifyPreserveTopology(", ctx[0]["sql"])


class PythonVectorLayerTestCase(BackendVectorLayerBaseTest):
    def test_generates_clipped_tile_with_tile_fields(self):
        class ClippedPythonLayer(PythonVectorLayer):
            model = Feature
            id = "features"
            tile_fields = ("name",)
            clip_geom = True

        tile = ClippedPythonLayer().get_tile(0, 0, 0)
        decoded = mapbox_vector_tile.decode(tile)
        self.assertEqual(len(decoded["features"]["features"]), 2)
        self.assertEqual(
            decoded["features"]["features"][0]["properties"], {"name": "feat1"}
        )
        self.assertEqual(
            decoded["features"]["features"][1]["properties"], {"name": "feat2"}
        )

    def test_generates_unclipped_tile_without_tile_fields(self):
        class UnclippedPythonLayer(PythonVectorLayer):
            model = Feature
            id = "features"
            tile_fields = None
            clip_geom = False

        tile = UnclippedPythonLayer().get_tile(0, 0, 0)
        decoded = mapbox_vector_tile.decode(tile)
        self.assertEqual(len(decoded["features"]["features"]), 2)
        self.assertEqual(decoded["features"]["features"][0]["properties"], {})

    def test_respects_queryset_limit(self):
        class LimitedPythonLayer(PythonVectorLayer):
            model = Feature
            id = "features"
            tile_fields = ("name",)
            queryset_limit = 1

        tile = LimitedPythonLayer().get_tile(0, 0, 0)
        decoded = mapbox_vector_tile.decode(tile)
        self.assertEqual(len(decoded["features"]["features"]), 1)
        self.assertEqual(
            decoded["features"]["features"][0]["properties"], {"name": "feat1"}
        )

    def test_returns_empty_bytes_when_zoom_out_of_range(self):
        class RestrictedZoomPythonLayer(PythonVectorLayer):
            model = Feature
            id = "features"
            min_zoom = 5
            max_zoom = 10

        layer = RestrictedZoomPythonLayer()
        self.assertEqual(layer.get_tile(0, 0, 0), b"")
        self.assertEqual(layer.get_tile(0, 0, 11), b"")

    def test_returns_empty_bytes_when_no_features_intersect(self):
        class SimplePythonLayer(PythonVectorLayer):
            model = Feature
            id = "features"

        self.assertEqual(SimplePythonLayer().get_tile(0, 0, 10), b"")

    def test_handles_zero_and_proportional_tile_buffer(self):
        # Tile (x=0, y=0, z=1) covers lon [-180, 0], lat [0, 85.05].
        # Buffer 256/4096 adds ~11.25 deg; buffer 512/4096 adds ~22.5 deg.
        Feature.objects.create(
            name="near_buffer",
            geom="POINT(5 10)",
            layer=self.layer,
            date="2020-09-09",
        )
        Feature.objects.create(
            name="far_buffer",
            geom="POINT(15 10)",
            layer=self.layer,
            date="2020-09-10",
        )

        class BufferLayer(PythonVectorLayer):
            queryset = Feature.objects.filter(name__endswith="_buffer")
            id = "features"
            tile_fields = ("name",)

        layer_zero = BufferLayer()
        layer_zero.tile_buffer = 0
        self.assertEqual(layer_zero.get_tile(0, 0, 1), b"")

        layer_small = BufferLayer()
        layer_small.tile_buffer = 256
        decoded_small = mapbox_vector_tile.decode(layer_small.get_tile(0, 0, 1))
        self.assertEqual(
            [f["properties"]["name"] for f in decoded_small["features"]["features"]],
            ["near_buffer"],
        )

        layer_large = BufferLayer()
        layer_large.tile_buffer = 512
        decoded_large = mapbox_vector_tile.decode(layer_large.get_tile(0, 0, 1))
        self.assertEqual(
            [f["properties"]["name"] for f in decoded_large["features"]["features"]],
            ["near_buffer", "far_buffer"],
        )

    def test_supports_related_lookups_in_tile_fields(self):
        class RelatedFieldPythonLayer(PythonVectorLayer):
            model = Feature
            id = "features"
            tile_fields = ("name", "layer__name")

        tile = RelatedFieldPythonLayer().get_tile(0, 0, 0)
        decoded = mapbox_vector_tile.decode(tile)
        self.assertEqual(
            decoded["features"]["features"][0]["properties"],
            {"name": "feat1", "layer__name": "features"},
        )

    def test_skips_empty_clipped_geometries(self):
        class EmptyClippedLayer(PythonVectorLayer):
            model = Feature
            id = "features"

        with patch(
            "vectortiles.backends.python.Intersection",
            return_value=Value(
                GeometryCollection(), output_field=GeometryField(srid=3857)
            ),
        ):
            self.assertEqual(EmptyClippedLayer().get_tile(0, 0, 0), b"")

    def test_sets_mvt_feature_id_with_id_field(self):
        feat1 = Feature.objects.get(name="feat1")

        class IdentifiedPythonLayer(PythonVectorLayer):
            model = Feature
            id = "features"
            id_field = "id"
            tile_fields = ("id", "name")

        decoded = mapbox_vector_tile.decode(IdentifiedPythonLayer().get_tile(0, 0, 0))
        first = decoded["features"]["features"][0]
        self.assertEqual(first["id"], feat1.pk)
        self.assertEqual(first["properties"], {"name": "feat1"})

    def test_parity_filter_geom_field_clear_ordering_and_simplify_tolerance(self):
        class ParityPythonLayer(PythonVectorLayer):
            queryset = Feature.objects.annotate(centroid=Centroid("geom"))
            geom_field = "centroid"
            filter_geom_field = "geom"
            id = "centroids"
            tile_fields = ("name",)
            simplify_tolerance = 2

        with CaptureQueriesContext(connection) as ctx:
            tile = ParityPythonLayer().get_tile(0, 0, 0)
        sql = ctx[0]["sql"]
        where_clause = sql.split("WHERE ")[1]
        self.assertNotIn("ST_Centroid(", where_clause)
        self.assertNotIn("ORDER BY", sql)
        decoded = mapbox_vector_tile.decode(tile)
        self.assertEqual(len(decoded["centroids"]["features"]), 2)

    def test_skips_transform_when_geom_field_is_srid_3857(self):
        class SRID3857PythonLayer(PythonVectorLayer):
            model = Feature
            id = "features"
            clip_geom = False

            def get_geom_srid(self, queryset):
                return 3857

        with CaptureQueriesContext(connection) as ctx:
            SRID3857PythonLayer().get_tile(0, 0, 0)
        select_clause = ctx[0]["sql"].split(" FROM ")[0]
        self.assertNotIn("ST_Transform(", select_clause)
