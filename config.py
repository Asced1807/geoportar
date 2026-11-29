"""Configuración de Geoportar leída de variables de entorno o del archivo .env.

Así las claves no van escritas en el código (y no se suben a GitHub).
Ver .env.example para los valores disponibles.
"""

import os
from pathlib import Path


def _cargar_env(ruta: Path) -> None:
    """Carga KEY=VALUE de un archivo .env sin pisar variables ya definidas."""
    if not ruta.exists():
        return
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#") or "=" not in linea:
            continue
        clave, valor = linea.split("=", 1)
        os.environ.setdefault(clave.strip(), valor.strip().strip('"').strip("'"))


_cargar_env(Path(__file__).resolve().parent / ".env")

DATABASE_URL = os.getenv(
    "DATABASE_URL", "postgresql://geoportar:geoportar_dev@127.0.0.1:5433/geoportal_rd"
)
REDIS_HOST = os.getenv("REDIS_HOST", "127.0.0.1")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6380"))
REDIS_USER = os.getenv("REDIS_USER", "default")
REDIS_PASSWORD = os.getenv("REDIS_PASSWORD", "geoportar_dev")
API_URL = os.getenv("API_URL", "http://127.0.0.1:8000")
