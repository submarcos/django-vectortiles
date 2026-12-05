from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from django.test import RequestFactory, TestCase, override_settings

import vectortiles
from test_vectortiles.test_app.models import Feature, FullDataLayer
from vectortiles.backends import BaseVectorLayerMixin
from vectortiles.mixins import BaseTileJSONView, BaseVectorTileView, BaseVectorView
from vectortiles.views import TileJSONView


class DummyLayer(BaseVectorLayerMixin):
    id = "dummy"
    min_zoom = 2
    max_zoom = 14

    def __init__(self, tile_bytes=b"tile-data"):
        self.tile_bytes = tile_bytes

    def get_tile(self, x, y, z):
        return self.tile_bytes


class BaseVectorLayerMixinTestCase(TestCase):
    def test_raise_not_implemented(self):
        with self.assertRaises(NotImplementedError):
            instance = BaseVectorLayerMixin()
            instance.get_tile(0, 0, 0)

    def test_get_description_return_description_by_default(self):
        instance = BaseVectorLayerMixin()
        self.assertEqual(instance.get_description(), instance.description)

    def test_get_layer_fields_return_fields_by_default(self):
        instance = BaseVectorLayerMixin()
        self.assertEqual(instance.get_layer_fields(), {})

    def test_get_layer_fields_explicit_overrides_auto_inference(self):
        instance = BaseVectorLayerMixin(
            model=Feature, tile_fields=("name",), layer_fields={"name": "Custom"}
        )
        self.assertEqual(instance.get_layer_fields(), {"name": "Custom"})

    def test_get_layer_fields_auto_infers_tilejson_types(self):
        layer_from_model = BaseVectorLayerMixin(
            model=FullDataLayer,
            tile_fields=("name", "min_zoom", "include_in_tilejson", "custom_annot"),
        )
        self.assertEqual(
            layer_from_model.get_layer_fields(),
            {
                "name": "String",
                "min_zoom": "Number",
                "include_in_tilejson": "Boolean",
                "custom_annot": "String",
            },
        )
        layer_from_queryset = BaseVectorLayerMixin(
            queryset=Feature.objects.all(),
            tile_fields=("id", "name"),
        )
        self.assertEqual(
            layer_from_queryset.get_layer_fields(),
            {"id": "Number", "name": "String"},
        )
        layer_without_model = BaseVectorLayerMixin(tile_fields=("foo",))
        self.assertEqual(layer_without_model.get_layer_fields(), {"foo": "String"})
        layer_with_id_field = BaseVectorLayerMixin(
            model=Feature, id_field="id", tile_fields=["id", "name"]
        )
        self.assertEqual(layer_with_id_field.get_tile_fields(), ("id", "name"))
        self.assertEqual(layer_with_id_field.get_layer_fields(), {"name": "String"})

    def test_init_accepts_kwargs_and_getters(self):
        request = RequestFactory().get("/tiles/0/0/0")
        instance = BaseVectorLayerMixin(
            request=request,
            geom_field="centroid",
            tile_extent=2048,
            tile_buffer=128,
            clip_geom=False,
        )
        self.assertIs(instance.request, request)
        self.assertEqual(instance.get_geom_field(), "centroid")
        self.assertEqual(instance.get_tile_extent(), 2048)
        self.assertEqual(instance.get_tile_buffer(), 128)
        self.assertFalse(instance.get_clip_geom())

    def test_get_tile_fields_returns_empty_tuple_by_default(self):
        instance = BaseVectorLayerMixin()
        self.assertEqual(instance.get_tile_fields(), ())

    def test_check_in_zoom_levels(self):
        layer = DummyLayer()
        self.assertFalse(layer.check_in_zoom_levels(1))
        self.assertTrue(layer.check_in_zoom_levels(2))
        self.assertTrue(layer.check_in_zoom_levels(14))
        self.assertFalse(layer.check_in_zoom_levels(15))

    def test_tilejson_vector_layer(self):
        instance = BaseVectorLayerMixin()
        self.assertDictEqual(
            instance.get_tilejson_vector_layer(),
            {
                "id": instance.get_id(),
                "description": instance.get_description(),
                "minzoom": instance.get_min_zoom(),
                "maxzoom": instance.get_max_zoom(),
                "fields": instance.get_layer_fields(),
            },
        )

    def test_queryset_is_used(self):
        instance = BaseVectorLayerMixin()
        instance.queryset = Feature.objects.all()
        qs = instance.get_queryset()
        self.assertIsNot(qs, instance.queryset)
        self.assertEqual(str(qs.query), str(instance.queryset.query))

    def test_get_queryset_falls_back_to_model_objects(self):
        instance = BaseVectorLayerMixin()
        instance.model = Feature
        self.assertEqual(list(instance.get_queryset()), [])

    def test_get_queryset_raises_improperly_configured_without_model_or_queryset(self):
        instance = BaseVectorLayerMixin()
        with self.assertRaises(ImproperlyConfigured):
            instance.get_queryset()

    def test_get_queryset_limit_returns_none_by_default(self):
        instance = BaseVectorLayerMixin()
        self.assertIsNone(instance.get_queryset_limit())

    def test_get_id_field_returns_none_by_default(self):
        instance = BaseVectorLayerMixin()
        self.assertIsNone(instance.get_id_field())

    def test_get_filter_geom_field_defaults_to_geom_field(self):
        instance = BaseVectorLayerMixin()
        self.assertEqual(instance.get_filter_geom_field(), "geom")
        instance.filter_geom_field = "indexed_geom"
        self.assertEqual(instance.get_filter_geom_field(), "indexed_geom")

    def test_get_spatial_lookup_defaults_based_on_clip_geom(self):
        instance = BaseVectorLayerMixin()
        self.assertEqual(instance.get_spatial_lookup(), "bboverlaps")
        instance.queryset_limit = 10
        self.assertEqual(instance.get_spatial_lookup(), "intersects")
        instance.queryset_limit = None
        instance.clip_geom = False
        self.assertEqual(instance.get_spatial_lookup(), "intersects")
        instance.spatial_lookup = "bboverlaps"
        self.assertEqual(instance.get_spatial_lookup(), "bboverlaps")

    def test_get_tile_resolution_scales_with_zoom(self):
        instance = BaseVectorLayerMixin()
        res_z0 = instance.get_tile_resolution(0)
        res_z1 = instance.get_tile_resolution(1)
        self.assertAlmostEqual(res_z0 / 2, res_z1)
        self.assertAlmostEqual(res_z0, 40075016.68557849 / 4096)

    def test_get_simplify_tolerance_defaults_to_none_and_scales_with_zoom(self):
        instance = BaseVectorLayerMixin()
        self.assertIsNone(instance.get_simplify_tolerance(10))
        instance.simplify_tolerance = 2
        self.assertAlmostEqual(
            instance.get_simplify_tolerance(10),
            instance.get_tile_resolution(10) * 2,
        )


