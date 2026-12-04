=====
Usage
=====

A vector tile is composed of vector layers which represent different kinds of data. Each layer is composed of features.

To start using django-vectortiles, you need GeoDjango models with geometries.

Then, you need to describe how your data will be embedded in tiles.

Start by creating vector layers for your data...

.. code-block:: python

    # in your app models.py
    from django.contrib.gis.db import models


    class City(models.Model):
        name = models.CharField(max_length=250)
        city_code = models.CharField(max_length=10, unique=True)
        population = models.IntegerField(default=0)
        geom = models.MultiPolygonField(srid=4326)


    # in a vector_layers.py file (for example)
    from vectortiles import VectorLayer
    from your_app.models import City


    class CityVectorLayer(VectorLayer):
        model = City  # or set queryset / override get_queryset()
        id = "cities"  # layer id in your vector tile (can also override get_id())
        id_field = "id"  # optional integer field used as MVT feature id (enables MapLibre setFeatureState)
        tile_fields = ("city_code", "name")  # fields to include in tile
        min_zoom = 10  # minimum zoom level to include layer; avoid embedding data not shown in your style

.. note::

    With the PostGIS backend (PostGIS 3.1+), ``ST_TileEnvelope`` is used with a ``margin`` matching ``tile_buffer / tile_extent`` so features located in the buffer zone near tile edges are preserved. If your geometry column is already stored in ``SRID=3857``, ``ST_Transform`` is automatically skipped for better performance. You can also override ``mvt_geom_name`` on your PostGIS ``VectorLayer`` if your model already defines a field named ``geom_prepared``.


Well, your vector layer is ready. The next step is to create a tile view to serve it.


Simple layer tile view
**********************

.. code-block:: python

    # in your view file
    from your_app.vector_layers import CityVectorLayer
    from vectortiles.views import MVTView


    class CityTileView(MVTView):
        layer_classes = [CityVectorLayer]  # or override get_layer_classes() / get_layers()

    # in your urls file
    from your_app import views

    urlpatterns = [
        ...
        views.CityTileView.get_url(),  # serve tiles at default /citytileview/<int:z>/<int:x>/<int:y>
        ...
    ]

.. note::

    Requests with invalid XYZ tile coordinates (``z`` outside ``0..30``, or ``x`` / ``y`` outside ``0..2**z - 1``) are rejected without querying the database, returning HTTP ``400`` by default (customizable via ``BaseVectorTileView.invalid_tile_status``).

Multiple layer tile view
************************

As the MVT specification allows it, you can embed multiple layers in a single tile.

Let's create a second layer.


.. code-block:: python

    # in your app models.py
    class State(models.Model):
        name = models.CharField(max_length=250)
        state_code = models.CharField(max_length=10, unique=True)
        geom = models.MultiPolygonField(srid=4326)

    # in vector_layers.py file
    class StateVectorLayer(VectorLayer):
        model = State
        id = "states"
        tile_fields = ("state_code", "name")
        min_zoom = 3

    # in your view file
    class CityAndStateTileView(MVTView):
        layer_classes = [CityVectorLayer, StateVectorLayer]

    # in your urls file
    urlpatterns = [
        ...
        views.CityAndStateTileView.get_url(),  # serve tiles at default /cityandstatetileview/<int:z>/<int:x>/<int:y>
        # views.CityAndStateTileView.get_url(prefix="tiles")  # serve tiles at /tiles/<int:z>/<int:x>/<int:y>
        ...
    ]

.. note::

    When using the PostGIS backend, multiple ``VectorLayer`` classes sharing the same database connection are automatically combined into a **single SQL query** using PostgreSQL ``bytea`` concatenation (``||``). Layers that override ``get_tile()`` (for example, to implement per-layer caching) automatically fall back to calling ``get_tile()`` individually.

Using TileJSON
**************

It is a good practice to use TileJSON to tell your map library how to fetch your tiles and their layer definitions.
django-vectortiles provides ``TileJSONView`` for this purpose.

