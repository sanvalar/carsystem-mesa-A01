# Control 5: Solo datos del caso

## Qué es
La base se carga únicamente con los 9 CSV del expediente (carpeta `datos/`). Los teléfonos vienen enmascarados. Los clientes de prueba usan correos del equipo. Los 4 clientes con autorización «No registrado» se guardan como **no autorizan** y no reciben seguimiento.

## Evidencia
- [x] Captura de `crear_practica.py`: `Referencias: 12 | Registradas: 284 | Físicas: 127` y `True`. → [captura](../../capturas/kit-practica-hash-respaldo-restauracion.png)
- [x] Lista de los 9 CSV en `datos/`. → [salida](salidas/control-5-datos-caso.txt)
- [x] Captura del script de carga del MVP. → [conteo por tabla y contraste 284/127](salidas/control-5-datos-caso.txt) · [arranque](../../capturas/arranque-respaldo-integraciones.png)

## Cómo lo comprueba el jurado
Compare el inventario del MVP: 12 referencias, 284 registradas frente a 127 físicas (INV-01).


## En el MVP integrado (cómo se comprueba)
- **Dónde:** `app/carga.py` carga solo los 9 CSV de `datos/`. Solo se registra autorización Ley 1581 a los clientes con «Sí»; los 4 con «No registrado» quedan sin autorización y no reciben seguimiento.
- **Probar:** en el panel, pestaña Inventario, verá «284 unidades registradas en la hoja frente a 127 contadas físicamente».
- **Prueba automática:** `tests/test_flujos.py::test_carga_csv_y_contraste_inventario`.
