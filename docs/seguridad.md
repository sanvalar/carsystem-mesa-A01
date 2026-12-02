# Seguridad y gobierno de datos: ocho controles con evidencia

| # | Control | Implementación | Evidencia verificable |
|---|---|---|---|
| 1 | **Autenticación con hash** | PBKDF2-SHA256, sal de 16 bytes y 600 000 iteraciones (también lee el formato `sal:derivada` del kit del equipo) (`app/security.py`). JWT HS256 con vencimiento de 60 min. Política de contraseñas: 10 caracteres o más, con letras y números. | `SELECT password_hash FROM usuarios` muestra `pbkdf2_sha256$…`. Prueba `test_contrasenas_con_hash`. |
| 2 | **Rol verificado en la API; solo gerencia cambia precios** | `requiere_rol()` vuelve a leer el rol **desde la base** en cada petición (no confía en el token). `PUT /api/productos/{sku}/precio` exige `gerencia`. | Con token de asesor, `PUT /api/productos/FR-101/precio` responde **403**. Pruebas `test_api_solo_gerencia_cambia_precios` y `test_endpoints_protegidos`. |
| 3 | **Validación y consultas parametrizadas** | Pydantic con `extra="forbid"`, enumeraciones y patrones (`app/schemas.py`). Todas las consultas usan `?`. | Enviar `sku="FR-101; DROP TABLE productos"` responde **422**, y una inyección en `marca` no altera nada. Prueba `test_validacion_y_consultas_parametrizadas`. |
| 4 | **Claves en variables de entorno** | `.env` (ignorado por git). `preparar_env.py` genera los secretos. La API no arranca sin un `SECRET_KEY` de 32 caracteres o más. | `git ls-files` no incluye `.env`. Buscar `GEMINI_API_KEY` en `app/static` no da resultados. |
| 5 | **Solo datos del caso** | Se cargan exclusivamente los 9 CSV entregados. La compatibilidad y la base de conocimiento se **derivan** de `productos.csv` e `inventario.csv`. Los correos de los clientes se crean solo cuando el propio cliente los escribe en la solicitud. | `app/carga.py` (tabla `COMPATIBILIDADES` con el texto de origen). |
| 6 | **Usuario y hora de cada cambio** | Tabla `auditoria` (fecha, usuario, acción, entidad, detalle JSON, IP). Registra ingreso, ingreso fallido, solicitud, borrador, confirmación, cierre, precio, parámetro, inventario, usuario, respaldo, baja y clasificación de IA. Además hay `historial_precios` y `movimientos_inventario`. | Pestaña Gerencia → Auditoría, o `GET /api/auditoria`. |
| 7 | **Respaldo y restauración de SQLite** | Respaldo en caliente con `sqlite3.backup` (`POST /api/admin/respaldo` o `python scripts/respaldo.py`). La restauración verifica `PRAGMA integrity_check` y guarda la base anterior (`scripts/restaurar.py`). | Prueba `test_respaldo_y_restauracion`. |
| 8 | **Clave de Gemini solo en la API y el asesor confirma** | Gemini se llama desde `app/services/ia.py`. A Gemini solo van datos del expediente (sin teléfono ni correo). El comentario del cliente va delimitado y neutralizado. Los precios del borrador se eliminan. Nada sin existencias se envía sin confirmación del asesor. | Prueba `test_ia_resiste_manipulacion_y_no_fija_precios`. Las cotizaciones sin existencias quedan en `Pendiente asesor`. |

## Controles adicionales

- **Límite de peticiones:** 5 ingresos por minuto, 10 solicitudes públicas por minuto y 300 peticiones generales por minuto, por IP. Responde 429 (`test_login_fallido_auditado_y_limitado`).
- **Cabeceras de seguridad:** CSP `default-src 'self'` sin scripts en línea, `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy`, y HSTS con `FORZAR_HTTPS=true`.
- **Protección contra XSS en la interfaz:** todo el texto se inserta con `textContent`.
- **Errores sin filtrar detalles internos:** el manejador global responde un mensaje genérico y registra el detalle en el servidor.
- **Power BI solo lectura:** token `X-PowerBI-Token` (variable `POWERBI_TOKEN`) comparado en tiempo constante. Los métodos distintos de GET responden 405 y la base nunca se expone.

## Gobierno de datos personales (Ley 1581 de 2012)

- La autorización de tratamiento es **obligatoria** para solicitar (la API responde 422 sin ella) y queda registrada en `consentimientos` con la versión del texto, el canal, la IP y la fecha.
- La autorización de **seguimiento comercial es separada y opcional**. Hay **máximo dos mensajes** por cotización. La **baja** se hace con un enlace único que revoca la autorización y cancela lo pendiente.
- La **cartera RFM** solo la ve gerencia (`/api/analitica/rfm`, 403 para el asesor).
- Los teléfonos de `clientes.csv` vienen enmascarados en el origen y se conservan así.

## Al publicar

Solo HTTPS (`FORZAR_HTTPS=true`), base fuera de cualquier carpeta pública, claves solo en las variables del servicio (nunca en el repositorio, en un bucket ni en el navegador), contraseñas fuertes para los usuarios de prueba entregadas por el formulario docente (nunca en el repositorio), verificación en dos pasos en las cuentas de la plataforma y alerta de presupuesto. Tras la calificación: retirar la publicación y revocar las claves de Gemini, Make y Power BI.
