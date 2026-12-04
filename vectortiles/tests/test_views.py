import json

import mapbox_vector_tile
from django.test import RequestFactory, TestCase
from django.urls import reverse
from rest_framework.test import APIRequestFactory

from test_vectortiles.test_app.models import Feature, Layer
from test_vectortiles.test_app.views import FeatureAPIView
from vectortiles.backends.postgis import VectorLayer as PostGISVectorLayer
from vectortiles.rest_framework.renderers import MVTRenderer
from vectortiles.rest_framework.views import TileJSONAPIView
from vectortiles.views import MVTView, TileJSONView


class VectorTileBaseTest(TestCase):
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


class VectorTileTestCase(VectorTileBaseTest):
    def test_num_queries_equals_one(self):
        self.maxDiff = None
        with self.assertNumQueries(1):
            self.client.get(reverse("feature", args=(0, 0, 0)))

    def test_features(self):
        self.maxDiff = None
        response = self.client.get(reverse("feature", args=(0, 0, 0)))
        self.assertEqual(response.status_code, 200)
        content = mapbox_vector_tile.decode(response.content)
        self.assertDictEqual(
            content,
            {
                "features": {
                    "extent": 4096,
                    "version": 2,
                    "type": "FeatureCollection",
                    "features": [
                        {
                            "geometry": {"type": "Point", "coordinates": [2048, 2048]},
                            "properties": {"name": "feat1"},
                            "id": 0,
                            "type": "Feature",
                        },
                        {
                            "geometry": {
                                "type": "LineString",
                                "coordinates": [[2048, 2048], [2059, 2059]],
                            },
                            "properties": {"name": "feat2"},
                            "id": 0,
                            "type": "Feature",
                        },
                    ],
                }
            },
        )

    def test_features_with_filtered_date(self):
        self.maxDiff = None
        response = self.client.get(reverse("feature-date", args=(0, 0, 0)))
        self.assertEqual(response.status_code, 200)
        content = mapbox_vector_tile.decode(response.content)
        self.assertDictEqual(
            content,
            {
                "features": {
                    "extent": 4096,
                    "version": 2,
                    "type": "FeatureCollection",
                    "features": [
                        {
                            "geometry": {"type": "Point", "coordinates": [2048, 2048]},
                            "properties": {"name": "feat1"},
                            "id": 0,
                            "type": "Feature",
                        }
                    ],
                }
            },
        )

    def test_empty_tile_returns_204(self):
        response = self.client.get(reverse("feature", args=(10, 0, 0)))
        self.assertEqual(response.status_code, 204)
        self.assertEqual(response.content, b"")

    def test_invalid_tile_coordinates_return_400_without_db_queries(self):
        with self.assertNumQueries(0):
            response = self.client.get(reverse("feature", args=(0, 1, 0)))
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.content, b"")

        with self.assertNumQueries(0):
            response = self.client.get(reverse("feature", args=(31, 0, 0)))
        self.assertEqual(response.status_code, 400)

    def test_get_url_defined_prefix_in_attribute(self):
        class TestView(MVTView):
            prefix_url = "test"

        self.assertEqual(
            str(TestView.get_url()), "<URLPattern 'test/<int:z>/<int:x>/<int:y>'>"
        )

    def test_get_url_defined_prefix_in_param(self):
        class TestView(MVTView):
            pass

        self.assertEqual(
            str(TestView.get_url(prefix="toto")),
            "<URLPattern 'toto/<int:z>/<int:x>/<int:y>'>",
        )

    def test_get_url_default_prefix(self):
        class TestView(MVTView):
            pass

        self.assertEqual(
            str(TestView.get_url()), "<URLPattern 'testview/<int:z>/<int:x>/<int:y>'>"
        )

    def test_multiple_postgis_layers_execute_in_single_sql_query(self):
        class PointsLayer(PostGISVectorLayer):
            queryset = Feature.objects.filter(name="feat1")
            id = "points"
            tile_fields = ("name",)

        class LinesLayer(PostGISVectorLayer):
            queryset = Feature.objects.filter(name="feat2")
            id = "lines"
            tile_fields = ("name",)

        class OutOfZoomLayer(PostGISVectorLayer):
            model = Feature
            id = "hidden"
            min_zoom = 10

        class MultiLayerView(MVTView):
            layer_classes = [PointsLayer, LinesLayer, OutOfZoomLayer]

        with self.assertNumQueries(1):
            content, status = MultiLayerView().get_content_status(0, 0, 0)

        self.assertEqual(status, 200)
        decoded = mapbox_vector_tile.decode(content)
        self.assertEqual(set(decoded.keys()), {"points", "lines"})
        self.assertEqual(
            decoded["points"]["features"][0]["properties"], {"name": "feat1"}
        )
        self.assertEqual(
            decoded["lines"]["features"][0]["properties"], {"name": "feat2"}
        )

    def test_all_postgis_layers_out_of_zoom_executes_zero_queries(self):
        class HighZoomLayer(PostGISVectorLayer):
            model = Feature
            id = "high"
            min_zoom = 10

        class HighZoomView(MVTView):
            layer_classes = [HighZoomLayer]

        with self.assertNumQueries(0):
            content, status = HighZoomView().get_content_status(0, 0, 0)

        self.assertEqual(status, 204)
        self.assertEqual(content, b"")

    def test_mixed_batched_and_custom_get_tile_layers(self):
        class PointsLayer(PostGISVectorLayer):
            queryset = Feature.objects.filter(name="feat1")
            id = "points"
            tile_fields = ("name",)

        class CustomCachedLayer(PostGISVectorLayer):
            queryset = Feature.objects.filter(name="feat2")
            id = "lines"
            tile_fields = ("name",)

            def get_tile(self, x, y, z):
                return super().get_tile(x, y, z)

        class MixedView(MVTView):
            layer_classes = [PointsLayer, CustomCachedLayer]

        with self.assertNumQueries(2):
            content, status = MixedView().get_content_status(0, 0, 0)

        self.assertEqual(status, 200)
        decoded = mapbox_vector_tile.decode(content)
        self.assertEqual(set(decoded.keys()), {"points", "lines"})


