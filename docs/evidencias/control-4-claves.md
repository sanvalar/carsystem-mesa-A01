# Control 4: Claves en variables de entorno

## Qué es
Las claves (Gemini, webhook de Make, SECRET_KEY, token de Power BI, claves de prueba) viven en `.env`, que **nunca** se sube (está en `.gitignore`). El repositorio solo tiene `.env.example`, con los nombres pero sin valores. El código las lee con `os.getenv(...)`.

## Evidencia
- [x] Captura de `.gitignore` con `.env`. → [captura](../../capturas/control-4-gitignore.png)
- [x] Captura de `.env.example` sin valores. → [captura](../../capturas/control-4-env-example.png)
- [x] Captura de una búsqueda en GitHub de `AIza` (inicio de las claves de Gemini) sin resultados. → [búsqueda en todo el historial de git](salidas/control-4-claves.txt): 0 claves de Gemini y 0 URL de Make
- [x] Si se publica: captura de las variables de entorno en la plataforma (valores ocultos). → [captura de Render](../../capturas/control-4-render-variables-ocultas.png) con los valores ocultos

## Cómo lo comprueba el jurado
Busque en el repositorio `AIza`, `hook.` o `password`: no hay claves. Abra `.gitignore`: incluye `.env`.


## En el MVP integrado (cómo se comprueba)
- **Dónde:** `app/config.py` lee todo con `os.getenv`. `scripts/preparar_env.py` crea `.env` y genera `SECRET_KEY`, `POWERBI_TOKEN` y `CLAVE_*` si están vacías. La API no arranca sin un `SECRET_KEY` de al menos 32 caracteres.
- **Probar:** busque `AIza` o `hook.` en el código: no hay resultados. En el navegador (pestaña Red) ninguna petición va a Gemini ni a Make.
