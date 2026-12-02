# Conectar Power BI (conector Web, solo lectura)

Power BI **nunca** se conecta a la base SQLite: consulta endpoints GET de la API protegidos con una token de solo lectura.

## Conjuntos disponibles

| URL | Contenido |
|---|---|
| `/api/powerbi/cotizaciones` | Una fila por cotización (histórico y MVP): canal, segmento, horas de respuesta, estado, motivo, recuperada |
| `/api/powerbi/ventas` | Ventas con canal y campaña |
| `/api/powerbi/inventario` | Hoja frente a físico frente a disponible, mínimo y reposición |
| `/api/powerbi/indicadores` | Línea base, meta y valor actual |
| `/api/powerbi/cierres_por_canal` | Tasa de cierre por canal y origen |
| `/api/powerbi/motivos_perdida` | Conteo de motivos |
| `/api/powerbi/conversion_segmento` | Conversión por segmento |
| `/api/powerbi/campanas` | ROAS, costo por venta, embudo y escenario −20 % |
| `/api/powerbi/ab_recordatorio` | Conversión de las versiones A y B |

## Pasos

1. En Power BI Desktop: **Obtener datos → Web → Avanzado**.
2. Partes de la URL: `http://127.0.0.1:8000/api/powerbi/cotizaciones` (o la URL HTTPS publicada).
3. En **Encabezados de solicitud HTTP**, agregue `X-PowerBI-Token` con el valor de `POWERBI_TOKEN` del `.env`. La ruta corta del kit también sirve: `http://127.0.0.1:8000/reportes/cotizaciones`.
4. Acceso: **Anónimo** (la autenticación va en el encabezado).
5. En Power Query: **Convertir en tabla → Expandir columnas**. Repita para cada conjunto.

Medida de mediana (DAX), equivalente a MEDIAN:

```DAX
Mediana horas = MEDIAN(cotizaciones[horas_respuesta])
Mediana MVP = CALCULATE(MEDIAN(cotizaciones[horas_respuesta]), cotizaciones[origen] = "mvp")
```

Al pulsar **Actualizar**, el tiempo de respuesta cambia con cada cotización nueva. Guarde el archivo `.pbix` en `docs/`.
