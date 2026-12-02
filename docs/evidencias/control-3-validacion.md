# Control 3: Validación y consultas parametrizadas

## Qué es
La API valida cada dato (nombre, tipo de cliente, canal y Ley 1581 obligatorios; autorización de seguimiento separada y desmarcada). Todas las consultas SQL usan `?`, nunca texto pegado, lo que evita la inyección SQL.

## Evidencia
- [x] Captura: solicitud sin aceptar la Ley 1581 → error. → [salida de la API](salidas/control-3-validacion.txt): 422
- [x] Captura: escribir `' OR 1=1 --` en un campo → no pasa nada raro. → [salida de la API](salidas/control-3-validacion.txt): filtro y nombre con inyección, la base sigue con 12 productos
- [x] Fragmento de código con consultas `?` (ejemplo: `scripts/crear_practica.py`). → [en la misma salida](salidas/control-3-validacion.txt) (`app/services/flujo.py`)

## Cómo lo comprueba el jurado
Envíe la solicitud sin marcar la Ley 1581: verá el error. Escriba `' OR 1=1 --` en el nombre: se rechaza o se guarda como texto normal.


## En el MVP integrado (cómo se comprueba)
- **Dónde:** modelos Pydantic en `app/schemas.py` (campos extra prohibidos, canal en lista cerrada, Ley 1581 obligatoria, seguimiento aparte y desmarcado). Todas las consultas usan `?`.
- **Probar:** en la página pública, envíe la solicitud sin marcar la Ley 1581 y verá el error. Escriba `' OR 1=1 --` en el nombre: se guarda como texto y el catálogo sigue con 12 referencias.
- **Prueba automática:** `tests/test_seguridad.py::test_validacion_y_consultas_parametrizadas`.
