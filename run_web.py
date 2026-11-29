"""Arranca Geoportar con la interfaz web nueva (React + MapLibre + AG Grid).

  1. Levanta PostGIS y Redis (docker compose).
  2. Arranca la API (FastAPI) en http://127.0.0.1:8000.
  3. Compila la web si hace falta y la sirve en http://127.0.0.1:4173 (o en modo desarrollo con --dev, :5173).

Uso:
    python run_web.py           # versión compilada (rápida)
    python run_web.py --dev     # modo desarrollo, recarga al guardar
La interfaz antigua de Streamlit sigue disponible con: python run_app.py
"""

import argparse
import shutil
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
WEB = RAIZ / "web"


def esperar(url: str, segundos: int = 30) -> bool:
    for _ in range(segundos * 2):
        try:
            urllib.request.urlopen(url, timeout=1)
            return True
        except Exception:
            time.sleep(0.5)
    return False


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--dev", action="store_true", help="modo desarrollo de Vite (recarga en caliente)")
    p.add_argument("--sin-navegador", action="store_true")
    args = p.parse_args()

    pnpm = shutil.which("pnpm") or shutil.which("npm")
    if not pnpm:
        sys.exit("Falta Node.js (pnpm o npm) para la interfaz web.")

    subprocess.run(["docker", "compose", "up", "-d"], cwd=RAIZ, check=False)
    api = subprocess.Popen([sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", "8000"], cwd=RAIZ)
    if not esperar("http://127.0.0.1:8000/"):
        api.terminate(); sys.exit("La API no arrancó: revisa la base de datos (docker compose ps).")
    print("✅ API en http://127.0.0.1:8000  (documentación: /docs)")

    if not (WEB / "node_modules").exists():
        subprocess.run([pnpm, "install"], cwd=WEB, check=True)
    if args.dev:
        web = subprocess.Popen([pnpm, "run", "dev", "--", "--host", "127.0.0.1"], cwd=WEB)
        url = "http://127.0.0.1:5173"
    else:
        subprocess.run([pnpm, "run", "build"], cwd=WEB, check=True)
        web = subprocess.Popen([pnpm, "run", "preview", "--", "--host", "127.0.0.1"], cwd=WEB)
        url = "http://127.0.0.1:4173"
    if esperar(url):
        print(f"✅ Geoportar web en {url}")
        if not args.sin_navegador:
            webbrowser.open(url)
    try:
        web.wait()
    except KeyboardInterrupt:
        pass
    finally:
        web.terminate(); api.terminate()
        print("\n👋 Geoportar detenido.")


if __name__ == "__main__":
    main()
