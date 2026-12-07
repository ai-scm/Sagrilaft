"""Quitar la columna clasificacion_actividad de formularios.

El campo «Clasificación de Actividad» del Paso 2 (Comercializador, Distribuidor,
Representante, Fabricante, Importador) ya no se pide en el formulario. El equipo
confirmó que no hay datos de ese campo que deban conservarse.

No confundir con `actividad_clasificacion` (Paso 7), que vive en
`clasificacion_tributaria_formulario` y no se toca.

El downgrade vuelve a crear la columna vacía: los valores borrados no se recuperan.
"""
from alembic import op
import sqlalchemy as sa

revision = "p76f89a012bc"
down_revision = "o65e78f901ab"
branch_labels = None
depends_on = None


def upgrade():
    op.drop_column("formularios", "clasificacion_actividad")


def downgrade():
    op.add_column("formularios", sa.Column("clasificacion_actividad", sa.String(), nullable=True))
