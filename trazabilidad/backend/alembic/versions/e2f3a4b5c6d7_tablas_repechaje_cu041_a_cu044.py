"""tablas de repechaje: reparaciones (CU-041), transferencias (CU-043) y robos (CU-044)

Revision ID: e2f3a4b5c6d7
Revises: d1e2f3a4b5c6
Create Date: 2026-12-03
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'e2f3a4b5c6d7'
down_revision: Union[str, Sequence[str], None] = 'd1e2f3a4b5c6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())

    # CU-041: ordenes de servicio tecnico y sus repuestos
    if not inspector.has_table('ordenservicio'):
        op.create_table(
            'ordenservicio',
            sa.Column('idorden', sa.Integer(), autoincrement=True, nullable=False),
            sa.Column('idtenant', sa.Integer(), nullable=False),
            sa.Column('idunidad', sa.Integer(), nullable=False),
            sa.Column('idgarantia', sa.Integer(), nullable=True),
            sa.Column('idcliente', sa.Integer(), nullable=True),
            sa.Column('codigoorden', sa.String(length=30), nullable=False),
            sa.Column('fechaingreso', sa.DateTime(), nullable=False),
            sa.Column('fechaestimada', sa.DateTime(), nullable=True),
            sa.Column('fechaentrega', sa.DateTime(), nullable=True),
            sa.Column('estado', sa.String(length=20), nullable=False),
            sa.Column('descripcionfalla', sa.Text(), nullable=False),
            sa.Column('diagnostico', sa.Text(), nullable=True),
            sa.Column('costousd', sa.Numeric(10, 2), server_default='0', nullable=False),
            sa.Column('cubiertagarantia', sa.Boolean(), server_default=sa.false(), nullable=False),
            sa.Column('txhash', sa.String(length=100), nullable=True),
            sa.Column('payloadhash', sa.String(length=100), nullable=True),
            sa.Column('idusuario', sa.Integer(), nullable=False),
            sa.Column('creadoen', sa.DateTime(), nullable=False),
            sa.Column('actualizadoen', sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(['idtenant'], ['tenant.idtenant']),
            sa.ForeignKeyConstraint(['idunidad'], ['unidadproducto.idunidad']),
            sa.ForeignKeyConstraint(['idgarantia'], ['garantiaunidad.idgarantia']),
            sa.ForeignKeyConstraint(['idcliente'], ['actorcadena.idactor']),
            sa.ForeignKeyConstraint(['idusuario'], ['usuario.idusuario']),
            sa.PrimaryKeyConstraint('idorden'),
            sa.UniqueConstraint('idtenant', 'codigoorden', name='uq_ordenservicio_tenant_codigo'),
            sa.CheckConstraint(
                "estado IN ('recibido','en_diagnostico','en_reparacion','listo','entregado','rechazado')",
                name='ck_ordenservicio_estado',
            ),
        )
        op.create_index('ix_ordenservicio_idtenant', 'ordenservicio', ['idtenant'])
        op.create_index('ix_ordenservicio_idunidad', 'ordenservicio', ['idunidad'])
        op.create_index('ix_ordenservicio_estado', 'ordenservicio', ['estado'])

    if not inspector.has_table('ordenserviciorepuesto'):
        op.create_table(
            'ordenserviciorepuesto',
            sa.Column('idrepuesto', sa.Integer(), autoincrement=True, nullable=False),
            sa.Column('idorden', sa.Integer(), nullable=False),
            sa.Column('descripcion', sa.String(length=150), nullable=False),
            sa.Column('numeroserierepuesto', sa.String(length=100), nullable=True),
            sa.Column('cantidad', sa.Integer(), nullable=False),
            sa.Column('costounitariousd', sa.Numeric(10, 2), nullable=False),
            sa.ForeignKeyConstraint(['idorden'], ['ordenservicio.idorden'], ondelete='CASCADE'),
            sa.PrimaryKeyConstraint('idrepuesto'),
            sa.CheckConstraint('cantidad > 0', name='ck_ordenserviciorepuesto_cantidad'),
            sa.CheckConstraint('costounitariousd >= 0', name='ck_ordenserviciorepuesto_costo'),
        )
        op.create_index('ix_ordenserviciorepuesto_idorden', 'ordenserviciorepuesto', ['idorden'])

    # CU-043: transferencias de propiedad e historial de propietarios
    if not inspector.has_table('transferenciapropiedad'):
        op.create_table(
            'transferenciapropiedad',
            sa.Column('idtransferencia', sa.Integer(), autoincrement=True, nullable=False),
            sa.Column('idtenant', sa.Integer(), nullable=False),
            sa.Column('idunidad', sa.Integer(), nullable=False),
            sa.Column('idcedente', sa.Integer(), nullable=False),
            sa.Column('idreceptor', sa.Integer(), nullable=True),
            sa.Column('codigo', sa.String(length=12), nullable=False),
            sa.Column('estado', sa.String(length=15), nullable=False),
            sa.Column('fechasolicitud', sa.DateTime(), nullable=False),
            sa.Column('fechavencimiento', sa.DateTime(), nullable=False),
            sa.Column('fecharespuesta', sa.DateTime(), nullable=True),
            sa.Column('nota', sa.String(length=200), nullable=True),
            sa.Column('txhash', sa.String(length=100), nullable=True),
            sa.Column('payloadhash', sa.String(length=100), nullable=True),
            sa.Column('idusuario', sa.Integer(), nullable=False),
            sa.Column('creadoen', sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(['idtenant'], ['tenant.idtenant']),
            sa.ForeignKeyConstraint(['idunidad'], ['unidadproducto.idunidad']),
            sa.ForeignKeyConstraint(['idcedente'], ['actorcadena.idactor']),
            sa.ForeignKeyConstraint(['idreceptor'], ['actorcadena.idactor']),
            sa.ForeignKeyConstraint(['idusuario'], ['usuario.idusuario']),
            sa.PrimaryKeyConstraint('idtransferencia'),
            sa.CheckConstraint(
                "estado IN ('pendiente','aceptada','rechazada','cancelada','vencida')",
                name='ck_transferenciapropiedad_estado',
            ),
        )
        op.create_index('ix_transferenciapropiedad_codigo', 'transferenciapropiedad', ['codigo'], unique=True)
        op.create_index('ix_transferenciapropiedad_idtenant', 'transferenciapropiedad', ['idtenant'])
        op.create_index('ix_transferenciapropiedad_idunidad', 'transferenciapropiedad', ['idunidad'])
        op.create_index('ix_transferenciapropiedad_estado', 'transferenciapropiedad', ['estado'])

    if not inspector.has_table('propietariounidad'):
        op.create_table(
            'propietariounidad',
            sa.Column('idpropietario', sa.Integer(), autoincrement=True, nullable=False),
            sa.Column('idtenant', sa.Integer(), nullable=False),
            sa.Column('idunidad', sa.Integer(), nullable=False),
            sa.Column('idcliente', sa.Integer(), nullable=False),
            sa.Column('desde', sa.DateTime(), nullable=False),
            sa.Column('hasta', sa.DateTime(), nullable=True),
            sa.Column('origen', sa.String(length=15), nullable=False),
            sa.Column('idventa', sa.Integer(), nullable=True),
            sa.Column('idtransferencia', sa.Integer(), nullable=True),
            sa.ForeignKeyConstraint(['idtenant'], ['tenant.idtenant']),
            sa.ForeignKeyConstraint(['idunidad'], ['unidadproducto.idunidad']),
            sa.ForeignKeyConstraint(['idcliente'], ['actorcadena.idactor']),
            sa.ForeignKeyConstraint(['idventa'], ['venta.idventa']),
            sa.ForeignKeyConstraint(['idtransferencia'], ['transferenciapropiedad.idtransferencia']),
            sa.PrimaryKeyConstraint('idpropietario'),
            sa.CheckConstraint("origen IN ('venta','transferencia')", name='ck_propietariounidad_origen'),
        )
        op.create_index('ix_propietariounidad_idtenant', 'propietariounidad', ['idtenant'])
        op.create_index('ix_propietariounidad_idunidad', 'propietariounidad', ['idunidad'])
        op.create_index('ix_propietariounidad_idcliente', 'propietariounidad', ['idcliente'])
        op.create_index(
            'uq_propietariounidad_abierto', 'propietariounidad', ['idunidad'],
            unique=True, postgresql_where=sa.text('hasta IS NULL'),
        )

    # CU-044: reportes de robo o perdida
    if not inspector.has_table('reporterobo'):
        op.create_table(
            'reporterobo',
            sa.Column('idreporte', sa.Integer(), autoincrement=True, nullable=False),
            sa.Column('idtenant', sa.Integer(), nullable=False),
            sa.Column('idunidad', sa.Integer(), nullable=True),
            sa.Column('imei', sa.String(length=50), nullable=True),
            sa.Column('numeroserie', sa.String(length=100), nullable=True),
            sa.Column('tipo', sa.String(length=10), nullable=False),
            sa.Column('estado', sa.String(length=12), nullable=False),
            sa.Column('fechahecho', sa.Date(), nullable=False),
            sa.Column('lugar', sa.String(length=150), nullable=True),
            sa.Column('descripcion', sa.Text(), nullable=True),
            sa.Column('numerodenuncia', sa.String(length=50), nullable=True),
            sa.Column('idusuarioreporta', sa.Integer(), nullable=False),
            sa.Column('fechareporte', sa.DateTime(), nullable=False),
            sa.Column('fecharesolucion', sa.DateTime(), nullable=True),
            sa.Column('observacionresolucion', sa.String(length=300), nullable=True),
            sa.Column('idusuarioresuelve', sa.Integer(), nullable=True),
            sa.ForeignKeyConstraint(['idtenant'], ['tenant.idtenant']),
            sa.ForeignKeyConstraint(['idunidad'], ['unidadproducto.idunidad']),
            sa.ForeignKeyConstraint(['idusuarioreporta'], ['usuario.idusuario']),
            sa.ForeignKeyConstraint(['idusuarioresuelve'], ['usuario.idusuario']),
            sa.PrimaryKeyConstraint('idreporte'),
            sa.CheckConstraint("tipo IN ('robo','perdida')", name='ck_reporterobo_tipo'),
            sa.CheckConstraint("estado IN ('activo','recuperado','descartado')", name='ck_reporterobo_estado'),
            sa.CheckConstraint(
                'idunidad IS NOT NULL OR imei IS NOT NULL OR numeroserie IS NOT NULL',
                name='ck_reporterobo_identificador',
            ),
        )
        op.create_index('ix_reporterobo_idtenant', 'reporterobo', ['idtenant'])
        op.create_index('ix_reporterobo_imei', 'reporterobo', ['imei'])
        op.create_index('ix_reporterobo_numeroserie', 'reporterobo', ['numeroserie'])
        op.create_index('ix_reporterobo_unidad_estado', 'reporterobo', ['idunidad', 'estado'])


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    # Orden inverso al de creacion (respeta las FKs)
    for tabla in ('reporterobo', 'propietariounidad', 'transferenciapropiedad',
                  'ordenserviciorepuesto', 'ordenservicio'):
        if inspector.has_table(tabla):
            op.drop_table(tabla)
