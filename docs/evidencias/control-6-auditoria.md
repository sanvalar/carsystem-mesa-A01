# Control 6: Usuario y hora de cada cambio

## Qué es
Cada cambio de estado o de precio guarda una fila en la tabla `auditoria`: usuario, fecha y hora, campo, valor anterior y valor nuevo.

## Evidencia
- [x] Captura: cambio de estado de una cotización. → [salida de la API](salidas/control-6-auditoria.txt): cierre Enviada → Ganada
- [x] Captura: fila nueva en `auditoria` con usuario y hora. → [consulta a la tabla](salidas/control-6-auditoria.txt): usuario, hora, campo, valor anterior y nuevo

## Cómo lo comprueba el jurado
Como asesor, cierre una cotización. Como gerencia, revise el registro de cambios: aparece el usuario y la hora.


## En el MVP integrado (cómo se comprueba)
- **Dónde:** tabla `auditoria` (fecha, usuario, acción, registro, **campo, valor anterior, valor nuevo**, IP). Registra cierres, confirmaciones, precios, parámetros, inventario, usuarios, ingresos y respaldos.
- **Probar:** como asesor, cierre una cotización (pestaña Cotizaciones abiertas). Como gerencia, abra Gerencia → Auditoría: verá `asesor.prueba@carsystem.test · estado · Enviada → Ganada` con fecha y hora.
- **Prueba automática:** `tests/test_kit.py::test_auditoria_guarda_campo_antes_y_despues`.
