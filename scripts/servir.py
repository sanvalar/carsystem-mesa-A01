"""Levanta la API con uvicorn usando HOST y PORT del entorno."""
import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(RAIZ / ".env")

import uvicorn  # noqa: E402

if __name__ == "__main__":
    host = os.getenv("HOST", "127.0.0.1")
    puerto = int(os.getenv("PORT", "8000"))
    vista = "127.0.0.1" if host in ("0.0.0.0", "::") else host
    print(f"\n  Carsystem MVP en marcha:")
    print(f"    Catálogo público ... http://{vista}:{puerto}/")
    print(f"    Panel asesor ....... http://{vista}:{puerto}/login")
    print(f"    Documentación API .. http://{vista}:{puerto}/docs\n")
    uvicorn.run("app.main:app", host=host, port=puerto, proxy_headers=True,
                forwarded_allow_ips=os.getenv("FORWARDED_ALLOW_IPS", "127.0.0.1"), app_dir=str(RAIZ))
