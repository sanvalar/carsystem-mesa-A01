# Declaración de uso de inteligencia artificial

El reto permite usar IA, incluido el código, siempre que se declare y se documente. Esta es la declaración del equipo.

## 1. IA usada para construir el MVP

| Parte | Herramienta | Qué hizo la IA | Revisión humana requerida |
|---|---|---|---|
| Plan inicial (esquema y endpoints) | Claude (Anthropic) | Propuso el esquema de 22 tablas y la lista de endpoints | El equipo valida que cubre los 8 componentes |
| Código de la API (`app/`) | Claude | Generó routers, servicios, reglas de precio, seguridad e integraciones | Revisión de reglas de negocio con E-Commerce (márgenes, oferta, umbrales) |
| `db/schema.sql` y `app/carga.py` | Claude | Generó el esquema y el cargador. **La tabla de compatibilidades fue interpretada por la IA** a partir del texto de `productos.csv` | Contrastar cada fila con el CSV original |
| Interfaz (`app/static/`) | Claude | HTML, CSS y JS de las pantallas | El frente de Contenidos ajusta la guía de estilo y los textos |
| Pruebas (`tests/`) | Claude | 51 pruebas automáticas | Agregar los casos del frente de negocio |
| Documentación (`README.md`, `docs/`) | Claude | Redacción inicial | Completar `despliegue.md` y `negocio.md` |
| Instrucciones de Gemini (`prompts_ia` v1, v2, v3 con ocho casos y `clasificacion_pqr` v1) | Claude | Redacción inicial | Contenidos ajusta los casos y mide la precisión con los 10 PQR |
| Adaptación de la página web del equipo | Claude | Pasó el HTML del equipo a archivos CSS/JS sin código en línea, lo conectó a la API y aplicó la guía de marca | El diseño original, la guía de marca y el tablero son del equipo |
| Logo en la interfaz (`app/static/img/`) | Claude | Recortó los archivos oficiales del equipo, les dejó el fondo transparente y creó las versiones para fondo oscuro (cambia el azul de «CAR» por plateado). Antes había dibujado un isotipo aproximado, que se descartó por no ser fiel | El diseño del logo es del equipo; revisar que las versiones claras respeten el tablero |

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

## 3. Tres ejemplos declarados y corregidos (plantilla para el equipo)

Registre aquí tres casos reales en los que la IA se equivocó y cómo se corrigió. Por ejemplo:

1. **Filtro de precios demasiado agresivo:** la primera versión del filtro borraba toda oración con la palabra «precio», incluso «abajo va el precio». Se ajustó para borrar solo cifras, porcentajes y descuentos.
2. **Compatibilidad sin años:** para MO-201, FI-601 y FI-602 el CSV no trae años. La IA no debe inventarlos, así que se dejaron en NULL y el catálogo los trata como «aplica a cualquier año».
3. *(Agregue un caso de la prueba con los 10 PQR o con los ataques de manipulación.)*
