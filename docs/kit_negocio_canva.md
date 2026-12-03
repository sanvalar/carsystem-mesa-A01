# Kit de apoyo para el frente de negocio

> **Declaración de IA.** Los textos, las ideas y la estructura de este kit los redactó Claude (IA) a partir de los CSV del caso y de la app. Las **piezas, los diagramas y las plantillas los diseña cada integrante a mano en Canva o Figma**, con fotos propias o de bancos con licencia libre y **sin imágenes generadas por IA**, como exige la guía. Cada una revisa y ajusta los textos antes de usarlos. Este apoyo está declarado en `docs/uso_ia.md`.

Material listo para usar en Canva: logo oficial en `app/static/img/` (`logotipo.png` para fondo claro, `logotipo-claro.png` y `logo-vertical-claro.png` para fondo oscuro, `isotipo.png`) y capturas reales de la app en `capturas/app/` (escritorio y celular).

---

## 1. Contenidos · Lanzamiento de la nueva imagen

**Concepto:** Carsystem estrena su página para cotizar en línea: la marca que conecta al cliente con su repuesto sin esperas.
**Mensaje:** «El repuesto correcto. Sin perder tiempo.»
**Eslogan:** «El sistema que conecta.»
**Enlace en todas las piezas (obligatorio para medir):** `carsystem-mesa-a01.onrender.com/?c=WA-LANZ01` (o un QR con ese enlace).

### Correcciones a las piezas que ya se hicieron

| Problema | Cómo corregirlo |
|---|---|
| Imágenes fotorrealistas que parecen hechas con IA (portátil, celular, discos, filtros) | Rehacer en Canva con las capturas reales de `capturas/app/` dentro de un marco de portátil o celular de Canva, y fotos de bancos con licencia libre (Pexels, Unsplash) |
| El enlace no lleva el código de campaña | Usar `carsystem-mesa-a01.onrender.com/?c=WA-LANZ01` |
| El portátil muestra un menú «Ofertas» y un carrito que la app no tiene | Con la captura real se corrige solo |
| En la historia, el logo está cortado arriba | Dejar un margen de seguridad de al menos el alto del isotipo |
| La pieza 2 de expectativa muestra un rodamiento (no está en las 12 referencias) | Cambiarlo por un repuesto del catálogo (filtro, pastillas, batería) |

### Pieza 1 · Publicación (1080 × 1080)

- **Título:** ¡Estrenamos página web!
- **Subtítulo:** El repuesto correcto. Sin perder tiempo.
- **Tres puntos:** Busca por marca, línea y año · Precio y disponibilidad al instante · Tu cotización en segundos a tu correo.
- **Banda naranja:** Oferta de inauguración: 5 % hasta el 12 de diciembre.
- **Llamado:** Cotiza aquí → `carsystem-mesa-a01.onrender.com/?c=WA-LANZ01`
- **Imagen:** captura real de escritorio dentro de un marco de portátil.
- **Texto para el post:** Ya puedes cotizar tus repuestos en línea. Elige tu vehículo, mira precio y disponibilidad, y recibe tu cotización en segundos. Hasta el 12 de diciembre, 5 % de inauguración. #Carsystem #ElSistemaQueConecta

### Pieza 2 · Historia (1080 × 1920)

- **Pantalla:** ¡Ya estamos en línea! / Cotiza en segundos, sin esperar respuesta.
- **Imagen:** captura real de celular (`app-portada-celular.png`) dentro de un marco de celular.
- **Sticker de enlace:** «Cotiza aquí» → `carsystem-mesa-a01.onrender.com/?c=WA-LANZ01`
- **Pie:** El sistema que conecta.

### Pieza 3 · Correo

- **Asunto:** Ya puedes cotizar tus repuestos en línea, en segundos
- **Texto de vista previa:** Precio, disponibilidad y tu cotización al correo, sin esperar.
- **Cuerpo:**
  > Hola,
  >
  > En Carsystem estrenamos página web para que encuentres el repuesto correcto sin perder tiempo.
  >
  > Elige la marca, la línea y el año de tu vehículo, mira el precio y la disponibilidad, y recibe tu cotización en segundos. Si no tenemos existencias, un asesor te confirma el plazo y la compatibilidad.
  >
  > Hasta el 12 de diciembre tienes 5 % de descuento de inauguración. Si eres taller, desde 3 unidades tienes hasta 8 % por volumen (siempre te aplicamos el mayor descuento).
  >
  > **[Cotiza aquí]** → `carsystem-mesa-a01.onrender.com/?c=WA-LANZ01`
  >
  > Equipo Carsystem · El sistema que conecta.
  > Si no deseas recibir más correos, responde «baja».
- **Importante:** enviarlo solo a clientes con autorización de la Ley 1581. Hoy no la tienen C002, C006, C009 y C012.

---

## 2. Contenidos · Guía de estilo y tres pantallas

### Guía de estilo (la que ya usa la app)

