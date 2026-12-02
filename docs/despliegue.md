# Despliegue: Carsystem Conecta (Mesa A01)

## Dónde quedó publicado
- Opción: **Render** (servicio web gratuito con HTTPS), configurado como código en [`render.yaml`](../render.yaml). Respaldo: arranque local con un comando (`iniciar.bat` / `iniciar.sh`).
- URL del MVP: https://carsystem-mesa-a01.onrender.com
- URL de la API: https://carsystem-mesa-a01.onrender.com/docs
- Repositorio: https://github.com/sanvalar/carsystem-mesa-A01

## Por qué elegimos esta opción
- **Sin costo y sin tarjeta:** el plan gratuito de Render alcanza para la evaluación.
- **HTTPS automático:** Render entrega el certificado; la API además redirige HTTP→HTTPS (308) y envía HSTS (`FORZAR_HTTPS=true`).
- **Claves fuera del código:** Gemini, Make, `SECRET_KEY`, `POWERBI_TOKEN` y las contraseñas de prueba viven en las variables de entorno de Render (las de prueba las genera Render al azar).
- **Integraciones activas para el jurado:** a diferencia del arranque local desde una copia limpia (sin `.env`), en Render Gemini y Make funcionan, y el recordatorio llega a los 2 minutos (`SEGUIMIENTO_MINUTOS=2`).
- **Python directo, sin contenedores** (fuera de alcance según la guía).

**Limitaciones aceptadas (plan gratuito):** el disco es efímero, así que en cada arranque o despliegue la base se recrea desde los 9 CSV (las pruebas del jurado se pierden al reiniciar, no los datos del caso). El servicio se suspende tras 15 minutos sin tráfico: la primera visita tarda entre 30 y 60 segundos en despertar.

## Verificación del despliegue (1 dic 2026, 23:05)
| Prueba | Resultado |
|---|---|
| `http://` redirige a `https://` | 301 → https |
| Cabecera HSTS | `max-age=31536000; includeSubDomains` |
| `/api/salud` | `gemini: configurado`, `make: configurado`, `correo: make` |
| Catálogo | 12 referencias |
| Power BI sin token | 401 |
| `/carsystem.db` y `/.env` desde internet | 404 (no expuestos) |

## Cómo se entra
1. **Publicado (principal):** abrir la URL del MVP. Si tarda, esperar a que el servicio despierte.
2. **Local (respaldo):** clonar el repositorio y ejecutar `iniciar.bat` (Windows) o `./iniciar.sh` (Mac/Linux). Sin claves propias en `.env`, Gemini y Make quedan en contingencia y el flujo sigue funcionando.
3. Los usuarios de prueba por rol (cliente, asesor, gerencia) están **en el formulario docente**, nunca en el repositorio.

## Controles activados
1. Autenticación con hash PBKDF2-SHA256.
2. Rol verificado en la API; solo gerencia cambia precios y ve la cartera RFM.
3. Validación de entradas y consultas parametrizadas.
4. Claves en variables de entorno (`.env` fuera del repositorio).
5. Solo datos del caso (9 CSV del expediente).
6. Auditoría de usuario y hora en cada cambio.
7. Respaldo y restauración de SQLite (`scripts/respaldo.py`, `scripts/restaurar.py`).
8. Gemini solo desde la API; el asesor confirma.

## Seguridad al publicar
- [x] Solo HTTPS (`FORZAR_HTTPS=true`: redirección 308 y HSTS, comprobado).
- [x] Base SQLite fuera de carpetas públicas; nunca en el navegador ni en un sitio estático.
- [x] Claves en las variables de entorno de la plataforma.
- [x] Usuarios de prueba sin contraseñas por defecto.
- [ ] Verificación en dos pasos: ✅ [Google](../capturas/2fa-google.png), ✅ [GitHub](../capturas/2fa-github.png), ✅ [Make](../capturas/2fa-make.png) · ⏳ Render (pendiente).
- [x] Alerta de presupuesto: no aplica, Render gratuito no pidió tarjeta. *(Si Google AI Studio o Make se pasan a pago, crear la alerta.)*
- [x] Power BI consulta un endpoint de solo lectura con token; no se conecta a la base.

## Cuentas y dueños
| Servicio | Dueño |
|---|---|
| GitHub | sanvalar |
| Make | ___ |
| Google AI Studio (Gemini) | ___ |
| Plataforma de publicación (Render) | sanvalar |
| Power BI | ___ |

## Después de la calificación (12 de diciembre de 2026)
Se retira la publicación (Render → Settings → Delete Web Service) y se revocan todas las claves: Gemini (AI Studio → API keys), Make (borrar el webhook), `SECRET_KEY` y token de Power BI.


## Arranque del MVP integrado
- Comando único: `iniciar.bat` (Windows) o `./iniciar.sh` (Mac/Linux). Si `.env` no existe, se crea desde `.env.example` con `SECRET_KEY`, `POWERBI_TOKEN` y `CLAVE_*` generados al azar.
- Guía técnica (Render, máquina virtual con HTTPS, variables): `docs/despliegue_tecnico.md`.
