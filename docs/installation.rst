============
Installation
============

Requirements
************

* Python >= 3.11 and Django >= 5.2
* GeoDjango required libraries (see `GeoDjango installation <https://docs.djangoproject.com/en/stable/ref/contrib/gis/install/geolibs/>`_)

PostGIS 3.1+ backend (default)
******************************

* PostgreSQL with PostGIS 3.1+ extension enabled (minimum version supported by Django 5.2; see `PostGIS installation <https://docs.djangoproject.com/en/stable/ref/contrib/gis/install/postgis/>`_)
* Configure Django to use the ``django.contrib.gis.db.backends.postgis`` database backend.

PostGIS 3.1+ backend usage
**************************

* You need a PostgreSQL database with PostGIS 3.1+ extension enabled (required by Django 5.2+). (See `<https://docs.djangoproject.com/en/stable/ref/contrib/gis/install/postgis/>`_)

* You need to enable and use **django.contrib.gis.db.backends.postgis** database backend.

.. code-block:: bash

   pip install "psycopg[binary]"  # or psycopg2-binary
   pip install django-vectortiles


Python backend (non-PostGIS databases)
**************************************

If you use another spatial backend (such as SpatiaLite) or do not want to rely on PostGIS:

.. code-block:: bash

   pip install "django-vectortiles[python]"

This installs the ``mapbox_vector_tile`` package and its dependencies. Then configure your Django ``settings.py``:

.. code-block:: python

   VECTOR_TILES_BACKEND = "vectortiles.backends.python"
