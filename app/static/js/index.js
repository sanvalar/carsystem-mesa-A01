// Página pública: catálogo real desde la API, preguntas frecuentes, oferta vigente y solicitud de cotización.
(() => {
  const $ = (id) => document.getElementById(id);
  const el = U.el;
  const codigoCampana = (new URLSearchParams(location.search).get("c") || "")
    .toUpperCase().replace(/[^A-Z0-9-]/g, "").slice(0, 20) || null;
  const ICONOS = { "Frenos": "🔧", "Motor": "⚙️", "Suspensión": "🔩", "Eléctrico": "🔋", "Refrigeración": "🌡️", "Filtros": "🧰" };
  let vehiculos = [];
  let todos = [];         // catálogo completo (para el selector del formulario)
  let preseleccion = null;

  // ------------------------------ catálogo ------------------------------
  async function iniciar() {
    $("year").textContent = new Date().getFullYear();
    const [veh, cat] = await Promise.all([API.get("/api/catalogo/vehiculos"), API.get("/api/catalogo")]);
    vehiculos = veh; todos = cat;
    for (const v of vehiculos) $("brand").append(el("option", { value: v.marca, text: v.marca }));
    for (const p of todos) $("f-ref").append(el("option", { value: p.sku, text: `${p.sku} · ${p.producto} (${p.marca_repuesto})` }));
    $("d-referencias").textContent = todos.length;
    $("d-unidades").textContent = todos.reduce((s, p) => s + p.existencias, 0);
    pintar(todos);
    cargarOferta();
    cargarPreguntas();
  }

  $("brand").addEventListener("change", () => {
    const sel = $("line");
    U.vaciar(sel).append(el("option", { value: "", text: "Todas las líneas" }));
    const marca = vehiculos.find(v => v.marca === $("brand").value);
    sel.disabled = !marca;
    if (marca) for (const l of marca.lineas) {
      sel.append(el("option", { value: l.linea, text: l.linea + (l.anio_desde ? ` (${l.anio_desde}–${l.anio_hasta})` : "") }));
    }
    buscar();
  });
  $("line").addEventListener("change", buscar);
  $("buscar").addEventListener("click", buscar);
  $("anio").addEventListener("change", buscar);
  let t = null;
  $("q").addEventListener("input", () => { clearTimeout(t); t = setTimeout(buscar, 250); });

  async function buscar() {
    const params = new URLSearchParams();
    if ($("brand").value) params.set("marca", $("brand").value);
    if ($("line").value) params.set("linea", $("line").value);
    const anio = parseInt($("anio").value, 10);
    if (anio >= 1980 && anio <= 2030) params.set("anio", anio);
    try {
      const lista = await API.get("/api/catalogo?" + params.toString());
      const q = $("q").value.trim().toLowerCase();
      pintar(q ? lista.filter(p => `${p.sku} ${p.producto} ${p.categoria} ${p.marca_repuesto} ${p.compatibilidad}`.toLowerCase().includes(q)) : lista);
    } catch (e) { U.vaciar($("products")).append(el("div", { class: "vacio", text: e.message })); }
  }

  function pintar(lista) {
    const cont = U.vaciar($("products"));
    const filtros = [$("brand").value, $("line").value, $("anio").value].filter(Boolean).join(" ");
    $("resumen").textContent = `${lista.length} referencia(s)` + (filtros ? ` para ${filtros}` : "") +
      (codigoCampana ? ` · llegaste con el código ${codigoCampana}` : "");
    if (!lista.length) {
      cont.append(el("div", { class: "vacio" },
        el("p", { text: "No encontramos resultados para esa búsqueda." }),
        el("button", { class: "btn orange small", type: "button", text: "Pedir ayuda a un asesor", onclick: () => abrir(null) })));
      return;
    }
    for (const p of lista) cont.append(tarjeta(p));
  }

  // Foto de la referencia (app/static/img/productos/<SKU>.webp); si falta, vuelve el ícono de la categoría.
  function foto(p) {
    const icono = ICONOS[p.categoria] || "⚙️";
    return el("img", { src: `/static/img/productos/${encodeURIComponent(p.sku)}.webp`, alt: p.producto, loading: "lazy",
      width: 640, height: 640, onerror: e => e.target.replaceWith(document.createTextNode(icono)) });
  }

  function tarjeta(p) {
    const clase = p.existencias <= 0 ? "no" : p.estado_existencias === "Pocas unidades" ? "pocas" : "ok";
    const texto = p.existencias <= 0 ? `Sin existencias · reposición ~${p.tiempo_reposicion_dias} días`
      : `${p.existencias} disponibles${clase === "pocas" ? " · pocas unidades" : ""}`;
    return el("article", { class: "card" },
      el("div", { class: "art" }, el("span", { class: "cat", text: p.categoria }), foto(p)),
      el("div", { class: "body" },
        el("small", { text: `${p.sku} · ${p.marca_repuesto} ${p.referencia_fabricante}` }),
        el("h3", { text: p.producto }),
        el("p", { text: p.compatibilidad }),
        el("div", { class: "spec", text: `${p.especificacion} · Garantía ${p.garantia_meses} meses` }),
        p.requiere_confirmacion ? el("span", { class: "chip", text: "Un asesor confirma la compatibilidad" }) : null,
        el("div", { class: "bottom" },
          el("div", {}, el("div", { class: "price", text: U.cop(p.precio_cop) }), el("div", { class: `stock ${clase}`, text: texto })),
          el("button", { class: "btn orange small", type: "button", text: "Cotizar", onclick: () => abrir(p) }))));
  }

  // ------------------------------ oferta y preguntas ------------------------------
  async function cargarOferta() {
    try {
      const o = await API.get("/api/oferta");
      const partes = [];
      if (o.activa) partes.push(`${o.nombre}: ${U.num(o.descuento_pct)} % de descuento hasta el ${o.fin}`);
      if (o.volumen_taller && o.volumen_taller.descuento_pct > 0)
        partes.push(`talleres: hasta ${U.num(o.volumen_taller.descuento_pct)} % por volumen desde ${o.volumen_taller.desde_unidades} unidades (se aplica el mayor descuento, no se suman)`);
      if (partes.length) { $("oferta").textContent = "🔥 " + partes.join(" · "); $("oferta").classList.remove("oculto"); }
    } catch { /* el banner es opcional */ }
  }

  async function cargarPreguntas() {
    try {
      const lista = await API.get("/api/preguntas");
      const cont = U.vaciar($("faq"));
      for (const q of lista) cont.append(el("details", {}, el("summary", { text: q.pregunta }), el("p", { text: q.respuesta })));
    } catch { $("preguntas").classList.add("oculto"); }
  }

  // ------------------------------ modal y solicitud ------------------------------
  document.querySelectorAll(".js-abrir").forEach(b => b.addEventListener("click", () => abrir(null)));
  function abrir(p) {
    preseleccion = p;
    $("form").classList.remove("oculto");
    $("resultado").classList.add("oculto");
    U.vaciar($("notice"));
    $("f-ref").value = p ? p.sku : "";
    const v = [$("brand").value, $("line").value, $("anio").value].filter(Boolean).join(" ");
    if (v && !$("f-vehiculo").value) $("f-vehiculo").value = v;
    $("modal").classList.remove("oculto");
    document.body.style.overflow = "hidden";
    $("f-nombre").focus();
  }
  function cerrar() { $("modal").classList.add("oculto"); document.body.style.overflow = ""; }
  $("m-cerrar").addEventListener("click", cerrar);
  $("modal").addEventListener("click", e => { if (e.target.id === "modal") cerrar(); });
  document.addEventListener("keydown", e => { if (e.key === "Escape") cerrar(); });

  $("form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const n = $("notice");
    const obligatorios = ["f-nombre", "f-email", "f-telefono", "f-tipo", "f-ref", "f-canal"];
    const falta = obligatorios.find(id => !$(id).value.trim());
    if (falta) { U.aviso(n, "error", "Completa los campos obligatorios (*)."); $(falta).focus(); return; }
    if (!$("f-email").checkValidity()) { U.aviso(n, "error", "Revisa el correo electrónico."); return; }
    if (!$("f-ley").checked) { U.aviso(n, "error", "Debes autorizar el tratamiento de datos (Ley 1581) para continuar."); return; }
    const cuerpo = {
      nombre: $("f-nombre").value.trim(), email: $("f-email").value.trim(), telefono: $("f-telefono").value.trim(),
      tipo_cliente: $("f-tipo").value, sku: $("f-ref").value, cantidad: parseInt($("f-cantidad").value, 10) || 1,
      canal_origen: $("f-canal").value, vehiculo: $("f-vehiculo").value.trim() || null,
      comentario: $("f-detalle").value.trim() || null, codigo_campana: codigoCampana,
      acepta_ley_1581: true, acepta_seguimiento: $("f-seguimiento").checked,
    };
    $("f-enviar").disabled = true;
    U.aviso(n, "info", "Enviando…");
    try {
      const r = await API.post("/api/solicitudes", cuerpo);
      mostrarResultado(r);
      buscar();
      todos = await API.get("/api/catalogo");
      $("d-unidades").textContent = todos.reduce((s, p) => s + p.existencias, 0);
    } catch (err) { U.aviso(n, "error", err.message); }
    finally { $("f-enviar").disabled = false; }
  });

  function mostrarResultado(r) {
    $("form").classList.add("oculto");
    const cont = U.vaciar($("resultado"));
    cont.classList.remove("oculto");
    if (r.tipo_respuesta === "automatica") {
      cont.append(
        el("div", { class: "aviso ok", text: `¡Listo! Cotización generada en ${U.duracion(r.segundos_respuesta)} y enviada a tu correo.` }),
        el("div", { class: "nota", text: `Cotización ${r.cotizacion} · ${r.producto.sku} ${r.producto.nombre}` }),
        el("div", { class: "total", text: U.cop(r.total) }),
        el("dl", {},
          el("dt", { text: "Cantidad" }), el("dd", { text: r.cantidad }),
          el("dt", { text: "Precio unitario" }), el("dd", { text: U.cop(r.precio_unitario) }),
          el("dt", { text: "Precio de lista" }), el("dd", { text: U.cop(r.precio_lista) }),
          el("dt", { text: "Ahorro" }), el("dd", { text: `${U.num(r.descuento_pct, 2)} %` }),
          el("dt", { text: "Oferta válida hasta" }), el("dd", { text: r.vigencia_hasta })),
        el("p", { class: "nota", text: "Para confirmar el pedido responde el correo o escríbenos por WhatsApp citando el número de cotización." }));
    } else {
      cont.append(el("div", { class: "aviso info", text: r.mensaje }),
        el("p", { text: `Número de solicitud: ${r.cotizacion}. Te escribiremos al correo que registraste.` }));
    }
    cont.append(el("button", { class: "btn dark full", type: "button", text: "Cerrar", onclick: cerrar }));
  }

  iniciar().catch(e => U.vaciar($("products")).append(el("div", { class: "vacio", text: "No fue posible cargar el catálogo: " + e.message })));
})();
