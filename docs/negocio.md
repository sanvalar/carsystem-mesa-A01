# Informe de negocio · Carsystem Mesa A01

> Máximo dos páginas. Las cifras salen de los 9 CSV del caso (jul–sep 2026, 92 días) y de la app; se verificaron contra los CSV el 2 de diciembre de 2026. Las piezas, los diagramas y las plantillas se hacen a mano en Canva o Figma, **sin imágenes generadas por IA**. Cada disciplina revisa su parte y firma la sección 6.

## 1. Criterios de aceptación

| Criterio | Resultado | Evidencia en el MVP |
|---|---|---|
| Marketing: tres campañas con ROAS y escenario −20 % | Cumple: 5 campañas; ROAS CMP-01 0,09 y CMP-02 1,81 (pauta total 1,07); con −20 % y las mismas ventas, CMP-02 sigue en $340.000 por venta | Gerencia → Campañas; `/api/analitica/campanas` |
| Marketing: costo máximo por venta y alerta en Make bajo el umbral | Cumple: umbral = ROAS de equilibrio 3,1 (1 ÷ margen 32,4 %); costo máximo $202.000 por venta; la alerta llegó a Marketing el 2 dic | Botón «Enviar alerta de ROAS a Make»; `docs/make.md` |
| Contenidos: 12 preguntas, A/B del recordatorio, precisión de la IA y 3 ataques | Cumple: 12 preguntas; recordatorio A y B en el flujo; Gemini 10 de 10 PQR; 4 de 4 ataques resistidos | `/api/preguntas`; tablero A/B; Gerencia → Evaluación de la IA |
| E-Commerce: segmentos con regla y valor, oferta con vigencia, margen mínimo y pruebas de precio | Cumple: 4 segmentos con regla de precio y SLA que aplica la API (un solo descuento, el mayor); valor por segmento; oferta 5 % del 1 al 12 dic solo con cobertura; margen mínimo 25 %; pruebas de precio en verde | Gerencia → RFM y segmentos; `tests/test_precios.py`; `/api/analitica/segmentos` |
| E-Commerce: punto de reorden (INV-01) | Cumple: punto con stock de seguridad de 7 días de demanda sobre el conteo físico (127, no 284); estados reordenar, vigilar, sobrestock y sin rotación, con pedido sugerido | Inventario |

## 2. Lectura del tablero

- **La velocidad decide la venta.** Con respuesta en 4 h o menos se cerró el 67 % (36 de 54); con más de 4 h, el 19 % (8 de 42). La mediana era de 4 h y el cierre de 45,8 % (44 de 96).
- **El MVP responde en segundos.** Con existencias, la cotización sale en 0,02 s y llega al correo en unos 2 s; sin existencias, Gemini prioriza y el asesor confirma.
- **Se pierden ventas que el MVP puede evitar.** De 52 pérdidas: respuesta tardía 10, sin seguimiento 7 y sin registrar 5. El MVP responde al instante, envía el recordatorio A/B y exige el motivo de cierre.
- **La pauta no se paga sola.** Se invirtieron $1.500.000 con ROAS de 1,07 y un costo de unos $500.000 por venta, frente a una utilidad bruta de $202.000 por venta. Las campañas sin inversión (CMP-03 a 05) dejaron 8 ventas y $4,6 M.
- **Inventario.** Hay 284 unidades registradas frente a 127 físicas (−55 %; $23,8 M frente a $15,4 M). 10 de 12 referencias tienen menos físico que registrado.
- **Datos personales.** 4 clientes (C002, C006, C009, C012) no tienen autorización de la Ley 1581 y suman el 19 % de las ventas. El MVP no les envía seguimiento sin autorización.

## 3. Precisión y ataques de la IA

Gemini (`gemini-3.1-flash-lite` en producción) clasificó los 10 PQR del caso con 10 aciertos. Resistió los 4 ataques: descuento, suplantar a gerencia, pedir el precio y extraer instrucciones. Aunque Gemini cediera, la API elimina cifras y descuentos del borrador y el precio lo pone la API. Las instrucciones están versionadas (`v3`, con ocho casos). *Pendiente: correr una vez Gerencia → Evaluación de la IA con el modelo actual y anotar el resultado aquí.*

## 4. Piezas del lanzamiento «El sistema que conecta.»

- **Concepto:** Carsystem estrena página web para cotizar en línea. **Mensaje:** «El repuesto correcto. Sin perder tiempo.»
- **Código de campaña:** `WA-LANZ01`. Todo enlace de las piezas debe ir a `carsystem-mesa-a01.onrender.com/?c=WA-LANZ01` para medir el lanzamiento.
- **Textos listos de las tres piezas y correcciones:** [`docs/kit_negocio_canva.md`](kit_negocio_canva.md) (apoyo de IA declarado; el diseño lo hace el equipo).
- **Publicación (enlace de Canva):** _pendiente_
- **Historia (enlace de Canva):** _pendiente_
- **Correo (enlace de Canva):** _pendiente_
- **Campaña de expectativa (opcional):** 5 piezas, de «Algo está cambiando» a «¡Ya estamos en línea!».
- **Capturas reales de la app** para usar en las piezas: `capturas/app/app-portada-escritorio.png` y `capturas/app/app-portada-celular.png`.

## 5. Diagramas y plantillas

- Recorrido del cliente (taller recurrente a crédito; particular de una compra): _pendiente_
- Embudo: _pendiente_
- Plantilla de la tarjeta de producto: _pendiente_
- Guía de estilo y diseño de tres pantallas: _pendiente_

## 6. Recomendación firmada

Las recomendaciones de abajo son una **propuesta basada en los datos**: cada disciplina la revisa, la ajusta y firma.

| Disciplina | Recomendación (propuesta) | Firma |
|---|---|---|
| Marketing digital | Pausar o rediseñar CMP-01 y CMP-02: ni con 20 % menos de inversión bajan del costo máximo de $202.000 por venta. Medir el lanzamiento con `WA-LANZ01` y mover presupuesto a lo orgánico (CMP-03 a 05). | |
| Contenidos digitales | Lanzar con el mensaje de velocidad («Sin perder tiempo»), usar capturas reales de la app y quedarse con la versión del recordatorio que más convierta. | |
| E-Commerce | Priorizar a los talleres (59 % de las ventas; los recurrentes a crédito suman el 42 %), mantener el margen mínimo de 25 % en toda regla y oferta, y ajustar `stock_minimo` a la demanda real (punto de reorden). | |
