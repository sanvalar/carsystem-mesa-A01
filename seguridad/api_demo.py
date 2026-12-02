"""
API de demostración: muestra CÓMO conectar los controles de seguridad en FastAPI.
No es el MVP: el equipo de la API copia estos patrones en sus endpoints.
"""
import csv, os, sqlite3
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field, field_validator

from seguridad import (crear_token, registrar_auditoria, requiere_rol,
                       requiere_token_powerbi, verificar_clave)

BASE = Path(__file__).resolve().parent.parent
DB = os.getenv("DB_PATH", str(BASE / "carsystem.db"))
app = FastAPI(title="Carsystem - demo de seguridad")


def conectar():
    con = sqlite3.connect(DB)
    con.execute("PRAGMA foreign_keys = ON")
    return con


def preparar_catalogo():
    con = conectar()
    con.execute("CREATE TABLE IF NOT EXISTS productos (sku TEXT PRIMARY KEY, producto TEXT NOT NULL, precio_cop INTEGER NOT NULL CHECK (precio_cop > 0))")
    with open(BASE / "datos" / "productos.csv", encoding="utf-8-sig") as f:
        for p in csv.DictReader(f):
            con.execute("INSERT OR IGNORE INTO productos VALUES (?, ?, ?)", (p["sku"], p["producto"], int(p["precio_cop"])))
    con.commit(); con.close()


# ---------- Control 1: login ----------
class Login(BaseModel):
    correo: str
    clave: str


@app.post("/login")
def login(datos: Login):
    con = conectar()
    fila = con.execute("SELECT password_hash, rol FROM usuarios WHERE correo = ? AND activo = 1", (datos.correo,)).fetchone()
    con.close()
    if not fila or not verificar_clave(datos.clave, fila[0]):
        raise HTTPException(401, "Correo o contraseña incorrectos")   # mismo mensaje en ambos casos
    return {"token": crear_token(datos.correo, fila[1]), "rol": fila[1]}


# ---------- Control 3: validación + consultas parametrizadas ----------
class Solicitud(BaseModel):
    nombre: str = Field(min_length=2, max_length=100)
    correo: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    tipo_cliente: Literal["Taller", "Particular"]
    canal: Literal["WhatsApp", "Mostrador", "Teléfono", "Instagram", "Correo", "Web"]
    sku: str = Field(pattern=r"^[A-Z]{2}-\d{3}$")
    cantidad: int = Field(gt=0, le=100)
    acepta_ley_1581: bool
    autoriza_seguimiento: bool = False          # aparte y desmarcada por defecto

    @field_validator("acepta_ley_1581")
    @classmethod
    def debe_aceptar(cls, v):
        if not v:
            raise ValueError("Debe aceptar el tratamiento de datos (Ley 1581)")
        return v


@app.post("/solicitudes", status_code=201)
def crear_solicitud(s: Solicitud):
    con = conectar()
    if not con.execute("SELECT 1 FROM productos WHERE sku = ?", (s.sku,)).fetchone():
        con.close()
        raise HTTPException(404, "Referencia no existe")
    cur = con.execute(
        "INSERT INTO solicitudes (nombre, correo, tipo_cliente, canal, sku, cantidad, acepta_ley_1581, autoriza_seguimiento) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (s.nombre, s.correo, s.tipo_cliente, s.canal, s.sku, s.cantidad, int(s.acepta_ley_1581), int(s.autoriza_seguimiento)))
    con.commit(); con.close()
    return {"id": cur.lastrowid}


# ---------- Control 2 + 6: solo gerencia cambia precios, y queda auditado ----------
class Precio(BaseModel):
    precio_cop: int = Field(gt=0)


@app.put("/referencias/{sku}/precio")
def cambiar_precio(sku: str, datos: Precio, usuario: dict = Depends(requiere_rol("gerencia"))):
    con = conectar()
    fila = con.execute("SELECT precio_cop FROM productos WHERE sku = ?", (sku,)).fetchone()
    if not fila:
        con.close()
        raise HTTPException(404, "Referencia no existe")
    con.execute("UPDATE productos SET precio_cop = ? WHERE sku = ?", (datos.precio_cop, sku))
    registrar_auditoria(con, "productos", sku, "precio_cop", fila[0], datos.precio_cop, usuario["correo"])
    con.commit(); con.close()
    return {"sku": sku, "precio_anterior": fila[0], "precio_nuevo": datos.precio_cop}


@app.get("/auditoria")
def ver_auditoria(usuario: dict = Depends(requiere_rol("gerencia"))):
    con = conectar()
    filas = con.execute("SELECT fecha_hora, usuario, tabla, registro_id, campo, valor_anterior, valor_nuevo FROM auditoria ORDER BY id DESC").fetchall()
    con.close()
    return [dict(zip(["fecha_hora", "usuario", "tabla", "registro", "campo", "antes", "despues"], f)) for f in filas]


# ---------- Power BI: solo lectura, datos agregados, con token ----------
@app.get("/reportes/catalogo", dependencies=[Depends(requiere_token_powerbi)])
def reporte_catalogo():
    con = conectar()
    filas = con.execute("SELECT sku, producto, precio_cop FROM productos ORDER BY sku").fetchall()
    con.close()
    return [{"sku": a, "producto": b, "precio_cop": c} for a, b, c in filas]
