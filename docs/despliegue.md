# Despliegue: Carsystem Conecta (Mesa A01)

## Dónde quedó publicado
- Opción: ___ (local con un comando / Render / Railway / otra)
- URL del MVP: ___ (debe ser https://)
- Repositorio: https://github.com/sanvalar/carsystem-mesa-A01

## Por qué elegimos esta opción
___

## Cómo se entra
1. Si es local: clonar el repositorio, copiar `.env.example` a `.env`, llenar las claves y ejecutar `iniciar.bat` (Windows) o `iniciar.sh` (Mac/Linux).
2. Si está publicado: abrir la URL.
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
- [ ] Solo HTTPS.
- [ ] Base SQLite fuera de carpetas públicas; nunca en el navegador ni en un sitio estático.
- [ ] Claves en las variables de entorno de la plataforma.
- [ ] Usuarios de prueba sin contraseñas por defecto.
- [ ] Verificación en dos pasos en GitHub, Make, Google y la plataforma.
- [ ] Alerta de presupuesto (si la plataforma pidió tarjeta).
- [ ] Power BI consulta un endpoint de solo lectura con token; no se conecta a la base.

## Cuentas y dueños
| Servicio | Dueño |
|---|---|
| GitHub | ___ |
| Make | ___ |
| Google AI Studio (Gemini) | ___ |
| Plataforma de publicación | ___ |
| Power BI | ___ |

## Después de la calificación (12 de diciembre de 2026)
Se retira la publicación y se revocan todas las claves (Gemini, Make, SECRET_KEY, token de Power BI).


## Arranque del MVP integrado
- Comando único: `iniciar.bat` (Windows) o `./iniciar.sh` (Mac/Linux). Si `.env` no existe, se crea desde `.env.example` con `SECRET_KEY`, `POWERBI_TOKEN` y `CLAVE_*` generados al azar.
- Guía técnica (Render, máquina virtual con HTTPS, variables): `docs/despliegue_tecnico.md`.
