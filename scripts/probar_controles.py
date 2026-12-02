"""
Prueba automática de los controles 1, 2, 3, 4, 6 y del endpoint de Power BI con la API de demostración.
Trabaja en una base temporal: no toca carsystem.db.
Requisitos: pip install fastapi httpx python-dotenv
Uso: python scripts/probar_controles.py
"""
import os, secrets, sys, tempfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE / "seguridad"))

# Valores SOLO para esta prueba (se generan al azar, no se guardan en ningún lado)
tmp = tempfile.mkdtemp()
os.environ.update({
    "DB_PATH": os.path.join(tmp, "demo.db"),
    "SECRET_KEY": secrets.token_hex(32),
    "POWERBI_TOKEN": secrets.token_hex(16),
    "CLAVE_CLIENTE": secrets.token_urlsafe(12),
    "CLAVE_ASESOR": secrets.token_urlsafe(12),
    "CLAVE_GERENCIA": secrets.token_urlsafe(12),
})

import sqlite3
from seguridad import crear_hash
con = sqlite3.connect(os.environ["DB_PATH"])
con.executescript((BASE / "seguridad" / "esquema_seguridad.sql").read_text(encoding="utf-8"))
for correo, rol in [("asesor.prueba@carsystem.test", "asesor"), ("gerencia.prueba@carsystem.test", "gerencia")]:
    con.execute("INSERT INTO usuarios (correo, password_hash, rol) VALUES (?, ?, ?)",
                (correo, crear_hash(os.environ[f"CLAVE_{rol.upper()}"]), rol))
con.commit(); con.close()

from fastapi.testclient import TestClient
import api_demo
api_demo.preparar_catalogo()
c = TestClient(api_demo.app)

resultados = []
def revisar(control, descripcion, ok):
    resultados.append(ok)
    print(f"{'✅' if ok else '❌'} {control}: {descripcion}")

def entrar(rol):
    r = c.post("/login", json={"correo": f"{rol}.prueba@carsystem.test", "clave": os.environ[f"CLAVE_{rol.upper()}"]})
    return {"Authorization": "Bearer " + r.json()["token"]}

print("=== Prueba de controles de seguridad ===\n")
# Control 1
r = c.post("/login", json={"correo": "asesor.prueba@carsystem.test", "clave": "clave-incorrecta"})
revisar("Control 1", f"contraseña incorrecta rechazada (HTTP {r.status_code})", r.status_code == 401)
r = c.post("/login", json={"correo": "asesor.prueba@carsystem.test", "clave": os.environ["CLAVE_ASESOR"]})
revisar("Control 1", f"contraseña correcta entra (HTTP {r.status_code})", r.status_code == 200)
h = sqlite3.connect(os.environ["DB_PATH"]).execute("SELECT password_hash FROM usuarios LIMIT 1").fetchone()[0]
revisar("Control 1", f"en la base se guarda solo el hash: {h[:30]}...", ":" in h and os.environ["CLAVE_ASESOR"] not in h)

# Control 2
asesor, gerencia = entrar("asesor"), entrar("gerencia")
r = c.put("/referencias/FR-101/precio", json={"precio_cop": 1}, headers=asesor)
revisar("Control 2", f"asesor NO puede cambiar precios (HTTP {r.status_code})", r.status_code == 403)
r = c.put("/referencias/FR-101/precio", json={"precio_cop": 1})
revisar("Control 2", f"sin iniciar sesión NO puede cambiar precios (HTTP {r.status_code})", r.status_code == 401)
r = c.put("/referencias/FR-101/precio", json={"precio_cop": 135000}, headers=gerencia)
revisar("Control 2", f"gerencia SÍ cambia el precio de FR-101: {r.json()}", r.status_code == 200)

# Control 3
base_sol = {"nombre": "Taller La 80", "correo": "equipo@carsystem.test", "tipo_cliente": "Taller",
            "canal": "WhatsApp", "sku": "FR-101", "cantidad": 2, "acepta_ley_1581": True}
r = c.post("/solicitudes", json={**base_sol, "acepta_ley_1581": False})
revisar("Control 3", f"sin aceptar Ley 1581 se rechaza (HTTP {r.status_code})", r.status_code == 422)
r = c.post("/solicitudes", json={**base_sol, "canal": "Paloma mensajera"})
revisar("Control 3", f"canal inválido se rechaza (HTTP {r.status_code})", r.status_code == 422)
r = c.post("/solicitudes", json={**base_sol, "nombre": "x' OR 1=1 --"})
n = sqlite3.connect(os.environ["DB_PATH"]).execute("SELECT COUNT(*) FROM productos").fetchone()[0]
revisar("Control 3", f"inyección SQL guardada como texto normal, catálogo intacto ({n} referencias)", r.status_code == 201 and n == 12)
r = c.post("/solicitudes", json=base_sol)
seg = sqlite3.connect(os.environ["DB_PATH"]).execute("SELECT autoriza_seguimiento FROM solicitudes ORDER BY id DESC").fetchone()[0]
revisar("Control 3", f"autorización de seguimiento desmarcada por defecto (valor {seg})", seg == 0)

# Control 4
codigo = "".join(p.read_text(encoding="utf-8") for p in (BASE / "seguridad").glob("*.py"))
revisar("Control 4", "el código no contiene claves (todas vienen de os.getenv)", os.environ["SECRET_KEY"] not in codigo and "AIza" not in codigo)

# Control 6
r = c.get("/auditoria", headers=gerencia)
a = r.json()[0]
revisar("Control 6", f"cambio registrado: {a['usuario']} cambió {a['registro']} de {a['antes']} a {a['despues']} el {a['fecha_hora']}", a["usuario"].startswith("gerencia"))
r = c.get("/auditoria", headers=asesor)
revisar("Control 6", f"el asesor no puede ver la auditoría (HTTP {r.status_code})", r.status_code == 403)

# Power BI
r = c.get("/reportes/catalogo")
revisar("Power BI", f"sin token no hay datos (HTTP {r.status_code})", r.status_code == 401)
r = c.get("/reportes/catalogo", headers={"X-PowerBI-Token": os.environ["POWERBI_TOKEN"]})
revisar("Power BI", f"con token lee {len(r.json())} referencias (solo lectura)", r.status_code == 200)
r = c.post("/reportes/catalogo", headers={"X-PowerBI-Token": os.environ["POWERBI_TOKEN"]})
revisar("Power BI", f"no permite modificar (HTTP {r.status_code})", r.status_code == 405)

print(f"\nResultado: {sum(resultados)} de {len(resultados)} pruebas superadas")
