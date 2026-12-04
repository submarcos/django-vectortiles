import re

import mercantile
from django.test import TestCase

from test_vectortiles.test_app.models import Feature
from vectortiles.backends.postgis.functions import MakeEnvelope


class MakeEnvelopeTestCase(TestCase):
    def test_implicitly_transform_to_base_srid(self):
        expected_transform = re.compile(
            r"ST_Transform\(\(?ST_MAKEENVELOPE\(-20037508\.342789244, -20037508\.342789244, 20037508\.342789244, 20037508\.342789244, 3857\)\)?, 4326\)"
        )

        features = Feature.objects.filter(
            geom__intersects=MakeEnvelope(*mercantile.xy_bounds(0, 0, 0), 3857)
        )

        self.assertRegex(str(features.query), expected_transform)
