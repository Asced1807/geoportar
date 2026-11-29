"""Cliente de Redis compartido por toda la API (caché de mapas y resultados de ML)."""

import json

import redis

from config import REDIS_HOST, REDIS_PASSWORD, REDIS_PORT, REDIS_USER

r_cache = redis.Redis(
    host=REDIS_HOST,
    port=REDIS_PORT,
    username=REDIS_USER,
    password=REDIS_PASSWORD,
    decode_responses=True,
    socket_connect_timeout=5,
    retry_on_timeout=True,
)


def leer(clave: str):
    """Devuelve el valor cacheado (ya convertido de JSON) o None si no hay o Redis falla."""
    try:
        valor = r_cache.get(clave)
        return json.loads(valor) if valor else None
    except Exception:
        return None


def guardar(clave: str, valor, segundos: int) -> None:
    try:
        r_cache.setex(clave, segundos, json.dumps(valor, default=str))
    except Exception:
        pass


def borrar_prefijo(prefijo: str) -> None:
    """Invalida todas las claves que empiezan por el prefijo (p. ej. al llegar un reporte nuevo)."""
    try:
        for clave in r_cache.scan_iter(f"{prefijo}*"):
            r_cache.delete(clave)
    except Exception:
        pass
