# Control 1: Autenticación con hash

## Qué es
Las contraseñas nunca se guardan tal cual. Se guarda un hash PBKDF2-SHA256 con sal aleatoria y 600 000 iteraciones (`scripts/probar_hash.py`). Al iniciar sesión se compara con `hmac.compare_digest`.

## Evidencia
- [ ] Captura de `probar_hash.py`: hash `sal:derivada`, `True` con la clave correcta y `False` con la falsa.
- [ ] Captura de la tabla `usuarios` del MVP: columna `password_hash`, sin contraseñas visibles.
- [ ] Captura de la verificación en dos pasos en Google, GitHub y Make (carpeta `capturas/`).

## Cómo lo comprueba el jurado
Entre con el usuario de prueba del formulario docente: funciona. Escriba una contraseña incorrecta: lo rechaza. Abra la tabla `usuarios`: solo verá hashes.


## En el MVP integrado (cómo se comprueba)
- **Dónde:** `app/security.py` (`crear_hash`, `verificar_password`). Usa PBKDF2-SHA256 con 600 000 iteraciones y también acepta el formato `sal:derivada` de `seguridad/seguridad.py`.
- **Probar:** entre en `/login` con `asesor.prueba@carsystem.test` y la contraseña de `CLAVE_ASESOR`; con una contraseña errada responde «Usuario o contraseña incorrectos» y queda `login_fallido` en la auditoría.
- **Base:** `SELECT usuario, rol, password_hash FROM usuarios;` en `carsystem.db` muestra solo hashes.
- **Prueba automática:** `tests/test_seguridad.py::test_contrasenas_con_hash` y `tests/test_kit.py::test_hash_del_kit_es_compatible`.
