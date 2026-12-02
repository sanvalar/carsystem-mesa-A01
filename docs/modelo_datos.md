# Modelo de datos

El esquema completo está en `db/schema.sql` (SQLite con `PRAGMA foreign_keys = ON`, restricciones `CHECK` e índices).

```
productos 1─* compatibilidades          (marca de vehículo, línea, año desde/hasta)
productos 1─1 existencias               (hoja 284 · físico 127 · disponible)
productos 1─* movimientos_inventario  *─1 cotizaciones
productos 1─* historial_precios       *─1 usuarios
clientes  1─* consentimientos           (ley 1581 · seguimiento, con revocación)
clientes  1─* solicitudes 1─1 cotizaciones 1─0..1 cierres (resultado + motivo)
cotizaciones 1─0..1 ventas
cotizaciones 1─* seguimientos           (recordatorio/posventa, variante A/B, token de baja)
cotizaciones 1─* notificaciones         (correo/make: enviado · fallido · contingencia)
campanas  1─* codigos_campana · publicaciones · cotizaciones · interacciones
usuarios  1─* auditoria
parametros · prompts_ia (versionados) · base_conocimiento · pqr · interacciones
```

## Correspondencia con los CSV

| CSV | Tabla(s) | Observaciones |
|---|---|---|
| productos.csv | `productos`, `compatibilidades`, `base_conocimiento` | La compatibilidad se normaliza a partir del texto original |
| inventario.csv | `existencias`, `movimientos_inventario` | `stock_disponible` arranca en el conteo físico |
| clientes.csv | `clientes`, `consentimientos` | Solo se crea consentimiento cuando `autoriza_tratamiento_datos = Sí` |
| cotizaciones.csv | `cotizaciones`, `cierres` | La hora de solicitud se toma de interacciones.csv cuando existe; si no, se usa la fecha a las 00:00 |
| ventas.csv | `ventas` | |
| interacciones.csv, pqr.csv | `interacciones`, `pqr` | Alimentan el historial del cliente y la línea base de origen registrado |
| campanas.csv, publicaciones.csv | `campanas`, `codigos_campana`, `publicaciones` | Códigos `WA-CMP01` a `WA-CMP05` y `POSVENTA` |

## Observación sobre los datos de línea base

En `cotizaciones.csv`, 52 de las 96 cotizaciones son pérdidas. De ellas, **5 tienen motivo «No registrado»** y las 44 ganadas no tienen motivo alguno. El MVP exige el motivo en ambos resultados.
