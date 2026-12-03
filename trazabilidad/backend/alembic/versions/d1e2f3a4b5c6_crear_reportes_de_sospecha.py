"""crear tablas reportesospecha y reportesospechaevidencia (CU-023)

Los modelos ya existian pero ninguna migracion creaba las tablas, por lo que una
base vacia migrada con `alembic upgrade head` no las tenia. En Supabase/Railway
ya existen, por eso cada paso comprueba antes de crear.

Revision ID: d1e2f3a4b5c6
Revises: c7d8e9f0a1b2
Create Date: 2026-12-03
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = 'd1e2f3a4b5c6'
down_revision: Union[str, Sequence[str], None] = 'c7d8e9f0a1b2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TIPO_ANOMALIA = ('fraude_autenticidad', 'empaque_vulnerado', 'discrepancia_serial')
ESTADO_REPORTE = ('pendiente', 'en_revision', 'resuelta', 'rechazada')
GRAVEDAD_REPORTE = ('baja', 'media', 'alta', 'critica')


def _enum(nombre: str, valores: tuple) -> postgresql.ENUM:
    return postgresql.ENUM(*valores, name=nombre, create_type=False)


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    # Los tipos enum se crean solo si no existen (checkfirst)
    for nombre, valores in (
        ('tipo_anomalia_enum', TIPO_ANOMALIA),
        ('estado_reporte_enum', ESTADO_REPORTE),
        ('gravedad_reporte_enum', GRAVEDAD_REPORTE),
    ):
        postgresql.ENUM(*valores, name=nombre).create(bind, checkfirst=True)

    if not inspector.has_table('reportesospecha'):
        op.create_table(
            'reportesospecha',
            sa.Column('idreporte', sa.Integer(), autoincrement=True, nullable=False),
            sa.Column('codigoticket', sa.String(length=32), nullable=False),
            sa.Column('idtenant', sa.Integer(), nullable=False),
            sa.Column('idunidad', sa.Integer(), nullable=False),
            sa.Column('idusuario', sa.Integer(), nullable=True),
            sa.Column('tipoanomalia', _enum('tipo_anomalia_enum', TIPO_ANOMALIA), nullable=False),
            sa.Column('descripcion', sa.Text(), nullable=False),
            sa.Column('latitud', sa.Numeric(10, 6), nullable=True),
            sa.Column('longitud', sa.Numeric(10, 6), nullable=True),
            sa.Column('estado', _enum('estado_reporte_enum', ESTADO_REPORTE), nullable=False),
            sa.Column('gravedad', _enum('gravedad_reporte_enum', GRAVEDAD_REPORTE), nullable=False),
            sa.Column('observacionresolucion', sa.Text(), nullable=True),
            sa.Column('idalerta', sa.Integer(), nullable=True),
            sa.Column('score_ml', sa.Numeric(5, 4), nullable=True),
            sa.Column('sugerencia_ml', sa.String(length=50), nullable=True),
            sa.Column('creadoen', sa.DateTime(), nullable=False),
            sa.Column('actualizadoen', sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(['idtenant'], ['tenant.idtenant']),
            sa.ForeignKeyConstraint(['idunidad'], ['unidadproducto.idunidad']),
            sa.ForeignKeyConstraint(['idusuario'], ['usuario.idusuario']),
            sa.ForeignKeyConstraint(['idalerta'], ['alerta.idalerta']),
            sa.PrimaryKeyConstraint('idreporte'),
        )
        op.create_index('ix_reportesospecha_codigoticket', 'reportesospecha', ['codigoticket'], unique=True)
        op.create_index('ix_reportesospecha_idtenant', 'reportesospecha', ['idtenant'])
        op.create_index('ix_reportesospecha_idunidad', 'reportesospecha', ['idunidad'])
        op.create_index('ix_reportesospecha_estado', 'reportesospecha', ['estado'])
        op.create_index('ix_reportesospecha_creadoen', 'reportesospecha', ['creadoen'])

    if not inspector.has_table('reportesospechaevidencia'):
        op.create_table(
            'reportesospechaevidencia',
            sa.Column('idevidencia', sa.Integer(), autoincrement=True, nullable=False),
            sa.Column('idreporte', sa.Integer(), nullable=False),
            sa.Column('nombrearchivo', sa.String(length=255), nullable=False),
            sa.Column('tipomime', sa.String(length=100), nullable=False),
            sa.Column('tamanobytes', sa.Integer(), nullable=False),
            sa.Column('urlalmacenamiento', sa.String(length=500), nullable=False),
            sa.Column('hashsha256', sa.String(length=64), nullable=False),
            sa.Column('creadoen', sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(['idreporte'], ['reportesospecha.idreporte']),
            sa.PrimaryKeyConstraint('idevidencia'),
        )
        op.create_index('ix_reportesospechaevidencia_idreporte', 'reportesospechaevidencia', ['idreporte'])


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if inspector.has_table('reportesospechaevidencia'):
        op.drop_table('reportesospechaevidencia')
    if inspector.has_table('reportesospecha'):
        op.drop_table('reportesospecha')
    for nombre in ('gravedad_reporte_enum', 'estado_reporte_enum', 'tipo_anomalia_enum'):
        op.execute(f'DROP TYPE IF EXISTS {nombre}')
