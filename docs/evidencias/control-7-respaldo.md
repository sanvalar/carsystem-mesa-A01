# Control 7: Respaldo y restauración de SQLite

## Qué es
`scripts/respaldo.py` copia la base a `respaldos/` con fecha y hora (método `backup` de SQLite, seguro con la base en uso). `scripts/restaurar.py` devuelve la base al último respaldo.

## Cómo restaurar si alguien borra datos
1. Detener la API.
2. Ejecutar `python scripts/restaurar.py` (o `python scripts/restaurar.py respaldos/<archivo>.db` para una versión concreta).
3. Volver a levantar la API.

## Evidencia (prueba realizada)
- [x] `crear_practica.py` → 12 referencias. → [captura](../../capturas/kit-practica-hash-respaldo-restauracion.png)
- [x] `respaldo.py` → «Respaldo creado». → [captura del arranque](../../capturas/arranque-respaldo-integraciones.png): «Respaldo creado: carsystem_20261201_224221.db»
- [x] `borrar_prueba.py` → quedan 11. → [captura](../../capturas/kit-practica-hash-respaldo-restauracion.png)
- [x] `restaurar.py` → vuelven a ser 12. → [captura](../../capturas/kit-practica-hash-respaldo-restauracion.png)

## Cómo lo comprueba el jurado
Ejecute los cuatro scripts en ese orden: la referencia borrada vuelve.


## En el MVP integrado (cómo se comprueba)
- La base del MVP es `carsystem.db`, la misma de esta práctica. `iniciar.bat` / `iniciar.sh` hacen un respaldo en cada arranque.
- `scripts/respaldo.py` y `scripts/restaurar.py` sirven para el MVP completo. La restauración verifica la integridad y guarda la base actual en `respaldos/antes_de_restaurar/`.
- La práctica de cuatro pasos sigue funcionando: `crear_practica.py` crea su tabla `inventario` dentro de `carsystem.db` sin tocar las tablas del MVP.
- Gerencia también puede respaldar desde el panel (Gerencia → Respaldo de la base) o con `POST /api/admin/respaldo`.
- **Detenga la API antes de restaurar.**