| Elemento | Valor |
|---|---|
| Azul petróleo (fondos, textos) | `#0B1F3B` |
| Naranja performance (acción, acentos) | `#FF6B00` · claro `#FF8A33` |
| Gris tecnológico (fondos suaves) | `#E8EDF2` |
| Gris acero (textos secundarios) | `#667382` |
| Verde disponible / rojo sin existencias | `#1E8A55` / `#C92A2A` |
| Títulos | Rajdhani Bold |
| Textos | Inter (400 normal, 600 y 700 para resaltar) |
| Botón principal | Fondo naranja, texto blanco, esquinas redondeadas |
| Botón secundario | Borde gris, texto azul |
| Tono | Profesional y cercano, claro y directo, técnico pero comprensible |

### Tres pantallas para diseñar

1. **Inicio y catálogo:** encabezado con logo y «Cotizar ahora»; banda de oferta; portada con el mensaje; buscador por texto, marca, línea y año; tarjetas de producto.
2. **Solicitud de cotización:** nombre, tipo de cliente (taller o particular), correo, canal, cantidad, casilla obligatoria de Ley 1581 y casilla aparte de seguimiento; luego el resultado con precio, total y vigencia.
3. **Bandeja del asesor:** lista por urgencia (alta, media, baja) con el borrador de Gemini editable y el botón «Confirmar y enviar».

---

## 3. E-Commerce · Diagramas y plantilla

### Recorrido del cliente (dos segmentos, datos jul–sep 2026)

| Paso | Taller recurrente a crédito (C001, C003, C004, C005) | Particular de una compra (C006, C012) |
|---|---|---|
| Necesidad | Repara varios vehículos; compra seguido | Un repuesto para su carro, una vez |
| Contacto | WhatsApp (20 de 37 cotizaciones), mostrador, teléfono | WhatsApp, teléfono |
| Cotización | 37 cotizaciones · mediana 4 h | 8 cotizaciones · mediana 4 h |
| Decisión | 20 ganadas (54 %); pierde por precio (7) y sin seguimiento (4) | 2 ganadas (25 %); pierde por respuesta tardía (2) |
| Compra | 20 compras · $11,5 M (42 % de las ventas) · crédito 15–30 días | 2 compras · $0,24 M (1 %) |
| Con el MVP | Respuesta en 30 min como máximo (SLA), 3 % base y 8 % por volumen desde 3 unidades, recordatorio y posventa | Respuesta en segundos, oferta de inauguración y recordatorio A/B |

### Embudo de las campañas (5 campañas, datos de `campanas.csv`)

| Etapa | Personas | Paso a la siguiente |
|---|---|---|
| Alcance | 68.895 | 4,5 % interactúa |
| Interacciones | 3.084 | 32 % hace clic |
| Clics | 994 | 24 % escribe |
| Mensajes | 242 | 33 % queda registrado |
| Contactos registrados | 80 | 34 % pide cotización |
| Cotizaciones | 27 | 41 % compra |
| Ventas | 11 | — |

Embudo de ventas general: 96 cotizaciones → 44 ventas (45,8 %). Con respuesta en 4 h o menos se cierra el 67 %; con más de 4 h, el 19 %.

### Plantilla de la tarjeta de producto (como la muestra la app)

Foto del repuesto · etiqueta de categoría · SKU, marca y referencia del fabricante · nombre · compatibilidad (marca, línea, años) · especificación y garantía · aviso «Un asesor confirma la compatibilidad» cuando aplica · precio · disponibilidad en verde, «pocas unidades» en naranja o «sin existencias» en rojo con plazo de reposición · botón «Cotizar».

---

## 4. Marketing · Datos para decidir

| Campaña | Inversión | Ventas | Valor | ROAS | Costo por venta |
|---|---|---|---|---|---|
| CMP-01 Vacaciones: frenos | $650.000 | 1 | $59.000 | 0,09 | $650.000 |
| CMP-02 Lluvias: baterías | $850.000 | 2 | $1.539.000 | 1,81 | $425.000 |
| CMP-03 Volumen talleres | $0 | 4 | $2.855.000 | — | — |
| CMP-04 Perfil de Google | $0 | 2 | $593.000 | — | — |
| CMP-05 Orgánico | $0 | 2 | $1.165.000 | — | — |

- **ROAS de equilibrio:** 3,1 (1 ÷ margen bruto de 32,4 %); en baterías, 3,6.
- **Costo máximo por venta:** $202.000 (utilidad bruta promedio por venta).
- **Escenario −20 %** con las mismas ventas: CMP-01 $520.000 y CMP-02 $340.000 por venta. Ninguna llega al máximo.
- Solo el 22,6 % de las ventas tiene origen de campaña: la atribución con `?c=` es clave para medir el lanzamiento.

---

## 5. Lo que cada una entrega y firma

| Integrante | Entrega (hecha por ella en Canva o Figma) | Dónde | Firma |
|---|---|---|---|
| Contenidos | Publicación, historia y correo · guía de estilo · tres pantallas | Enlaces de visualización en `docs/negocio.md` (secciones 4 y 5) | Sección 6 |
| E-Commerce | Recorrido del cliente · embudo · plantilla de tarjeta | Enlaces en `docs/negocio.md` (sección 5) | Sección 6 |
| Marketing | Decisión sobre CMP-01 y CMP-02 y costo máximo validado | `docs/negocio.md` (secciones 1 y 6) | Sección 6 |
| Tablero | Archivo `.pbix` (pasos en `docs/powerbi.md`) | Carpeta `docs` | — |

Cada una sube su parte con su propia cuenta de GitHub (ver la guía del equipo).
