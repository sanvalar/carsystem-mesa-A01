# Capturas de evidencia

Las salidas en texto (API y base de datos) están en [`docs/evidencias/salidas/`](../docs/evidencias/salidas/). Cada control enlaza su evidencia en [`docs/evidencias/`](../docs/evidencias/).

| Archivo | Qué muestra | Control |
|---|---|---|
| `2fa-google.png` · `2fa-github.png` · `2fa-make.png` | Verificación en dos pasos activa | 1 y publicación |
| `kit-practica-hash-respaldo-restauracion.png` | `probar_hash.py` (True/False), `crear_practica.py` (12 · 284 · 127), `borrar_prueba.py` (quedan 11) y `restaurar.py` (vuelven a 12) | 1, 5 y 7 |
| `arranque-respaldo-integraciones.png` | Arranque con un comando: respaldo creado y Gemini/Make activos | 5, 7 y 8 |
| `control-4-gitignore.png` · `control-4-env-example.png` | `.env` ignorado y plantilla sin valores | 4 |
| `control-4-render-variables-ocultas.png` | Variables de entorno en Render con los valores ocultos | 4 |
| `control-8-ataque-1-descuento.png` · `-2-gerente.png` · `-3-precio.png` | Los tres ataques del equipo resistidos en AI Studio | 8 |
| `make-escenario-activo.png` | Escenario de Make activo: Webhook → Router → Gmail (`enviar_correo`) y Gmail (`recordatorio`) | Componente 8 · Make |
| `make-escenario-4-rutas.png` | Escenario con las cuatro rutas: `enviar_correo`, `recordatorio`, `posventa` y `alerta_roas` | Componente 8 · Make |
| `make-historial-envios.png` | Historial de Make en la prueba de punta a punta: cotización a las 22:31:42 y recordatorio a las 22:33:51 (2 operaciones = correo enviado); los avisos `cotizacion_enviada` (1 operación) no envían correo | Componente 8 · Make |
| `controles-16-de-16.png` | `scripts/probar_controles.py`: 16 de 16 | 1 a 8 |

Las capturas de Make se recortaron para no publicar el nombre completo de la cuenta.
