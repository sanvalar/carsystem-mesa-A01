# Guía técnica de despliegue

> La decisión del equipo (dónde quedó, por qué, dueños de las cuentas) está en `docs/despliegue.md`.

> Complete la sección «Dónde quedó» con la decisión final del equipo, la URL y la fecha.

## Dónde quedó (por completar)

| Campo | Valor |
|---|---|
| Plataforma | *(local con un comando / Render / Railway / OCI / AWS)* |
| URL del MVP | *(https://…)* |
| URL de la API (/docs) | *(https://…/docs)* |
| Motivo de la elección | *(gratuita, HTTPS automático, disco persistente…)* |
| Disponible hasta | 12 de diciembre de 2026 |
| Controles activados | HTTPS forzado, claves en variables del servicio, base sin exponer, límite de peticiones, auditoría |

## Opción A · Local (recomendada para la evaluación)

1. Descargue o clone el repositorio.
2. Ejecute `./iniciar.sh` (Linux/macOS) o `iniciar.bat` (Windows).
3. Abra `http://127.0.0.1:8000`. Las contraseñas de prueba están en `.env` (`CLAVE_CLIENTE`, `CLAVE_ASESOR`, `CLAVE_GERENCIA`).

Para que otros equipos de la misma red lo vean, configure `HOST=0.0.0.0` en `.env` y use la IP del portátil. En ese caso la conexión no tiene HTTPS: úselo solo en una red de confianza.

## Opción B · Render (servicio web gratuito con HTTPS)

Sin contenedores: Render ejecuta Python directamente.

1. Suba el repositorio a GitHub (sin `.env`, que ya está en `.gitignore`).
2. En Render, cree un **New → Web Service** desde el repositorio, con estos valores:
   - Runtime: Python 3
   - Build command: `pip install -r requirements.txt`
   - Start command: `python scripts/preparar_env.py && python scripts/cargar_csv.py && python scripts/servir.py`
3. En **Environment**, defina como mínimo: `HOST=0.0.0.0`, `FORZAR_HTTPS=true`, `FORWARDED_ALLOW_IPS=*`, `URL_PUBLICA=https://<su-servicio>.onrender.com`, `SECRET_KEY` (64 caracteres hexadecimales), `CLAVE_CLIENTE`, `CLAVE_ASESOR`, `CLAVE_GERENCIA`, `POWERBI_TOKEN`, y si los usan, `GEMINI_API_KEY`, `MAKE_WEBHOOK_URL` y `SEGUIMIENTO_MINUTOS=2` para la prueba del jurado. Render define `PORT` por su cuenta.
4. **Persistencia:** el disco del plan gratuito es efímero, así que la base se recrea desde los CSV en cada reinicio. Para conservar los datos del MVP agregue un *Persistent Disk* (de pago) montado, por ejemplo, en `/var/data`, y defina `DATABASE_PATH=/var/data/carsystem.db`. Si no, documente esta limitación. El servicio gratuito también se suspende cuando no recibe tráfico, así que la primera petición tarda unos segundos.

Railway sigue el mismo patrón: el mismo comando de inicio y las mismas variables, con un volumen para `DATABASE_PATH`.

## Opción C · Máquina virtual (OCI Always Free / AWS)

1. Cree una VM Ubuntu, abra solo el puerto 443 y clone el repositorio.
2. Configure `.env` con `HOST=127.0.0.1` y `FORZAR_HTTPS=true`, y ejecute `./iniciar.sh` dentro de `tmux` o como servicio systemd.
3. Ponga delante un proxy inverso con HTTPS (Caddy obtiene el certificado automáticamente) apuntando a `127.0.0.1:8000`. La base queda en el disco de la VM, fuera de cualquier carpeta servida.

## Lista de verificación al publicar

- [ ] Solo HTTPS (`FORZAR_HTTPS=true`).
- [ ] `.env` y la base nunca en el repositorio, en un bucket ni en el navegador.
- [ ] Contraseñas fuertes de los usuarios de prueba entregadas por el formulario docente.
- [ ] Verificación en dos pasos y alerta de presupuesto en la cuenta de la plataforma.
- [ ] Respaldo tomado antes de la evaluación (`POST /api/admin/respaldo`).
- [ ] Después del 12 de diciembre: retirar el servicio y revocar las claves de Gemini, Make y Power BI.
