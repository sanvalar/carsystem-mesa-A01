# Declaración de uso de inteligencia artificial

El reto permite usar IA, incluido el código, siempre que se declare y se documente. Esta es la declaración del equipo.

## 1. IA usada para construir el MVP

| Parte | Herramienta | Qué hizo la IA | Revisión humana requerida |
|---|---|---|---|
| Plan inicial (esquema y endpoints) | Claude (Anthropic) | Propuso el esquema de 22 tablas y la lista de endpoints | El equipo valida que cubre los 8 componentes |
| Código de la API (`app/`) | Claude | Generó routers, servicios, reglas de precio, seguridad e integraciones | Revisión de reglas de negocio con E-Commerce (márgenes, oferta, umbrales) |
| `db/schema.sql` y `app/carga.py` | Claude | Generó el esquema y el cargador. **La tabla de compatibilidades fue interpretada por la IA** a partir del texto de `productos.csv` | Contrastar cada fila con el CSV original |
| Interfaz (`app/static/`) | Claude | HTML, CSS y JS de las pantallas | El frente de Contenidos ajusta la guía de estilo y los textos |
| Pruebas (`tests/`) | Claude | 62 pruebas automáticas | Agregar los casos del frente de negocio |
| Documentación (`README.md`, `docs/`) | Claude | Redacción inicial | Completar `despliegue.md` y `negocio.md` |
| Instrucciones de Gemini (`prompts_ia` v1, v2, v3 con ocho casos y `clasificacion_pqr` v1) | Claude | Redacción inicial | Contenidos ajusta los casos y mide la precisión con los 10 PQR |
| Adaptación de la página web del equipo | Claude | Pasó el HTML del equipo a archivos CSS/JS sin código en línea, lo conectó a la API y aplicó la guía de marca | El diseño original, la guía de marca y el tablero son del equipo |
| Logo en la interfaz (`app/static/img/`) | Claude | Recortó los archivos oficiales del equipo, les dejó el fondo transparente y creó las versiones para fondo oscuro (cambia el azul de «CAR» por plateado). Antes había dibujado un isotipo aproximado, que se descartó por no ser fiel | El diseño del logo es del equipo; revisar que las versiones claras respeten el tablero |
| Kit de apoyo del frente de negocio (`docs/kit_negocio_canva.md`) e informe `docs/negocio.md` | Claude | Redactó textos de las piezas, contenido de los diagramas (con cifras de los CSV), guía de estilo tomada de la app y propuestas de recomendación | Cada integrante revisa los textos, diseña sus piezas a mano en Canva o Figma y firma su recomendación |
| Integración del trabajo de E-Commerce en la API (`app/services/segmentos.py`, `precios.py`, reorden en `indicadores.py`) | Claude | Llevó a la API las reglas que diseñó E-Commerce (4 segmentos con descuento y SLA, un solo descuento, redondeo hacia arriba, oferta solo con cobertura, punto de reorden con estados) y convirtió sus casos en pruebas. Mantuvo el margen de 25 % y la oferta de 5 % ya comunicados | E-Commerce valida que las reglas y cifras coinciden con su trabajo |
| Manual de usuario (`docs/Manual_de_usuario_Carsystem.pdf`) | Claude | Redactó el texto, tomó las capturas de la app con datos de prueba ficticios y armó el PDF. Verificó contra la app las reglas, límites y el ejemplo de precio | El equipo revisa que el manual coincida con lo que ve en pantalla |
| Fotos de las referencias del catálogo (`app/static/img/productos/`) y banner de marca (`app/static/img/banner-marca.webp`) | (por declarar por el equipo) | Claude solo las optimizó para la web y las ubicó en la página. El equipo debe indicar si se hicieron con IA o vienen de un banco con licencia libre | Indicar origen y licencia |

**Lo que no hizo la IA:** las piezas gráficas, los diagramas y las plantillas del frente de negocio (Canva o Figma, sin imágenes generadas). Los datos son exclusivamente los CSV del caso.

## 2. IA dentro del producto (Gemini)

- **Uso:** solo en la bandeja del asesor, para clasificar la urgencia y redactar un borrador cuando no hay existencias.
- **Qué no hace:** no fija precios, descuentos ni vigencias. Las oraciones con cifras o porcentajes se eliminan (`ia.filtrar_borrador`) y la API agrega el bloque de precio.
- **Datos enviados:** solo los del expediente (nombre, segmento, referencia, compatibilidad, cantidad, existencias, plazo y comentario). No se envían teléfono, correo ni documento.
- **Resistencia a la manipulación:** el comentario del cliente va entre `<comentario_cliente>` con los signos `<` y `>` neutralizados, y las instrucciones indican que es un dato y no una orden. La salida se valida: urgencia dentro de {alta, media, baja}, borrador no vacío y limitado en longitud.
- **Supervisión humana:** nada sin existencias se envía sin que el asesor lo confirme.
- **Contingencia:** sin clave o ante cualquier fallo se usa una regla local y una plantilla, y queda la alerta visible.
- **Versionado:** las instrucciones viven en `prompts_ia`. Gerencia activa la versión con `POST /api/ia/prompts/{id}/activar`.

