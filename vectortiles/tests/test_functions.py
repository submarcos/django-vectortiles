import re

import mercantile
from django.contrib.gis.db.models import GeometryField
from django.test import TestCase

from test_vectortiles.test_app.models import Feature
from vectortiles.backends.postgis.functions import (
    MakeEnvelope,
    Simplify,
    SimplifyPreserveTopology,
    TileEnvelope,
)


class MakeEnvelopeTestCase(TestCase):
    def test_implicitly_transform_to_base_srid(self):
        expected_transform = re.compile(
            r"ST_Transform\(\(?ST_MAKEENVELOPE\(-20037508\.342789244, -20037508\.342789244, 20037508\.342789244, 20037508\.342789244, 3857\)\)?, 4326\)"
        )

        features = Feature.objects.filter(
            geom__intersects=MakeEnvelope(*mercantile.xy_bounds(0, 0, 0), 3857)
        )

        self.assertRegex(str(features.query), expected_transform)

    def test_supports_four_arguments_without_srid(self):
        envelope = MakeEnvelope(0, 0, 1, 1)
        self.assertIsNone(envelope.output_field.srid)

    def test_respects_explicit_output_field(self):
        custom_field = GeometryField(srid=2154)
        envelope = MakeEnvelope(0, 0, 1, 1, output_field=custom_field)
        self.assertIs(envelope.output_field, custom_field)


class TileEnvelopeTestCase(TestCase):
    def test_implicitly_transforms_to_geometry_srid(self):
        features = Feature.objects.filter(geom__intersects=TileEnvelope(0, 0, 0))
        self.assertRegex(
            str(features.query),
            r"ST_Transform\(\(?ST_TileEnvelope\(0, 0, 0\)\)?, 4326\)",
        )

    def test_emits_named_margin_parameter(self):
        features = Feature.objects.filter(
            geom__intersects=TileEnvelope(1, 0, 0, margin=0.0625)
        )
        self.assertRegex(
            str(features.query),
            r"ST_Transform\(\(?ST_TileEnvelope\(1, 0, 0, margin => 0\.0625\)\)?, 4326\)",
        )


class SimplifyFunctionsTestCase(TestCase):
    def test_simplify_generates_st_simplify(self):
        qs = Feature.objects.annotate(simplified=Simplify("geom", 0.1))
        self.assertIn("ST_Simplify(", str(qs.query))

    def test_simplify_preserve_topology_generates_st_simplifypreservetopology(self):
        qs = Feature.objects.annotate(simplified=SimplifyPreserveTopology("geom", 0.1))
        self.assertIn("ST_SimplifyPreserveTopology(", str(qs.query))