class VectorTileTileJSONTestCase(VectorTileBaseTest):
    def test_features(self):
        self.maxDiff = None
        response = self.client.get(reverse("feature-tilejson"))
        self.assertEqual(response.status_code, 200)
        content = response.json()
        self.assertDictEqual(
            content,
            {
                "attribution": "© JEC",
                "description": "feature tileset",
                "bounds": [-180, -85.05112877980659, 180, 85.0511287798066],
                "center": None,
                "fillzoom": None,
                "legend": None,
                "maxzoom": 30,
                "scheme": "xyz",
                "minzoom": 0,
                "name": "Feature tileset",
                "tilejson": "3.0.0",
                "tiles": ["http://testserver/features/tile/{z}/{x}/{y}"],
                "vector_layers": [],
                "version": "1.0.0",
            },
        )

    def test_tilejson_view_default(self):
        class TestView(TileJSONView):
            tile_url = "test"

        instance = TestView()
        self.assertEqual(instance.tile_url, instance.get_tile_url())

    def test_tilejson_get_url_default_prefix(self):
        class TestTileJSONView(TileJSONView):
            pass

        self.assertEqual(
            str(TestTileJSONView.get_url()),
            "<URLPattern 'testtilejsonview/tiles.json'>",
        )

    def test_tilejson_get_url_defined_prefix_in_attribute(self):
        class TestTileJSONView(TileJSONView):
            prefix_url = "city-and-states"

        url_pattern = TestTileJSONView.get_url(url_name="city-tilejson")
        self.assertEqual(
            str(url_pattern),
            "<URLPattern 'city-and-states/tiles.json' [name='city-tilejson']>",
        )

    def test_tilejson_get_url_defined_prefix_and_filename_in_param(self):
        class TestTileJSONView(TileJSONView):
            pass

        url_pattern = TestTileJSONView.get_url(
            prefix="custom", filename="tilejson.json"
        )
        self.assertEqual(
            str(url_pattern),
            "<URLPattern 'custom/tilejson.json'>",
        )

    def test_tilejson_get_url_resolves_relative_tile_url(self):
        class CityAndStateTileJSON(TileJSONView):
            prefix_url = "city-and-states"

        url_pattern = CityAndStateTileJSON.get_url()
        request = RequestFactory().get("/api/city-and-states/tiles.json")
        response = url_pattern.callback(request)
        self.assertEqual(response.status_code, 200)
        content = json.loads(response.content)
        self.assertEqual(
            content["tiles"],
            ["http://testserver/api/city-and-states/{z}/{x}/{y}"],
        )

    def test_tilejson_get_url_with_explicit_tile_url_string(self):
        class CityAndStateTileJSON(TileJSONView):
            prefix_url = "city-and-states"

        url_pattern = CityAndStateTileJSON.get_url(tile_url="/tiles/cities/{z}/{x}/{y}")
        request = RequestFactory().get("/city-and-states/tiles.json")
        response = url_pattern.callback(request)
        content = json.loads(response.content)
        self.assertEqual(
            content["tiles"],
            ["http://testserver/tiles/cities/{z}/{x}/{y}"],
        )

    def test_tilejson_get_url_with_url_pattern(self):
        class CityAndStateTileView(MVTView):
            prefix_url = "city-and-states"

        class CityAndStateTileJSON(TileJSONView):
            prefix_url = "tilejson"

        url_pattern = CityAndStateTileJSON.get_url(
            tile_url=CityAndStateTileView.get_url()
        )
        request = RequestFactory().get("/tilejson/tiles.json")
        response = url_pattern.callback(request)
        content = json.loads(response.content)
        self.assertEqual(
            content["tiles"],
            ["http://testserver/city-and-states/{z}/{x}/{y}"],
        )

    def test_tilejson_get_url_preserves_class_tile_url(self):
        class CustomTileJSON(TileJSONView):
            prefix_url = "city-and-states"
            tile_url = "/custom/tiles/{z}/{x}/{y}"

        url_pattern = CustomTileJSON.get_url()
        request = RequestFactory().get("/city-and-states/tiles.json")
        response = url_pattern.callback(request)
        content = json.loads(response.content)
        self.assertEqual(
            content["tiles"],
            ["http://testserver/custom/tiles/{z}/{x}/{y}"],
        )


