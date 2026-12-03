"""Seam hacia P6: anclaje en blockchain de registros que no son eventos de transporte.

Lo usan CU-041 (reparaciones) y CU-043 (transferencias). Igual que la notarización de ventas
es best-effort: si la red falla o no está configurada, el registro principal NO se revierte;
solo queda sin `txhash` (y el error en el log).
"""
import hashlib
import json
import logging
from datetime import datetime
from typing import Any, Dict, Optional, Tuple

from app.services.blockchain.registry_service import blockchain_registry

logger = logging.getLogger(__name__)

# Rangos de eventId reservados para que no choquen con `eventotrazabilidad.idevento`
# (el contrato rechaza un eventId repetido).
BASE_EVENTO_REPARACION = 2_000_000_000
BASE_EVENTO_TRANSFERENCIA = 3_000_000_000


def calcular_payload_hash(payload: Dict[str, Any]) -> str:
    """SHA-256 (hex) del payload canónico: JSON con claves ordenadas y sin espacios."""
    crudo = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str)
    return hashlib.sha256(crudo.encode("utf-8")).hexdigest()


def notarizar_registro(
    *, base_evento: int, idregistro: int, idtenant: int, tipo_evento: str,
    fecha: datetime, payload: Dict[str, Any],
) -> Tuple[str, Optional[str]]:
    """Devuelve (payloadhash, txhash). txhash es None si no se pudo anclar."""
    payloadhash = calcular_payload_hash(payload)
    try:
        txhash = blockchain_registry.anchor_hash(
            base_evento + idregistro, payloadhash, idtenant, fecha, tipo_evento
        )
    except Exception:
        logger.exception("No se pudo anclar %s #%s en blockchain (best-effort)", tipo_evento, idregistro)
        txhash = None
    return payloadhash, txhash