class BaseVectorViewTestCase(TestCase):
    def test_get_layers_uses_explicit_layers_when_defined(self):
        layer = DummyLayer()

        class ExplicitLayersView(BaseVectorView):
            layers = [layer]

        view = ExplicitLayersView()
        self.assertEqual(view.get_layers(), [layer])

    def test_get_layers_instantiates_layer_classes_with_kwargs(self):
        class KwargsView(BaseVectorView):
            layer_classes = [DummyLayer]

            def get_layer_class_kwargs(self):
                return {"tile_bytes": b"custom"}

        layers = KwargsView().get_layers()
        self.assertEqual(len(layers), 1)
        self.assertEqual(layers[0].get_tile(0, 0, 0), b"custom")


class BaseTileJSONViewTestCase(TestCase):
    def test_raises_when_min_zoom_greater_than_max_zoom(self):
        class InvalidZoomView(BaseTileJSONView):
            min_zoom = 10
            max_zoom = 5

        view = InvalidZoomView()
        with self.assertRaisesRegex(
            ValueError, "min_zoom must be lower than equal than max_zoom"
        ):
            view.validate_zoom()

    def test_raises_when_min_zoom_out_of_range(self):
        class NegativeMinZoomView(BaseTileJSONView):
            min_zoom = -1
            max_zoom = 10

        view = NegativeMinZoomView()
        with self.assertRaisesRegex(ValueError, "min_zoom should be in range 0 - 30"):
            view.validate_zoom()

    def test_raises_when_max_zoom_out_of_range(self):
        class OverflowMaxZoomView(BaseTileJSONView):
            min_zoom = 0
            max_zoom = 31

        view = OverflowMaxZoomView()
        with self.assertRaisesRegex(ValueError, "max_zoom should be in range 0 - 30"):
            view.validate_zoom()

    def test_as_view_zoom_kwargs_are_validated_at_request_time(self):
        request = RequestFactory().get("/tiles.json")
        view_func = TileJSONView.as_view(
            tile_url="/tiles/{z}/{x}/{y}", min_zoom=10, max_zoom=5
        )
        with self.assertRaisesRegex(
            ValueError, "min_zoom must be lower than equal than max_zoom"
        ):
            view_func(request)

    def test_get_layers_can_access_request_and_is_called_once(self):
        calls = []

        class RequestAwareTileJSONView(TileJSONView):
            tile_url = "/tiles/{z}/{x}/{y}"

            def get_layers(self):
                calls.append(self.request.path)
                return [DummyLayer()]

        request = RequestFactory().get("/custom/tiles.json")
        response = RequestAwareTileJSONView.as_view()(request)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(calls, ["/custom/tiles.json"])

    def test_bounds_is_immutable_tuple(self):
        self.assertIsInstance(BaseTileJSONView.bounds, tuple)

    def test_zoom_bounds_inherited_from_layers(self):
        class LayerA(DummyLayer):
            min_zoom = 3
            max_zoom = 15

        class LayerB(DummyLayer):
            min_zoom = 5
            max_zoom = 12

        class LayeredTileJSONView(BaseTileJSONView):
            layer_classes = [LayerA, LayerB]

        view = LayeredTileJSONView()
        self.assertEqual(view.get_min_zoom(), 3)
        self.assertEqual(view.get_max_zoom(), 15)

    def test_zoom_bounds_clamped_with_explicit_view_zooms(self):
        class ClampedTileJSONView(BaseTileJSONView):
            layer_classes = [DummyLayer]  # min_zoom=2, max_zoom=14
            min_zoom = 4
            max_zoom = 10

        view = ClampedTileJSONView()
        self.assertEqual(view.get_min_zoom(), 4)
        self.assertEqual(view.get_max_zoom(), 10)

    def test_explicit_zoom_bounds_without_layers(self):
        class ExplicitZoomTileJSONView(BaseTileJSONView):
            min_zoom = 1
            max_zoom = 18

        view = ExplicitZoomTileJSONView()
        self.assertEqual(view.get_min_zoom(), 1)
        self.assertEqual(view.get_max_zoom(), 18)

    @override_settings(
        VECTOR_TILES_URLS=[
            "https://tiles1.example.com/",
            "https://tiles2.example.com/",
        ]
    )
    def test_get_tile_urls_uses_configured_vector_tiles_urls(self):
        view = BaseTileJSONView()
        urls = view.get_tile_urls("/features/{z}/{x}/{y}")

        self.assertEqual(
            urls,
            [
                "https://tiles1.example.com/features/{z}/{x}/{y}",
                "https://tiles2.example.com/features/{z}/{x}/{y}",
            ],
        )

    def test_get_tile_urls_falls_back_to_request_host(self):
        view = BaseTileJSONView()
        view.request = RequestFactory().get("/tilejson")
        urls = view.get_tile_urls("/features/{z}/{x}/{y}")
        self.assertEqual(urls, ["http://testserver/features/{z}/{x}/{y}"])

    def test_get_tile_urls_resolves_relative_url_with_request_host(self):
        view = BaseTileJSONView()
        view.request = RequestFactory().get("/api/v1/city-and-states/tiles.json")
        urls = view.get_tile_urls("{z}/{x}/{y}")
        self.assertEqual(urls, ["http://testserver/api/v1/city-and-states/{z}/{x}/{y}"])

    @override_settings(
        VECTOR_TILES_URLS=[
            "https://tiles1.example.com/",
            "https://tiles2.example.com/",
        ]
    )
    def test_get_tile_urls_resolves_relative_url_with_vector_tiles_urls(self):
        view = BaseTileJSONView()
        view.request = RequestFactory().get("/api/v1/city-and-states/tiles.json")
        urls = view.get_tile_urls("{z}/{x}/{y}")

        self.assertEqual(
            urls,
            [
                "https://tiles1.example.com/api/v1/city-and-states/{z}/{x}/{y}",
                "https://tiles2.example.com/api/v1/city-and-states/{z}/{x}/{y}",
            ],
        )