class VectorTileDRFTestCase(VectorTileBaseTest):
    def test_mvt_api_view_returns_200_with_valid_tile(self):
        request = APIRequestFactory().get("/features/tile/0/0/0")
        response = FeatureAPIView.as_view()(request, z=0, x=0, y=0)
        response.render()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/vnd.mapbox-vector-tile")
        decoded = mapbox_vector_tile.decode(response.content)
        self.assertEqual(len(decoded["features"]["features"]), 2)

    def test_mvt_api_view_returns_204_for_empty_tile(self):
        request = APIRequestFactory().get("/features/tile/10/0/0")
        response = FeatureAPIView.as_view()(request, z=10, x=0, y=0)
        response.render()
        self.assertEqual(response.status_code, 204)
        self.assertEqual(response.content, b"")

    def test_mvt_api_view_returns_400_for_invalid_coordinates(self):
        request = APIRequestFactory().get("/features/tile/0/1/0")
        with self.assertNumQueries(0):
            response = FeatureAPIView.as_view()(request, z=0, x=1, y=0)
            response.render()
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.content, b"")

    def test_mvt_renderer_returns_raw_bytes(self):
        renderer = MVTRenderer()
        self.assertEqual(renderer.render(b"raw-mvt-bytes"), b"raw-mvt-bytes")

    def test_tilejson_api_view_returns_valid_tilejson(self):
        class FeatureTileJSONAPIView(TileJSONAPIView):
            name = "DRF Tileset"
            tile_url = "/features/tile/{z}/{x}/{y}"

        request = APIRequestFactory().get("/features/tiles.json")
        response = FeatureTileJSONAPIView.as_view()(request)
        response.render()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["name"], "DRF Tileset")
        self.assertEqual(
            response.data["tiles"], ["http://testserver/features/tile/{z}/{x}/{y}"]
        )

    def test_mvt_viewset_tile_action_returns_valid_tile(self):
        response = self.client.get(reverse("feature-drf-viewset-tile", args=(0, 0, 0)))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/vnd.mapbox-vector-tile")
        decoded = mapbox_vector_tile.decode(response.content)
        self.assertEqual(len(decoded["features"]["features"]), 2)
