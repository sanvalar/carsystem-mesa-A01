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
| `alerta_roas` | Gerencia pulsa «Enviar alerta de ROAS» | `umbral`, `campanas[]` | Correo a Marketing |

**Escenario del equipo:** [`make_escenario.json`](make_escenario.json) es el blueprint exportado de Make: Webhook → Router → (filtro `enviar_correo` → Gmail a `para`) y (filtro `recordatorio` → Gmail a `correo`). El contenido usa `{{replace(...; newline; "<br>")}}` para conservar los saltos de línea. Para usarlo: en Make, **Create a new scenario → ⋮ → Import Blueprint**, elija el archivo, cree su propio webhook y su conexión de Gmail, y pegue la URL del webhook en `MAKE_WEBHOOK_URL`. El archivo no contiene la URL del webhook ni credenciales.

**Prueba realizada (1 dic 2026):** solicitud con existencias → cotización enviada por Make en 2 s; recordatorio con `SEGUIMIENTO_MINUTOS=2` enviado 2 min después; las cuatro notificaciones quedaron en estado `enviado`. Capturas: [escenario activo](../capturas/make-escenario-activo.png) · [historial de envíos](../capturas/make-historial-envios.png). Comprobación rápida: `python scripts/probar_integraciones.py`.

**Contingencia:** si la URL no está configurada o Make no responde en `MAKE_TIMEOUT_SEG`, la API registra `fallido` o `contingencia` en `notificaciones`, el flujo continúa y el asesor lo ve en Gerencia → Notificaciones.

**Prueba del jurado:** configure `SEGUIMIENTO_MINUTOS=2`, cree una solicitud con existencias y con «Acepto seguimiento» marcado, y en unos 2 a 3 minutos (la revisión corre cada `SEGUIMIENTO_INTERVALO_SEG`) Make recibe el `recordatorio`.
