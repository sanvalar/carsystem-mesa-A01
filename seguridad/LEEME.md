# Piezas de seguridad para el MVP (para el equipo de API y Base de datos)

| Archivo | Para quién | Qué hace |
|---|---|---|
| `esquema_seguridad.sql` | Base de datos | Tablas `usuarios`, `solicitudes` (Ley 1581 obligatoria, seguimiento desmarcado) y `auditoria`, con restricciones |
| `seguridad.py` | API | Hash de contraseñas, token de sesión, `requiere_rol(...)`, `registrar_auditoria(...)`, token de Power BI |
| `crear_usuarios_prueba.py` | iniciar.bat / iniciar.sh | Crea un usuario por rol con hash, leyendo las claves del `.env` |
| `api_demo.py` | API | Ejemplo de cómo usar todo en endpoints de FastAPI |

## Cómo conectarlo (API)
```python
from seguridad import requiere_rol, registrar_auditoria

@app.put("/referencias/{sku}/precio")
def cambiar_precio(sku: str, datos: Precio, usuario = Depends(requiere_rol("gerencia"))):
    ...
    registrar_auditoria(con, "productos", sku, "precio_cop", anterior, nuevo, usuario["correo"])
```
- Cada endpoint que cambia algo lleva `Depends(requiere_rol(...))`.
- Cada cambio de estado o precio llama a `registrar_auditoria`.
- Todas las consultas con `?`, nunca f-strings.
- Gemini y Make se llaman solo desde la API, con `os.getenv("GEMINI_API_KEY")` y `os.getenv("MAKE_WEBHOOK_URL")`.

## En iniciar.bat / iniciar.sh, en este orden
1. Revisar que exista `.env`; si no existe, detenerse.
2. `pip install -r requirements.txt`
3. Crear la base, ejecutar `esquema_seguridad.sql` y cargar los CSV.
4. `python seguridad/crear_usuarios_prueba.py`
5. `python scripts/respaldo.py`
6. Levantar la API.

## Power BI
Conector Web → URL `https://.../reportes/...` → Opciones avanzadas → encabezado `X-PowerBI-Token` con el valor de `POWERBI_TOKEN`.

## Comprobar
`pip install fastapi httpx python-dotenv` y luego `python scripts/probar_controles.py` → deben salir 16 de 16 pruebas superadas.


## Estado: integrado en el MVP
Estas piezas ya están incorporadas en la API del MVP (`app/`). La tabla de correspondencias está en la sección 7 del `README.md` de la raíz.
- Los usuarios de prueba los crea `app/carga.py` con los mismos correos y variables `CLAVE_*`. `crear_usuarios_prueba.py` y `api_demo.py` quedan como demostración y **no deben ejecutarse sobre `carsystem.db`**, porque su esquema de práctica es distinto.
- `python scripts/probar_controles.py` sigue funcionando en una base temporal (16 de 16).
