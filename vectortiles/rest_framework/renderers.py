from rest_framework import renderers

from vectortiles import settings as app_settings


class MVTRenderer(renderers.BaseRenderer):
    media_type = None
    format = None
    charset = None
    render_style = "binary"

    def __init__(self):
        if self.media_type is None:
            self.media_type = app_settings.VECTOR_TILES_CONTENT_TYPE
        if self.format is None:
            self.format = app_settings.VECTOR_TILES_EXTENSION

    def render(self, data, accepted_media_type=None, renderer_context=None):
        return data