TileJSON and tile views share common metadata such as vector layers definitions, so factor them in a shared mixin:

.. code-block:: python

    # in your views.py file
    from vectortiles.views import MVTView, TileJSONView


    class CityAndStateBaseLayer:
        layer_classes = [CityVectorLayer, StateVectorLayer]
        prefix_url = "city-and-states"


    class CityAndStateTileView(CityAndStateBaseLayer, MVTView):
        pass


    class CityAndStateTileJSON(CityAndStateBaseLayer, TileJSONView):
        tile_url = "/city-and-states/{z}/{x}/{y}"


    # in your urls.py file
    from django.urls import path
    from your_app import views

    urlpatterns = [
        ...
        views.CityAndStateTileView.get_url(),  # serve tiles at /city-and-states/<int:z>/<int:x>/<int:y>
        views.CityAndStateTileJSON.get_url(),  # serve tilejson at /city-and-states/tiles.json
        # views.CityAndStateTileJSON.get_url(url_name="city-tilejson")
        # views.CityAndStateTileJSON.get_url(prefix="custom", tile_url=views.CityAndStateTileView.get_url())
        ...
    ]

Now you can use your tiles with a map library like MapLibre GL JS directly with the provided TileJSON.

.. note::

    By default, ``TileJSONView.get_url()`` uses a relative tile URL (``{z}/{x}/{y}``), resolved against the TileJSON endpoint URL. When ``MVTView`` and ``TileJSONView`` share the same URL prefix (including any parent ``include()`` prefix), the tile URLs in the TileJSON response are computed automatically without passing any extra parameter.

    If your tile view is mounted under a different prefix or uses a custom URL pattern, you can either:

    * pass ``tile_url`` to ``get_url()`` (as a string such as ``"/tiles/{z}/{x}/{y}"``, or as a ``URLPattern`` returned by ``YourTileView.get_url()``),
    * set the ``tile_url`` attribute on your ``TileJSONView`` subclass, or
    * override ``get_tile_url()`` (for instance using Django's ``reverse()`` when the tile view is mounted under a different ``include()`` prefix).

    You can also customize the TileJSON endpoint with ``prefix``, ``url_name``, and ``filename`` (defaults to ``tiles.json``).

.. warning::

    By default, the incoming request host and scheme are used to build tile URLs in TileJSON. Make sure Django's SSL/proxy settings (e.g. ``SECURE_PROXY_SSL_HEADER``) are properly configured if you serve behind a reverse proxy with ``https://``.

.. note::

    If your application is hosted behind multiple tile hostnames or CDNs, you can configure ``VECTOR_TILES_URLS`` in ``settings.py`` so TileJSON exposes several tile URLs for parallel loading:

    .. code-block:: python

        # in settings.py
        ALLOWED_HOSTS = [
            "a.tiles.example.com",
            "b.tiles.example.com",
            "c.tiles.example.com",
        ]

        VECTOR_TILES_URLS = [
            "https://a.tiles.example.com",
            "https://b.tiles.example.com",
            "https://c.tiles.example.com",
        ]


More complex multiple layer tile view
*************************************

You can customize the geometry data embedded in your tiles using GeoDjango annotations:


.. code-block:: python

    from django.contrib.gis.db.models.functions import Area, Centroid


    class CityCentroidVectorLayer(VectorLayer):
        queryset = City.objects.annotate(
            centroid=Centroid("geom"),  # compute the city centroid
            area=Area("geom"),  # compute the city area
        )
        geom_field = "centroid"  # use the centroid annotation as feature geometry
        id = "city_centroids"
        tile_fields = ("name", "city_code", "area", "population")
        min_zoom = 7  # show city labels starting at zoom 7


Dynamic / related model tile view
*********************************

When a tile view depends on URL parameters (for example, serving features belonging to a specific ``Layer`` object), instantiate your ``VectorLayer`` dynamically in ``get_layers()``:

.. code-block:: python

    # in your app models.py
    from django.contrib.gis.db import models


    class Layer(models.Model):
        name = models.CharField(max_length=250)


    class Feature(models.Model):
        geom = models.GeometryField(srid=4326)
        name = models.CharField(max_length=250)
        layer = models.ForeignKey(Layer, on_delete=models.CASCADE, related_name="features")


    # in your vector_layers.py file
    from vectortiles import VectorLayer


    class DynamicLayerVectorLayer(VectorLayer):
        tile_fields = ("name",)

        def __init__(self, layer_instance):
            self.layer_instance = layer_instance

        def get_id(self):
            return self.layer_instance.name

        def get_queryset(self, *args, **kwargs):
            return self.layer_instance.features.all()


    # in your views.py file
    from django.shortcuts import get_object_or_404
    from vectortiles.views import MVTView
    from your_app.models import Layer
    from your_app.vector_layers import DynamicLayerVectorLayer


    class LayerTileView(MVTView):
        def get_layers(self):
            layer = get_object_or_404(Layer, pk=self.kwargs["pk"])
            return [DynamicLayerVectorLayer(layer)]


    # in your urls.py file
    from django.urls import path
    from your_app import views


    urlpatterns = [
        ...
        path(
            "layer/<int:pk>/tile/<int:z>/<int:x>/<int:y>",
            views.LayerTileView.as_view(),
            name="layer-tile",
        ),
        ...
    ]


Django REST Framework
*********************

django-vectortiles provides ``MVTAPIView``, ``TileJSONAPIView``, and ``MVTRenderer`` for Django REST Framework integration:

.. code-block:: python

    # in your views.py file
    from rest_framework import viewsets
    from rest_framework.decorators import action
    from rest_framework.response import Response

    from vectortiles.mixins import BaseVectorTileView
    from vectortiles.rest_framework.renderers import MVTRenderer
    from vectortiles.rest_framework.views import MVTAPIView
    from your_app.models import Feature
    from your_app.vector_layers import FeatureVectorLayer


    # Option 1: dedicated APIView
    class FeatureAPIView(MVTAPIView):
        layer_classes = [FeatureVectorLayer]


    # Option 2: custom action on a ViewSet
    class FeatureViewSet(BaseVectorTileView, viewsets.ModelViewSet):
        queryset = Feature.objects.all()
        layer_classes = [FeatureVectorLayer]

        @action(
            detail=False,
            methods=["get"],
            renderer_classes=(MVTRenderer,),
            url_path=r"tiles/(?P<z>\d+)/(?P<x>\d+)/(?P<y>\d+)",
            url_name="tile",
        )
        def tile(self, request, z, x, y, *args, **kwargs):
            content, status = self.get_content_status(int(z), int(x), int(y))
            return Response(content, status=status)


    # in your urls.py file
    from django.urls import include, path
    from rest_framework.routers import SimpleRouter

    router = SimpleRouter()
    router.register(r"features", FeatureViewSet, basename="features")

    urlpatterns = [
        ...
        path(
            "features/api-tiles/<int:z>/<int:x>/<int:y>",
            FeatureAPIView.as_view(),
            name="feature-tile-drf",
        ),
        path("", include(router.urls)),
        ...
    ]


MapLibre GL JS Example
**********************

.. code-block:: html

    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport"
              content="width=device-width, user-scalable=no, initial-scale=1.0, maximum-scale=1.0, minimum-scale=1.0">
        <meta http-equiv="X-UA-Compatible" content="ie=edge">
        <title>MapLibre GL JS example</title>
        <style>
            html, body {
                margin: 0;
                padding: 0;
            }
        </style>
        <link href="https://unpkg.com/maplibre-gl@5/dist/maplibre-gl.css" rel="stylesheet"/>
    </head>
    <body>
    <div id="map" style="width: 100%; height: 100vh"></div>
    <script src="https://unpkg.com/maplibre-gl@5/dist/maplibre-gl.js"></script>

    <script>
        const map = new maplibregl.Map({
            container: "map",
            hash: true,
            style: "https://demotiles.maplibre.org/style.json",
            center: [1.77, 44.498],
            zoom: 8
        });
        map.addControl(new maplibregl.NavigationControl({visualizePitch: true}), "top-right");
        map.addControl(new maplibregl.ScaleControl({maxWidth: 80, unit: "metric"}));

        map.on("load", function () {
            map.addSource("layers", {
                type: "vector",
                url: '{% url "city-tilejson" %}'
            });
            map.addLayer({
                id: "cities",
                type: "line",
                filter: ["==", ["geometry-type"], "Polygon"],
                source: "layers",
                "source-layer": "cities",
                layout: {
                    "line-cap": "round",
                    "line-join": "round"
                },
                paint: {
                    "line-opacity": 0.4,
                    "line-color": "#3636a8",
                    "line-width": 0.5,
                    "line-dasharray": [10, 10]
                }
            });
            map.addLayer({
                id: "cities_marker",
                type: "symbol",
                source: "layers",
                "source-layer": "city_centroids",
                minzoom: 10,
                maxzoom: 12,
                layout: {
                    "symbol-placement": "point",
                    "text-field": ["get", "name"],
                    "text-size": 14
                },
                paint: {
                    "text-color": "#3636a8",
                    "text-halo-color": "rgba(255,255,255,0.7)",
                    "text-halo-width": 1.5
                }
            });

            const popup = new maplibregl.Popup({
                closeButton: false,
                closeOnClick: false
            });

            map.on("mouseenter", "cities_marker", function (e) {
                map.getCanvas().style.cursor = "pointer";
                const coordinates = e.features[0].geometry.coordinates.slice();
                const props = e.features[0].properties;
                const description = `${props.name} (${props.population} hab.)`;

                while (Math.abs(e.lngLat.lng - coordinates[0]) > 180) {
                    coordinates[0] += e.lngLat.lng > coordinates[0] ? 360 : -360;
                }
                popup.setLngLat(coordinates).setHTML(description).addTo(map);
            });

            map.on("mouseleave", "cities_marker", function () {
                map.getCanvas().style.cursor = "";
                popup.remove();
            });
        });
    </script>
    </body>
    </html>


Cache policy
************

Generating vector tiles dynamically hits PostGIS on every uncached request. Because tiles for a given ``(z, x, y)`` are immutable until the underlying data changes, caching is strongly recommended in production.

HTTP & CDN caching
------------------

You can apply Django's standard cache decorators directly on your ``MVTView``:

.. code-block:: python

    from django.utils.decorators import method_decorator
    from django.views.decorators.cache import cache_control, cache_page
    from vectortiles.views import MVTView


    @method_decorator(cache_control(public=True, max_age=3600), name="dispatch")
    @method_decorator(cache_page(3600), name="dispatch")
    class CachedCityTileView(MVTView):
        layer_classes = [CityVectorLayer]

Compression
-----------

MVT tiles use Protocol Buffers and typically shrink by **60% to 80%** with gzip/brotli compression. Enable Django's ``django.middleware.gzip.GZipMiddleware`` or configure gzip/brotli compression at your reverse proxy / CDN level for ``application/vnd.mapbox-vector-tile``.

Custom server-side cache with empty tile support
------------------------------------------------

If you implement custom caching in ``get_content_status()``, make sure empty tiles (``b""``) still return HTTP ``204`` on cache hits and use a single ``cache.get()`` lookup with a sentinel value:

.. code-block:: python

    from django.core.cache import cache
    from vectortiles.views import MVTView

    _CACHE_MISS = object()


    class CustomCachedTileView(MVTView):
        layer_classes = [CityVectorLayer]

        def get_content_status(self, z, x, y):
            cache_key = f"cities-tile:{z}:{x}:{y}"
            tile = cache.get(cache_key, _CACHE_MISS)
            if tile is _CACHE_MISS:
                tile, status = super().get_content_status(z, x, y)
                cache.set(cache_key, tile, timeout=3600)
                return tile, status
            return (tile, 200) if tile else (tile, 204)
