from django.utils.module_loading import import_string

from vectortiles import settings as app_settings
from vectortiles._version import __version__

VectorLayer = import_string(f"{app_settings.VECTOR_TILES_BACKEND}.VectorLayer")

__all__ = ["VectorLayer", "__version__"]
