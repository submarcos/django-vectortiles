===========
Development
===========

With Docker and Docker Compose
******************************

Copy ``.env.dist`` to ``.env`` and fill in ``SECRET_KEY`` and ``POSTGRES_PASSWORD``.

.. code-block:: bash

    docker compose build
    # docker compose up
    docker compose run --rm web /code/venv/bin/python ./manage.py test


Local setup
***********

* Python >= 3.11 and Django >= 5.2
* GeoDjango system libraries (GDAL, GEOS, PROJ)
* PostgreSQL with PostGIS 3.1+ enabled
* A Python virtual environment

.. code-block:: bash

    pip install -e ".[dev]" -U
    coverage run ./manage.py test
    coverage report --show-missing

Code quality & documentation
****************************

.. code-block:: bash

    ruff check vectortiles test_vectortiles
    ruff format --check vectortiles test_vectortiles
    cd docs && make html SPHINXOPTS="-W"
