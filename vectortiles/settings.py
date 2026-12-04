from django.conf import settings

DEFAULTS = {
    "VECTOR_TILES_CONTENT_TYPE": "application/vnd.mapbox-vector-tile",
    "VECTOR_TILES_EXTENSION": "mvt",
    "VECTOR_TILES_BACKEND": "vectortiles.backends.postgis",
    "VECTOR_TILES_URLS": None,
}


def __getattr__(name):
    if name in DEFAULTS:
        return getattr(settings, name, DEFAULTS[name])
    msg = f"module {__name__!r} has no attribute {name!r}"
    raise AttributeError(msg)
