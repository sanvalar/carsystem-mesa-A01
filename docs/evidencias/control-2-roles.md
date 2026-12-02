# Control 2: Rol verificado en la API

## Qué es
La API revisa el rol en cada petición. Solo **gerencia** cambia precios y ve la cartera RFM. Otro rol recibe error 403, aunque intente llamar la API directamente.

## Evidencia
- [ ] Captura: como asesor, intento de cambiar un precio → 403.
- [ ] Captura: como gerencia, el mismo cambio funciona.
- [ ] Fragmento de código con la verificación de rol.

## Cómo lo comprueba el jurado
Entre como asesor e intente cambiar el precio de FR-101: verá «No autorizado». Entre como gerencia: sí puede.


## En el MVP integrado (cómo se comprueba)
- **Dónde:** `requiere_rol()` en `app/security.py` vuelve a leer el rol desde la base en cada petición. Roles: `cliente`, `asesor`, `gerencia`.
- **Probar:** como asesor, la pestaña Gerencia no aparece. Si llama `PUT /api/productos/FR-101/precio` desde `/docs`, responde **403 «No autorizado para su rol.»**. Como gerencia, el cambio funciona (Gerencia → Precios de lista). La cartera RFM (`/api/analitica/rfm`) también es solo de gerencia.
- **Prueba automática:** `tests/test_precios.py::test_api_solo_gerencia_cambia_precios`.
