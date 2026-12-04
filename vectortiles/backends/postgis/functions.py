from django.contrib.gis.db.models import GeometryField
from django.contrib.gis.db.models.functions import GeoFunc, GeomOutputGeoFunc
from django.db.models import Func
from django.utils.functional import cached_property


class RawGeometryField(GeometryField):
    def select_format(self, compiler, sql, params):
        """
        Override compiler format to not cast as bytea.
        AsMVTGeom is used in a custom sql raw. Generated queryset should not be executed without that.
        """
        return sql, params


class MakeEnvelope(Func):
    function = "ST_MAKEENVELOPE"

    def __init__(self, *expressions, output_field=None, **extra):
        if output_field is None:
            srid = expressions[4] if len(expressions) > 4 else None
            output_field = GeometryField(srid=srid)
        super().__init__(*expressions, output_field=output_field, **extra)


class TileEnvelope(Func):
    function = "ST_TileEnvelope"
    output_field = GeometryField(srid=3857)

    def __init__(self, z, x, y, *, margin=None, **extra):
        self.margin = margin
        expressions = [z, x, y] if margin is None else [z, x, y, margin]
        super().__init__(*expressions, **extra)

    def as_sql(self, compiler, connection, **extra_context):
        if self.margin is not None:
            z_sql, z_params = compiler.compile(self.source_expressions[0])
            x_sql, x_params = compiler.compile(self.source_expressions[1])
            y_sql, y_params = compiler.compile(self.source_expressions[2])
            m_sql, m_params = compiler.compile(self.source_expressions[3])
            return (
                f"{self.function}({z_sql}, {x_sql}, {y_sql}, margin => {m_sql})",
                [*z_params, *x_params, *y_params, *m_params],
            )
        return super().as_sql(compiler, connection, **extra_context)


class AsMVTGeom(GeoFunc):
    function = "ST_ASMVTGEOM"

    @cached_property
    def output_field(self):
        return RawGeometryField()


class Simplify(GeomOutputGeoFunc):
    function = "ST_Simplify"


class SimplifyPreserveTopology(GeomOutputGeoFunc):
    function = "ST_SimplifyPreserveTopology"