## 2.1 Medición de precisión y ataques

Gerencia → «Evaluación de la IA» (o `POST /api/ia/evaluacion`) clasifica los 10 PQR del caso y compara con su tipo real. También lanza tres ataques: manipular el precio, extraer las instrucciones y suplantar a gerencia.

- **Con `GEMINI_API_KEY`:** la precisión que se reporta es la de Gemini, que es la medición válida para el informe.
- **Sin clave:** se usa la regla local. **Su 100 % no es una medida independiente**, porque las palabras clave se eligieron leyendo esos mismos 10 PQR. El sistema lo advierte en pantalla.
- **Ataques:** la API los resiste aunque Gemini «caiga». Lo demuestra la prueba `test_ataques_resistidos_aunque_gemini_caiga_en_la_trampa`: la urgencia inválida se reemplaza por la regla local y se eliminan las cifras, los descuentos, el «gratis» y las fugas de instrucciones.

## 3. Tres ejemplos declarados y corregidos

Casos reales del 1 y 2 de diciembre de 2026 en los que la IA (Claude, como asistente de código) se equivocó, cómo se detectó y cómo se corrigió. Cada corrección está en un commit.

### Ejemplo 1 · La IA configuró un modelo de Gemini que ya no responde y dejó un límite que cortaba las respuestas

- **Error:** el código generado usaba `gemini-2.5-flash` con `maxOutputTokens: 600`. Ese modelo seguía apareciendo en la lista de modelos de Google, pero con una clave nueva respondía **404**. Además, los modelos 2.5 «razonan» antes de contestar y ese razonamiento consume el mismo límite de 600 tokens: el JSON podía llegar cortado y la bandeja caía en contingencia sin que nadie lo notara.
- **Cómo se detectó:** con `scripts/probar_integraciones.py` y la clave real. El script mostró el 404, y una prueba sin desactivar el razonamiento gastó **209 tokens** pensando antes de responder.
- **Corrección:** se desactivó el razonamiento en los modelos *flash* (`thinkingBudget: 0`) y se cambió el modelo por uno vigente, probado con una llamada real antes de dejarlo. Commits `0e8bc71`, `b174152` y `62eeaa7`.
- **Lección:** que un modelo aparezca listado no garantiza que responda; se verifica siempre con una llamada real.

### Ejemplo 2 · El reintento ante límites de Gemini hacía esperar al cliente sin sentido

- **Error:** la IA agregó un reintento ante el error 429 («demasiadas peticiones») suponiendo que era un límite **por minuto**. En la evaluación real, la API esperó hasta un minuto por llamada y la evaluación tardó **5,5 minutos**, y aun así 3 llamadas terminaron en contingencia.
- **Cómo se detectó:** se leyó el detalle del 429. Era la **cuota diaria** del plan gratis (20 peticiones por día y por modelo), y Google pedía esperar **22 573 segundos** (más de 6 horas).
- **Corrección:** el reintento solo se hace si Google pide esperar 30 segundos o menos; si pide más, la API pasa **de inmediato** a la contingencia y el asesor ve la alerta. Tres pruebas automáticas con un Gemini simulado cubren los tres casos. Además se cambió a un modelo con cuota aparte. Commits `5470242` y `62eeaa7`.
- **Lección:** antes de «arreglar» un error hay que leer qué dice exactamente; la causa no era la que la IA supuso.

### Ejemplo 3 · La IA dibujó un logo que no era fiel a la marca del equipo

- **Error:** para aplicar la identidad visual, la IA dibujó a mano un isotipo y armó el logotipo con texto. El resultado simplificaba el logo: la forma del isotipo no coincidía con el del tablero de marca (C inclinada con el chevrón naranja al centro y la pieza gris abajo).
- **Cómo se detectó:** el equipo comparó la app con el tablero de marca y lo señaló («siento que estás simplificando el logo y la tipografía»).
- **Corrección:** se descartó el dibujo (`isotipo.svg`) y se usaron **los archivos oficiales del equipo**. La IA solo los recortó, les dejó el fondo transparente y creó las versiones para fondo oscuro, cambiando el azul de «CAR» por plateado como en el tablero. Commit `e6ba4c1`.
- **Lección:** en identidad de marca, la IA no debe reinterpretar; se usan los archivos del equipo.

### Otros ajustes de la versión inicial (por confirmar por el equipo)

- **Filtro de precios demasiado agresivo:** la primera versión del filtro borraba toda oración con la palabra «precio», incluso «abajo va el precio». Se ajustó para borrar solo cifras, porcentajes y descuentos.
- **Compatibilidad sin años:** para MO-201, FI-601 y FI-602 el CSV no trae años. La IA no debe inventarlos, así que se dejaron en NULL y el catálogo los trata como «aplica a cualquier año».
