from django.test import TestCase, override_settings

import vectortiles
from vectortiles import settings as app_settings
from vectortiles.backends.postgis import VectorLayer as PostGISVectorLayer
from vectortiles.backends.python import VectorLayer as PythonVectorLayer
from vectortiles.rest_framework.renderers import MVTRenderer


class SettingsTestCase(TestCase):
    def test_defaults_returned_when_not_overridden(self):
        self.assertEqual(
            app_settings.VECTOR_TILES_CONTENT_TYPE,
            "application/vnd.mapbox-vector-tile",
        )
        self.assertEqual(app_settings.VECTOR_TILES_EXTENSION, "mvt")
        self.assertEqual(
            app_settings.VECTOR_TILES_BACKEND, "vectortiles.backends.postgis"
        )
        self.assertIsNone(app_settings.VECTOR_TILES_URLS)

    @override_settings(
        VECTOR_TILES_CONTENT_TYPE="application/x-protobuf",
        VECTOR_TILES_EXTENSION="pbf",
        VECTOR_TILES_BACKEND="vectortiles.backends.python",
        VECTOR_TILES_URLS=["https://tiles.example.com"],
    )
    def test_override_settings_updates_values_dynamically(self):
        self.assertEqual(
            app_settings.VECTOR_TILES_CONTENT_TYPE, "application/x-protobuf"
        )
        self.assertEqual(app_settings.VECTOR_TILES_EXTENSION, "pbf")
        self.assertEqual(
            app_settings.VECTOR_TILES_BACKEND, "vectortiles.backends.python"
        )
        self.assertEqual(app_settings.VECTOR_TILES_URLS, ["https://tiles.example.com"])
        self.assertIs(vectortiles.VectorLayer, PythonVectorLayer)

        renderer = MVTRenderer()
        self.assertEqual(renderer.media_type, "application/x-protobuf")
        self.assertEqual(renderer.format, "pbf")

    def test_lazy_vector_layer_default_and_unknown_attribute(self):
        self.assertIs(vectortiles.VectorLayer, PostGISVectorLayer)
        with self.assertRaises(AttributeError):
            _ = vectortiles.UNKNOWN_ATTR
        with self.assertRaises(AttributeError):
            _ = app_settings.UNKNOWN_SETTING

    def test_mvt_renderer_subclass_preserves_explicit_media_type_and_format(self):
        class CustomRenderer(MVTRenderer):
            media_type = "application/x-custom-mvt"
            format = "pbf"

        renderer = CustomRenderer()
        self.assertEqual(renderer.media_type, "application/x-custom-mvt")
        self.assertEqual(renderer.format, "pbf")
