"""Puerta de notificaciones push (CU-005 / CU-040).

Implementación por defecto sin proveedor externo: las notificaciones quedan
registradas en la tabla `notificacion` (in-app) y el envío push es un no-op.
Cuando se configure Firebase/APNs se sustituye la implementación sin tocar los
controladores.
"""
from typing import Callable, List, Optional, Sequence
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.cu002_usuarios.usuario_tenant import UsuarioTenant
from app.models.cu003_roles_permisos.role import Role
from app.models.cu003_roles_permisos.usuario_tenant_rol import UsuarioTenantRol
from app.models.cu005_bitacora.notification import Notificacion

# Los proveedores externos (FCM/APNs) se registran aquí en el arranque de la app.
# Cada proveedor recibe (idtenant, titulo, contenido, enlaceaccion) y puede ser
# un no-op hasta configurar credenciales.
PushProvider = Callable[[int, str, str, Optional[str]], None]
_push_providers: List[PushProvider] = []


def register_push_provider(provider: PushProvider) -> None:
    _push_providers.append(provider)


class PushGateway:
    @staticmethod
    def notify_tenant(
        db: Session,
        idtenant: int,
        titulo: str,
        contenido: str,
        enlaceaccion: Optional[str] = None,
        max_usuarios: int = 50,
        roles: Optional[Sequence[str]] = None,
    ) -> int:
        """Notifica a los usuarios de la empresa; con `roles` solo a quienes tengan alguno de ellos."""
        consulta = select(UsuarioTenant.idusuariotenant).where(UsuarioTenant.idtenant == idtenant)
        if roles:
            consulta = (
                consulta.join(UsuarioTenantRol, UsuarioTenantRol.idusuariotenant == UsuarioTenant.idusuariotenant)
                .join(Role, Role.idrol == UsuarioTenantRol.idrol)
                .where(Role.nombrerol.in_(list(roles)))
                .distinct()
            )
        idut_list = db.execute(consulta.limit(max_usuarios)).scalars().all()
        for idut in idut_list:
            db.add(
                Notificacion(
                    idusuariotenant=idut,
                    titulo=titulo[:100],
                    contenido=contenido,
                    leida=False,
                    fechaenvio=datetime.utcnow(),
                    enlaceaccion=enlaceaccion,
                )
            )
        for proveedor in _push_providers:
            proveedor(idtenant, titulo[:100], contenido, enlaceaccion)
        return len(idut_list)


    @staticmethod
    def notify_user(
        db: Session,
        idusuariotenant: int,
        titulo: str,
        contenido: str,
        enlaceaccion: Optional[str] = None,
    ) -> None:
        """Notificación in-app dirigida a un solo usuario de la empresa."""
        db.add(
            Notificacion(
                idusuariotenant=idusuariotenant,
                titulo=titulo[:100],
                contenido=contenido,
                leida=False,
                fechaenvio=datetime.utcnow(),
                enlaceaccion=enlaceaccion,
            )
        )


push_gateway = PushGateway()
