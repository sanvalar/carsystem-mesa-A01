# Integración con Make (webhooks)

La API envía un `POST` JSON a `MAKE_WEBHOOK_URL` con el campo `evento`. En Make, cree un escenario con **Webhooks → Custom webhook** y un **Router** con un filtro por `evento`.

| `evento` | Cuándo | Campos principales | Acción sugerida en Make |
|---|---|---|---|
| `enviar_correo` | Hay que enviar una cotización y no hay SMTP | `para`, `asunto`, `cuerpo` | Gmail / Email → enviar |
| `cotizacion_enviada` | Respuesta automática o confirmada | `cotizacion`, `tipo_respuesta`, `segundos_respuesta`, `total`, `canal`, `codigo_campana` | Registro en una hoja o notificación al equipo |
| `cotizacion_en_bandeja` | Solicitud sin existencias clasificada | `cotizacion`, `urgencia`, `sku`, `cliente` | Aviso al asesor si la urgencia es alta |
| `cotizacion_cerrada` | Cierre | `resultado`, `motivo`, `venta`, `total` | Registro |
| `recordatorio` | Plazo de `SEGUIMIENTO_MINUTOS` cumplido y cotización abierta | `variante` (A/B), `mensaje`, `correo`, `telefono`, `enlace_baja` | Email o WhatsApp Business |
| `posventa` | Plazo de `POSVENTA_MINUTOS` después de ganar | `mensaje` con el enlace `?c=POSVENTA` | Email o WhatsApp |
| `alerta_roas` | Gerencia pulsa «Enviar alerta de ROAS» | `asunto`, `mensaje` (ya redactados), `umbral`, `campanas[]` | Correo a Marketing |

**Escenario del equipo:** Webhook → Router con cuatro rutas, cada una con su filtro por `evento` y un Gmail: `enviar_correo` → a `para` (cotización); `recordatorio` → a `correo`; `posventa` → a `correo` («¿Cómo le fue con su compra?», venta cruzada con `?c=POSVENTA`); `alerta_roas` → correo fijo de Marketing con `asunto` y `mensaje`. [`make_escenario.json`](make_escenario.json) es el blueprint exportado con las cuatro rutas (sin credenciales ni URL del webhook; el destinatario de la alerta aparece como `correo-de-marketing@ejemplo.com`: cámbielo al importarlo). Captura: [escenario de cuatro rutas](../capturas/make-escenario-4-rutas.png). El contenido usa `{{replace(...; newline; "<br>")}}` para conservar los saltos de línea. Para usarlo: en Make, **Create a new scenario → ⋮ → Import Blueprint**, elija el archivo, cree su propio webhook y su conexión de Gmail, y pegue la URL del webhook en `MAKE_WEBHOOK_URL`. El archivo no contiene la URL del webhook ni credenciales.

**Prueba realizada (1 dic 2026):** solicitud con existencias → cotización enviada por Make en 2 s; recordatorio con `SEGUIMIENTO_MINUTOS=2` enviado 2 min después; las cuatro notificaciones quedaron en estado `enviado`. Capturas: [escenario activo](../capturas/make-escenario-activo.png) · [historial de envíos](../capturas/make-historial-envios.png). Comprobación rápida: `python scripts/probar_integraciones.py`.

**Prueba de las rutas nuevas (2 dic 2026, 18:17):** venta ganada → posventa enviada al minuto (`POSVENTA_MINUTOS=1` en la prueba) y el recordatorio de esa cotización se canceló solo («Cotización ganada»); Gerencia → alerta de ROAS con CMP-01 (0,09) y CMP-02 (1,81) bajo el umbral que había entonces (2,0). Las cinco notificaciones a Make quedaron en estado `enviado`.

**Error encontrado y corregido:** en esa prueba la posventa llegó a Make pero no se envió el correo (1 operación en el History): el filtro de la ruta decía `postventa` y la API envía `posventa`. Se corrigió el filtro y se volvió a probar a las 18:34. Lección: el valor del filtro debe copiarse exacto de esta tabla de eventos.

**Umbral y costo máximo (desde el 2 dic 2026):** la alerta usa el ROAS de equilibrio **3,1** (1 ÷ margen bruto de 32,4 %), no 2,0, y el mensaje compara el costo por venta con el **costo máximo de $202.000** (utilidad bruta promedio por venta). Ambos valores se cambian en Gerencia → Parámetros (`roas_umbral`, `costo_maximo_venta`).

**Contingencia:** si la URL no está configurada o Make no responde en `MAKE_TIMEOUT_SEG`, la API registra `fallido` o `contingencia` en `notificaciones`, el flujo continúa y el asesor lo ve en Gerencia → Notificaciones.

**Prueba del jurado:** configure `SEGUIMIENTO_MINUTOS=2`, cree una solicitud con existencias y con «Acepto seguimiento» marcado, y en unos 2 a 3 minutos (la revisión corre cada `SEGUIMIENTO_INTERVALO_SEG`) Make recibe el `recordatorio`.
