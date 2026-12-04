========
Settings
========

All settings are optional and configured in your Django ``settings.py``.

``VECTOR_TILES_BACKEND``
************************

* **Default**: ``"vectortiles.backends.postgis"``
* **Description**: Dotted path to the module exposing ``VectorLayer``. Set to ``"vectortiles.backends.python"`` to generate tiles in Python with ``mapbox_vector_tile`` instead of PostGIS ``ST_AsMVT``.

``VECTOR_TILES_CONTENT_TYPE``
*****************************

* **Default**: ``"application/vnd.mapbox-vector-tile"``
* **Description**: HTTP ``Content-Type`` header returned by ``MVTView`` and ``MVTRenderer``.

``VECTOR_TILES_EXTENSION``
**************************

* **Default**: ``"mvt"``
* **Description**: Format name used by Django REST Framework's ``MVTRenderer``.

``VECTOR_TILES_URLS``
*********************

* **Default**: ``None``
* **Description**: Optional list of host base URLs used by ``TileJSONView.get_tile_urls()`` to expose multiple tile endpoints in TileJSON (useful for parallel tile fetching across hostnames/CDNs).

.. code-block:: python

    VECTOR_TILES_URLS = [
        "https://a.tiles.example.com",
        "https://b.tiles.example.com",
        "https://c.tiles.example.com",
    ]
