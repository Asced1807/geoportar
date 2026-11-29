import subprocess
import time
import sys


def run_services():
    print("🚀 Iniciando Geoportal RD...")

    # 1. Iniciar FastAPI (El Motor)
    # Usamos sys.executable para asegurar que use el mismo entorno de 'uv'
    backend = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "main:app",
            "--host",
            "127.0.0.1",
            "--port",
            "8000",
        ]
    )
    print("✅ Backend (FastAPI) iniciado en el puerto 8000")

    # Esperar un par de segundos para que el motor arranque bien
    time.sleep(2)

    # 2. Iniciar Streamlit (La Interfaz)
    try:
        frontend = subprocess.Popen(
            [sys.executable, "-m", "streamlit", "run", "app.py"]
        )
        print("✅ Frontend (Streamlit) iniciado en el puerto 8501")

        # Mantener el script vivo mientras los procesos corran
        backend.wait()
        frontend.wait()
    except KeyboardInterrupt:
        print("\n🛑 Apagando servicios...")
        backend.terminate()
        frontend.terminate()
        print("👋 ¡Hasta luego!")


if __name__ == "__main__":
    run_services()
