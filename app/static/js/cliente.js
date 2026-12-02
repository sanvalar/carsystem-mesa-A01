// Pantalla del rol cliente: sus cotizaciones y sus autorizaciones.
(() => {
  const $ = (id) => document.getElementById(id);
  const el = U.el;
  const s = API.sesion();
  if (!s) { location.href = "/login"; return; }
  if (s.usuario.rol !== "cliente") { location.href = "/panel"; return; }
  $("quien").textContent = s.usuario.usuario;
  $("salir").addEventListener("click", API.cerrarSesion);
  const auth = { auth: true };

  function tabla(t, columnas, filas, vacio) {
    U.vaciar(t);
    t.append(el("thead", {}, el("tr", {}, columnas.map(c => el("th", { class: c.num ? "num" : null, text: c.t })))));
    const cuerpo = el("tbody");
    if (!filas.length) cuerpo.append(el("tr", {}, el("td", { colspan: columnas.length, class: "ayuda", text: vacio })));
    for (const f of filas) cuerpo.append(el("tr", {}, columnas.map(c => {
      const v = c.f ? c.f(f) : f[c.k];
      return el("td", { class: c.num ? "num" : null }, v instanceof Node ? v : (v == null ? "—" : String(v)));
    })));
    t.append(cuerpo);
  }

  async function cargar() {
    const r = await API.get("/api/mis-cotizaciones", auth);
    U.vaciar($("saludo")).append(r.cliente
      ? el("h2", { text: `Hola, ${r.cliente.nombre}` })
      : el("div", { class: "aviso info", text: `Aún no hay cotizaciones con el correo ${s.usuario.usuario}. Cotiza desde el catálogo usando este mismo correo y aparecerán aquí.` }));
    tabla($("t-cotizaciones"), [
      { t: "Cotización", k: "codigo" }, { t: "Fecha", f: f => (f.hora_solicitud || "").slice(0, 16) },
      { t: "Repuesto", f: f => `${f.sku} · ${f.producto}` }, { t: "Cant.", k: "cantidad", num: true },
      { t: "Total", f: f => f.total == null ? "En revisión del asesor" : U.cop(f.total), num: true },
      { t: "Válida hasta", k: "vigencia_hasta" },
      { t: "Estado", f: f => el("span", { class: `insignia ${f.estado === "Ganada" ? "ins-ok" : f.estado === "Perdida" ? "ins-mal" : f.estado === "Enviada" ? "ins-neutra" : "ins-alerta"}`, text: f.estado }) },
      { t: "Respuesta", f: f => U.duracion(f.segundos_respuesta), num: true },
    ], r.cotizaciones, "Sin cotizaciones todavía.");

    const d = await API.get("/api/mis-datos", auth);
    const cont = U.vaciar($("datos"));
    if (!d.cliente) { cont.append(el("p", { class: "ayuda", text: "Sin datos registrados." })); return; }
    const c = d.cliente;
    cont.append(el("p", { text: `${c.nombre} · ${c.segmento} · ${c.email || ""} · ${c.telefono || "sin teléfono"}` }));
    const t = el("table");
    tabla(t, [{ t: "Autorización", f: x => x.tipo === "tratamiento_datos_ley_1581" ? "Tratamiento de datos (Ley 1581)" : "Mensajes de seguimiento" },
      { t: "Fecha", k: "fecha" }, { t: "Estado", f: x => x.revocado_en ? `Revocada el ${x.revocado_en}` : "Vigente" }], d.consentimientos, "—");
    cont.append(t);
    const vigente = d.consentimientos.some(x => x.tipo === "seguimiento_comercial" && !x.revocado_en);
    const msg = el("div");
    if (vigente) cont.append(msg, el("button", { class: "boton secundario", type: "button", text: "Dejar de recibir mensajes de seguimiento", onclick: async () => {
      try { await API.post("/api/mis-datos/revocar-seguimiento", undefined, auth); U.aviso(msg, "ok", "Listo: no recibirás más mensajes de seguimiento."); setTimeout(cargar, 1200); }
      catch (e) { U.aviso(msg, "error", e.message); }
    } }));
    cont.append(el("p", { class: "ayuda", text: "Para actualizar, rectificar o suprimir tus datos, escríbenos citando este correo." }));
  }
  cargar().catch(e => U.aviso($("saludo"), "error", e.message));
})();