class BaseVectorTileViewTestCase(TestCase):
    def test_get_layer_tiles_raises_when_no_layers_defined(self):
        view = BaseVectorTileView()
        with self.assertRaisesRegex(ImproperlyConfigured, "No layers defined"):
            view.get_layer_tiles(0, 0, 0)

    @override_settings(VECTOR_TILES_CONTENT_TYPE="application/x-protobuf")
    def test_get_content_type_reads_dynamic_setting_and_class_override(self):
        self.assertEqual(
            BaseVectorTileView().get_content_type(), "application/x-protobuf"
        )

        class CustomContentTypeView(BaseVectorTileView):
            content_type = "application/vnd.custom"

        self.assertEqual(
            CustomContentTypeView().get_content_type(), "application/vnd.custom"
        )

    def test_get_content_status_returns_204_when_tile_is_empty(self):
        class EmptyTileView(BaseVectorTileView):
            layers = [DummyLayer(tile_bytes=b"")]

        content, status = EmptyTileView().get_content_status(0, 0, 0)
        self.assertEqual(content, b"")
        self.assertEqual(status, 204)

    def test_get_base_url_returns_none_by_default(self):
        view = BaseVectorTileView()
        self.assertIsNone(view.get_base_url())

    def test_package_includes_pep561_py_typed_marker(self):
        marker = Path(vectortiles.__file__).resolve().parent / "py.typed"
        self.assertTrue(marker.is_file())

    def test_validate_tile_coordinates(self):
        self.assertTrue(BaseVectorTileView.validate_tile_coordinates(0, 0, 0))
        self.assertTrue(BaseVectorTileView.validate_tile_coordinates(1, 1, 1))
        self.assertTrue(BaseVectorTileView.validate_tile_coordinates(30, 0, 0))
        self.assertFalse(BaseVectorTileView.validate_tile_coordinates(-1, 0, 0))
        self.assertFalse(BaseVectorTileView.validate_tile_coordinates(31, 0, 0))
        self.assertFalse(BaseVectorTileView.validate_tile_coordinates(0, 1, 0))
        self.assertFalse(BaseVectorTileView.validate_tile_coordinates(0, 0, 1))
        self.assertFalse(BaseVectorTileView.validate_tile_coordinates(1, -1, 0))
        self.assertFalse(BaseVectorTileView.validate_tile_coordinates(1, 0, 2))

    def test_get_content_status_returns_invalid_tile_status_for_out_of_bounds(self):
        class CustomInvalidStatusView(BaseVectorTileView):
            layers = [DummyLayer(tile_bytes=b"tile")]
            invalid_tile_status = 404

        self.assertEqual(
            CustomInvalidStatusView().get_content_status(0, 1, 0), (b"", 404)
        )
