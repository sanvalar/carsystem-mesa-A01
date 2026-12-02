document.getElementById("form-login").addEventListener("submit", async (e) => {
  e.preventDefault();
  const boton = document.getElementById("entrar");
  const msg = document.getElementById("mensaje");
  boton.disabled = true;
  try {
    const r = await API.post("/api/auth/login", {
      usuario: document.getElementById("usuario").value.trim(),
      password: document.getElementById("password").value,
    });
    API.guardarSesion({ token: r.access_token, usuario: r.usuario });
    location.href = r.usuario.rol === "cliente" ? "/mis-cotizaciones" : "/panel";
  } catch (err) {
    U.aviso(msg, "error", err.message);
  } finally {
    boton.disabled = false;
  }
});
