# Guía técnica de despliegue

> La decisión del equipo (dónde quedó, por qué, dueños de las cuentas) está en `docs/despliegue.md`.

## Dónde quedó

| Campo | Valor |
|---|---|
| Plataforma | Render (plan gratuito) · respaldo: local con un comando |
| URL del MVP | https://carsystem-mesa-a01.onrender.com |
| URL de la API (/docs) | https://carsystem-mesa-a01.onrender.com/docs |
| Motivo de la elección | Gratuita sin tarjeta, HTTPS automático, claves en variables de la plataforma; ver `docs/despliegue.md` |
| Disponible hasta | 12 de diciembre de 2026 |
| Controles activados | HTTPS forzado, claves en variables del servicio, base sin exponer, límite de peticiones, auditoría |

## Opción A · Local (respaldo)

1. Descargue o clone el repositorio.
2. Ejecute `./iniciar.sh` (Linux/macOS) o `iniciar.bat` (Windows).
3. Abra `http://127.0.0.1:8000`. Las contraseñas de prueba están en `.env` (`CLAVE_CLIENTE`, `CLAVE_ASESOR`, `CLAVE_GERENCIA`).

Para que otros equipos de la misma red lo vean, configure `HOST=0.0.0.0` en `.env` y use la IP del portátil. En ese caso la conexión no tiene HTTPS: úselo solo en una red de confianza.

## Opción B · Render (servicio web gratuito con HTTPS) — la elegida

Sin contenedores: Render ejecuta Python directamente. Toda la configuración está en [`render.yaml`](../render.yaml).

1. Cree una cuenta en **render.com** con **GitHub** (botón *GitHub*) y active la verificación en dos pasos.
2. **New → Blueprint** → en *Public Git Repository* pegue `https://github.com/sanvalar/carsystem-mesa-A01` (sin dar permisos de GitHub) → Render lee `render.yaml`. Con repositorio público no hay despliegue automático: para actualizar use **Manual Deploy → Deploy latest commit**.
3. Render pide solo dos valores (marcados `sync: false`): `GEMINI_API_KEY` y `MAKE_WEBHOOK_URL`. Péguelos ahí; nunca en el repositorio.
4. **Apply / Deploy Blueprint.** Render instala `requirements.txt` y ejecuta `python scripts/cargar_csv.py && python scripts/servir.py`: crea la base desde los 9 CSV, crea los tres usuarios de prueba y levanta la API.
5. Cuando diga **Live**, abra la URL `https://carsystem-mesa-a01.onrender.com` y compruebe `/api/salud`: debe decir `"gemini":"configurado","make":"configurado"`.
6. Las contraseñas de prueba (`CLAVE_GERENCIA`, `CLAVE_ASESOR`, `CLAVE_CLIENTE`) las generó Render: se ven en el servicio → **Environment**. Entréguelas solo en el formulario docente.

Qué deja configurado `render.yaml`: `HOST=0.0.0.0`, `FORZAR_HTTPS=true` (redirección y HSTS), `FORWARDED_ALLOW_IPS=*`, `SEGUIMIENTO_MINUTOS=2`, el modelo de Gemini y los secretos generados al azar. La URL pública la toma la app de `RENDER_EXTERNAL_URL` (enlaces de baja y posventa). Render define `PORT`.

**Persistencia:** el disco del plan gratuito es efímero, así que la base se recrea desde los CSV en cada reinicio o despliegue. Para conservar los datos agregue un *Persistent Disk* (de pago) montado en `/var/data` y defina `DATABASE_PATH=/var/data/carsystem.db`. El servicio gratuito también se suspende tras 15 minutos sin tráfico: la primera petición tarda entre 30 y 60 segundos.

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
