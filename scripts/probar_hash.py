import sys
sys.stdout.reconfigure(encoding="utf-8")
import hashlib
import hmac
import secrets


def crear_hash(clave: str) -> str:
	sal = secrets.token_bytes(16)
	derivada = hashlib.pbkdf2_hmac("sha256", clave.encode("utf-8"), sal, 600_000)
	return f"{sal.hex()}:{derivada.hex()}"


def verificar_clave(clave: str, hash_guardado: str) -> bool:
	try:
		sal_hex, derivada_hex = hash_guardado.split(":", 1)
		sal = bytes.fromhex(sal_hex)
		derivada_esperada = bytes.fromhex(derivada_hex)
	except ValueError:
		return False

	derivada = hashlib.pbkdf2_hmac("sha256", clave.encode("utf-8"), sal, 600_000)
	return hmac.compare_digest(derivada, derivada_esperada)


clave = "MiClaveDePrueba2026"
hash_guardado = crear_hash(clave)
print("Así se guarda en la base:", hash_guardado)
print("¿Clave correcta?", verificar_clave(clave, hash_guardado))
print("¿Clave falsa?", verificar_clave("otra", hash_guardado))