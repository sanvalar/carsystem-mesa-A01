// Panel del asesor y de gerencia. Todo pasa por la API con JWT.
(() => {
  const $ = (id) => document.getElementById(id);
  const s = API.sesion();
  if (!s) { location.href = "/login"; return; }
  if (s.usuario.rol === "cliente") { location.href = "/mis-cotizaciones"; return; }
  const esAdmin = s.usuario.rol === "gerencia";
  $("quien").textContent = `${s.usuario.nombre} · ${s.usuario.rol}`;
  $("salir").addEventListener("click", API.cerrarSesion);
  if (esAdmin) document.querySelectorAll(".solo-admin").forEach(n => n.classList.remove("oculto"));

  const auth = { auth: true };
  const el = U.el;
  let motivos = null;
  let pestanaActual = "bandeja";
  let temporizador = null;

  // --------------------------- navegación ---------------------------
  const cargadores = {
    bandeja: cargarBandeja, cotizaciones: cargarCotizaciones, tablero: cargarTablero,
    clientes: cargarClientes, inventario: cargarInventario, gerencia: cargarGerencia,
  };
  document.querySelectorAll(".pestanas button").forEach(b => b.addEventListener("click", () => mostrar(b.dataset.p)));
  function mostrar(p) {
    pestanaActual = p;
    document.querySelectorAll(".pestanas button").forEach(b => b.classList.toggle("activa", b.dataset.p === p));
    for (const k of Object.keys(cargadores)) $("p-" + k).classList.toggle("oculto", k !== p);
    clearInterval(temporizador);
    cargadores[p]().catch(err => console.error(err));
    if (p === "tablero" || p === "bandeja") temporizador = setInterval(() => cargadores[p]().catch(() => {}), 15000);
  }

  function tabla(t, columnas, filas, vacio = "Sin registros.") {
    U.vaciar(t);
    t.append(el("thead", {}, el("tr", {}, columnas.map(c => el("th", { class: c.num ? "num" : null, text: c.t })))));
    const cuerpo = el("tbody");
    if (!filas.length) cuerpo.append(el("tr", {}, el("td", { colspan: columnas.length, class: "ayuda", text: vacio })));
    for (const f of filas) {
      cuerpo.append(el("tr", {}, columnas.map(c => {
        const v = c.f ? c.f(f) : f[c.k];
        return el("td", { class: c.num ? "num" : null }, v instanceof Node ? v : (v == null ? "—" : String(v)));
      })));
    }
    t.append(cuerpo);
  }
  function modal(...hijos) {
    const m = U.vaciar($("modal"));
    m.append(el("div", { class: "cabecera" }, el("div"), el("button", { class: "cerrar", type: "button", text: "×", onclick: cerrarModal })), ...hijos);
    $("velo").classList.remove("oculto");
  }
  function cerrarModal() { $("velo").classList.add("oculto"); }
  $("velo").addEventListener("click", e => { if (e.target.id === "velo") cerrarModal(); });

  const insUrgencia = (u) => el("span", { class: `insignia ${u === "alta" ? "ins-mal" : u === "media" ? "ins-alerta" : u === "baja" ? "ins-ok" : "ins-neutra"}`, text: u ? `Urgencia ${u}` : "Clasificando…" });

  // --------------------------- bandeja ---------------------------
  async function cargarBandeja() {
    const items = await API.get("/api/bandeja", auth);
    const n = $("n-bandeja");
    n.textContent = items.length; n.classList.toggle("oculto", !items.length);
    const cont = U.vaciar($("bandeja"));
    if (!items.length) { cont.append(el("div", { class: "aviso ok", text: "Sin pendientes. Todas las solicitudes con existencias se respondieron automáticamente." })); return; }
    for (const c of items) {
      const area = el("textarea", { maxlength: 2000 }); area.value = c.borrador || "";
      const msg = el("div");
      const alertas = Array.isArray(c.ia_alertas) ? c.ia_alertas : [];
      cont.append(el("article", { class: "tarjeta item-bandeja" },
        el("div", { class: "meta-linea" },
          insUrgencia(c.urgencia),
          el("strong", { text: c.codigo }),
          el("span", { text: `${c.cliente} (${c.segmento}) · ${c.canal}` }),
          el("span", { text: `Recibida ${c.hora_solicitud}` }),
          c.ia_origen ? el("span", { class: "insignia ins-neutra", text: c.ia_origen === "gemini" ? `Gemini ${c.ia_prompt_version}` : "Contingencia (sin IA)" }) : null),
        el("div", { text: `${c.sku} · ${c.producto} · piden ${c.cantidad}, hay ${c.stock_disponible} · reposición ${c.tiempo_reposicion_dias} días` }),
        c.motivo_urgencia ? el("div", { class: "ayuda", text: `Motivo de urgencia: ${c.motivo_urgencia}` }) : null,
        c.comentario ? el("div", { class: "ayuda", text: `Comentario del cliente: ${c.comentario}` }) : null,
        ...alertas.map(a => el("div", { class: "aviso alerta", text: a })),
        el("label", { text: "Borrador para el cliente (revíselo antes de enviar)" }), area,
        el("div", { class: "ayuda", text: `La API agregará: precio unitario, total y vigencia calculados con las reglas vigentes (precio de lista ${U.cop(c.precio_lista)}).` }),
        msg,
        el("div", {},
          el("button", { class: "boton", type: "button", text: "Confirmar y enviar", onclick: async (ev) => {
            ev.target.disabled = true;
            try {
              const r = await API.post(`/api/bandeja/${c.codigo}/confirmar`, { borrador: area.value }, auth);
              U.aviso(msg, "ok", `Enviada: total ${U.cop(r.total)}, válida hasta ${r.vigencia_hasta}. Tiempo de respuesta ${U.duracion(r.segundos_respuesta)}.`);
              setTimeout(cargarBandeja, 1500);
            } catch (e) { U.aviso(msg, "error", e.message); ev.target.disabled = false; }
          } }), " ",
          el("button", { class: "boton secundario", type: "button", text: "Guardar borrador", onclick: async () => {
            try { await API.put(`/api/bandeja/${c.codigo}`, { borrador: area.value }, auth); U.aviso(msg, "ok", "Borrador guardado."); }
            catch (e) { U.aviso(msg, "error", e.message); }
          } }))));
    }
  }

  // --------------------------- cotizaciones ---------------------------
  async function cargarCotizaciones() {
    if (!motivos) motivos = await API.get("/api/cotizaciones/motivos", auth);
    const abiertas = await API.get("/api/cotizaciones?estado=Enviada", auth);
    tabla($("t-cotizaciones"), [
      { t: "Código", k: "codigo" }, { t: "Cliente", f: f => `${f.cliente} (${f.segmento})` },
      { t: "Referencia", f: f => `${f.sku} · ${f.producto}` }, { t: "Cant.", k: "cantidad", num: true },
      { t: "Total", f: f => U.cop(f.total), num: true }, { t: "Canal", k: "canal" },
      { t: "Respuesta", f: f => `${f.tipo_respuesta} · ${U.duracion(f.segundos_respuesta)}` },
      { t: "Vigencia", k: "vigencia_hasta" },
      { t: "", f: f => el("button", { class: "boton pequeno", type: "button", text: "Cerrar", onclick: () => abrirCierre(f) }) },
    ], abiertas, "No hay cotizaciones abiertas.");
    const todas = await API.get("/api/cotizaciones?limite=30", auth);
    tabla($("t-cerradas"), [
      { t: "Código", k: "codigo" }, { t: "Cliente", k: "cliente" }, { t: "Referencia", k: "sku" },
      { t: "Estado", k: "estado" }, { t: "Motivo", f: f => f.motivo ? (f.detalle ? `${f.motivo}: ${f.detalle}` : f.motivo) : "—" },
      { t: "Total", f: f => U.cop(f.total), num: true },
    ], todas.filter(f => f.estado === "Ganada" || f.estado === "Perdida"), "Aún no hay cierres en el MVP.");
  }

  function abrirCierre(c) {
    const resultado = el("select", {}, el("option", { value: "Ganada", text: "Ganada" }), el("option", { value: "Perdida", text: "Perdida" }));
    const motivo = el("select");
    const detalle = el("textarea", { maxlength: 500, placeholder: "Obligatorio si el motivo es 'Otro'" });
    const msg = el("div");
    const llenar = () => { U.vaciar(motivo).append(el("option", { value: "", text: "Seleccione el motivo…" }), ...motivos[resultado.value].map(m => el("option", { value: m, text: m }))); };
    resultado.addEventListener("change", llenar); llenar();
    modal(el("h2", { text: `Cerrar ${c.codigo}` }),
      el("p", { class: "ayuda", text: `${c.cliente} · ${c.sku} ${c.producto} · ${c.cantidad} und. · ${U.cop(c.total)}` }),
      el("div", { class: "campo" }, el("label", { text: "Resultado" }), resultado),
      el("div", { class: "campo" }, el("label", { text: "Motivo (obligatorio)" }), motivo),
      el("div", { class: "campo" }, el("label", { text: "Detalle" }), detalle),
      msg,
      el("button", { class: "boton", type: "button", text: "Registrar cierre", onclick: async (ev) => {
        if (!motivo.value) { U.aviso(msg, "error", "Seleccione el motivo."); return; }
        ev.target.disabled = true;
        try {
          const r = await API.post(`/api/cotizaciones/${c.codigo}/cierre`, { resultado: resultado.value, motivo: motivo.value, detalle: detalle.value.trim() || null }, auth);
          let t = `Cierre registrado (${r.resultado}).`;
          if (r.venta) t += ` Venta ${r.venta}; existencias restantes: ${r.stock_disponible}.`;
          if (r.alerta_reorden) t += ` ⚠ Llegó a su punto de reorden (${r.punto_reorden} und.): hay que pedir al proveedor.`;
          U.aviso(msg, "ok", t);
          setTimeout(() => { cerrarModal(); cargarCotizaciones(); }, 1600);
        } catch (e) { U.aviso(msg, "error", e.message); ev.target.disabled = false; }
      } }));
  }

  // --------------------------- tablero ---------------------------
  function cumple(i) {
    if (i.actual == null || i.meta == null) return "sin-dato";
    return (i.sentido === "menor" ? i.actual <= i.meta : i.actual >= i.meta) ? "cumple" : "no-cumple";
  }
  function barras(datos, etiqueta, valor, { acento = false, sufijo = "" } = {}) {
    const max = Math.max(1, ...datos.map(valor));
    return el("div", { class: "barras" }, datos.map(d => el("div", { class: "barra-fila" },
      el("span", { text: etiqueta(d) }),
      el("div", { class: "barra-pista" }, (() => { const r = el("div", { class: "barra-relleno" + (acento ? " acento" : "") }); r.style.width = `${(valor(d) / max) * 100}%`; return r; })()),
      el("span", { class: "num", text: U.num(valor(d)) + sufijo }))));
  }

  async function cargarTablero() {
    const t = await API.get("/api/tablero", auth);
    $("tb-hora").textContent = "Última actualización: " + new Date().toLocaleTimeString("es-CO");
    const cont = U.vaciar($("tablero"));
    const fmt = (i, v) => i.id === "tiempo_respuesta" && v != null ? (v < 1 ? U.duracion(v * 3600) : U.num(v, 2) + " h") : U.num(v);
    const simples = t.indicadores.filter(i => !i.detalle);
    cont.append(el("div", { class: "kpis" }, simples.map(i => el("div", { class: `tarjeta kpi ${cumple(i)}` },
      el("div", { class: "titulo", text: i.nombre }),
      el("div", { class: "valor", text: fmt(i, i.actual) }),
      el("div", { class: "comparacion" },
        el("span", { text: `Línea base: ${i.linea_base == null ? "sin registro" : fmt(i, i.linea_base)}` }),
        el("span", { text: `Meta: ${i.meta == null ? "por definir" : fmt(i, i.meta)}` }))))));

    const a = t.actual, inv = t.inventario;
    cont.append(el("div", { class: "kpis seccion" },
      el("div", { class: "tarjeta kpi" }, el("div", { class: "titulo", text: "Cotizaciones en el MVP" }), el("div", { class: "valor", text: a.cotizaciones }),
        el("div", { class: "comparacion" }, el("span", { text: `Bandeja: ${a.pendientes_bandeja}` }), el("span", { text: `Abiertas: ${a.abiertas}` }))),
      el("div", { class: "tarjeta kpi" }, el("div", { class: "titulo", text: "Mediana automática / asesor" }),
        el("div", { class: "valor", text: U.duracion(a.mediana_segundos_automaticas) }),
        el("div", { class: "comparacion" }, el("span", { text: `Asesor: ${U.duracion(a.mediana_segundos_asesor)}` }))),
      el("div", { class: `tarjeta kpi ${inv.diferencia === 0 ? "cumple" : "no-cumple"}` }, el("div", { class: "titulo", text: "Inventario INV-01: registrado vs. físico" }),
        el("div", { class: "valor", text: `${inv.registrado_hoja} vs ${inv.fisico_conteo}` }),
        el("div", { class: "comparacion" }, el("span", { text: `Diferencia ${inv.diferencia}` }), el("span", { text: `Disponible hoy: ${inv.disponible_actual}` }))),
      el("div", { class: "tarjeta kpi" }, el("div", { class: "titulo", text: "Línea base de cierres (COT-01)" }),
        el("div", { class: "valor", text: `${t.linea_base.ganadas}/${t.linea_base.cotizaciones}` }),
        el("div", { class: "comparacion" }, el("span", { text: `Pérdidas sin motivo: ${t.linea_base.perdidas_sin_motivo}` }), el("span", { text: `Ganadas sin motivo: ${t.linea_base.ganadas_sin_motivo}` })))));

    const porCanal = (origen) => t.cierres_por_canal.filter(c => c.origen === origen);
    const motivosP = (origen) => t.motivos_perdida.filter(c => c.origen === origen);
    const segmento = t.indicadores.find(i => i.id === "conversion_segmento").detalle;
    const roas = t.indicadores.find(i => i.id === "roas_campana");
    const ab = t.indicadores.find(i => i.id === "ab_recordatorio");
    cont.append(
      el("div", { class: "dos-col seccion" },
        el("div", { class: "tarjeta" }, el("h3", { text: "Cierre por canal · histórico" }), barras(porCanal("csv"), c => `${c.canal} (${c.cotizaciones})`, c => c.tasa_cierre_pct || 0, { sufijo: " %" })),
        el("div", { class: "tarjeta" }, el("h3", { text: "Cierre por canal · MVP" }), porCanal("mvp").length ? barras(porCanal("mvp"), c => `${c.canal} (${c.cotizaciones})`, c => c.tasa_cierre_pct || 0, { acento: true, sufijo: " %" }) : el("p", { class: "ayuda", text: "Aún sin datos." }))),
      el("div", { class: "dos-col seccion" },
        el("div", { class: "tarjeta" }, el("h3", { text: "Motivos de pérdida · histórico" }), barras(motivosP("csv"), m => m.motivo, m => m.cantidad)),
        el("div", { class: "tarjeta" }, el("h3", { text: "Motivos de pérdida · MVP" }), motivosP("mvp").length ? barras(motivosP("mvp"), m => m.motivo, m => m.cantidad, { acento: true }) : el("p", { class: "ayuda", text: "Aún sin pérdidas registradas." }))),
      el("div", { class: "dos-col seccion" },
        el("div", { class: "tarjeta" }, el("h3", { text: "Conversión por segmento" }), barras(segmento, s => `${s.segmento} · ${s.origen === "csv" ? "hist." : "MVP"}`, s => s.conversion_pct || 0, { sufijo: " %" })),
        el("div", { class: "tarjeta" }, el("h3", { text: `ROAS por campaña (umbral ${roas.umbral})` }),
          barras(roas.detalle.filter(r => r.roas != null), r => r.campana_id, r => r.roas, { acento: true }),
          el("p", { class: "ayuda", text: "Campañas sin inversión no tienen ROAS." }))),
      el("div", { class: "dos-col seccion" },
        el("div", { class: "tarjeta" }, el("h3", { text: "A/B del recordatorio" }),
          el("table", {}, el("thead", {}, el("tr", {}, ["Versión", "Enviados", "Ganadas", "Conversión"].map(h => el("th", { text: h })))),
            el("tbody", {}, ab.detalle.map(v => el("tr", {}, el("td", { text: v.variante }), el("td", { text: v.enviados }), el("td", { text: v.ganadas }), el("td", { text: v.conversion_pct == null ? "—" : `${v.conversion_pct} %` }))))),
          el("p", { class: "ayuda", text: ab.ganadora ? `Gana la versión ${ab.ganadora}.` : "Aún no hay ganadora." })),
        el("div", { class: "tarjeta" }, el("h3", { text: "Tiempos de respuesta recientes" }),
          (() => { const tb = el("table"); tabla(tb, [{ t: "Cotización", k: "codigo" }, { t: "Tipo", k: "tipo_respuesta" }, { t: "Canal", k: "canal" }, { t: "Tiempo", f: f => U.duracion(f.segundos_respuesta), num: true }, { t: "Estado", k: "estado" }], t.tiempos_recientes, "Aún sin cotizaciones en el MVP."); return tb; })())),
      inv.bajo_punto_reorden.length ? el("div", { class: "aviso alerta seccion", text: "Pedir al proveedor (disponible ≤ punto de reorden): " + inv.bajo_punto_reorden.map(r => `${r.sku} (${r.stock_disponible}/${r.punto_reorden})`).join(", ") }) : null);
  }

  // --------------------------- clientes ---------------------------
  async function cargarClientes() {
    const q = $("c-buscar").value.trim();
    const lista = await API.get("/api/clientes" + (q ? "?q=" + encodeURIComponent(q) : ""), auth);
    tabla($("t-clientes"), [
      { t: "Código", k: "cliente_id" }, { t: "Nombre", k: "nombre" }, { t: "Segmento", k: "segmento" },
      { t: "Cotiz.", k: "cotizaciones", num: true }, { t: "Compras", k: "compras", num: true },
      { t: "", f: f => el("button", { class: "boton pequeno secundario", type: "button", text: "Historial", onclick: () => verHistorial(f.cliente_id) }) },
    ], lista);
  }
  let busquedaT = null;
  $("c-buscar").addEventListener("input", () => { clearTimeout(busquedaT); busquedaT = setTimeout(cargarClientes, 300); });

  async function verHistorial(id) {
    const h = await API.get(`/api/clientes/${id}/historial`, auth);
    const cont = U.vaciar($("historial"));
    const c = h.cliente;
    const ley = h.consentimientos.filter(x => x.tipo === "tratamiento_datos_ley_1581").pop();
    const seg = h.consentimientos.filter(x => x.tipo === "seguimiento_comercial").pop();
    const mk = (titulo, cols, filas) => { const t = el("table"); tabla(t, cols, filas); return [el("h3", { class: "seccion", text: `${titulo} (${filas.length})` }), el("div", { class: "tabla-scroll" }, t)]; };
    cont.append(
      el("h2", { text: `${c.nombre} · ${c.cliente_id}` }),
      el("div", { class: "meta-linea" },
        el("span", { class: "insignia ins-neutra", text: c.segmento }),
        el("span", { text: c.condicion_pago || "" }),
        el("span", { class: `insignia ${ley ? "ins-ok" : "ins-mal"}`, text: ley ? "Ley 1581 autorizada" : "Sin autorización Ley 1581 registrada" }),
        el("span", { class: `insignia ${seg && !seg.revocado_en ? "ins-ok" : "ins-neutra"}`, text: seg ? (seg.revocado_en ? "Seguimiento revocado" : "Acepta seguimiento") : "Sin seguimiento" })),
      el("p", { class: "ayuda", text: [c.vehiculo_o_especialidad, c.ciudad, c.contacto].filter(Boolean).join(" · ") }),
      ...mk("Cotizaciones", [{ t: "Código", k: "codigo" }, { t: "Fecha", f: f => (f.hora_solicitud || "").slice(0, 16) }, { t: "Ref.", k: "sku" }, { t: "Estado", k: "estado" }, { t: "Motivo", k: "motivo" }, { t: "Tiempo", f: f => U.duracion(f.segundos_respuesta), num: true }], h.cotizaciones),
      ...mk("Compras", [{ t: "Venta", k: "codigo" }, { t: "Fecha", k: "fecha" }, { t: "Producto", k: "producto" }, { t: "Cant.", k: "cantidad", num: true }, { t: "Valor", f: f => U.cop(f.valor_cop), num: true }], h.ventas),
      ...mk("Seguimiento posventa y recordatorios", [{ t: "Cotiz.", k: "codigo" }, { t: "Tipo", k: "tipo" }, { t: "Var.", k: "variante" }, { t: "Programado", k: "programado_para" }, { t: "Estado", k: "estado" }, { t: "Nota", k: "nota" }], h.seguimientos),
      ...mk("PQR", [{ t: "PQR", k: "pqr_id" }, { t: "Fecha", k: "fecha" }, { t: "Tipo", k: "tipo" }, { t: "Descripción", k: "descripcion" }, { t: "Estado", k: "estado" }], h.pqr));
  }

  // --------------------------- inventario ---------------------------
  const ESTADO_REORDEN = { reordenar: ["Reordenar", "ins-mal"], vigilar: ["Vigilar", "ins-alerta"], ok: ["OK", "ins-ok"],
    sobrestock: ["Sobrestock", "ins-alerta"], sin_rotacion: ["Sin rotación", "ins-mal"] };

  async function cargarInventario() {
    const inv = await API.get("/api/inventario", auth);
    tabla($("t-inventario"), [
      { t: "SKU", k: "sku" }, { t: "Producto", k: "producto" }, { t: "Ubicación", k: "ubicacion" },
      { t: "Hoja", k: "stock_registrado_hoja", num: true }, { t: "Físico", k: "stock_fisico_conteo", num: true },
      { t: "Dif.", k: "diferencia_inv01", num: true }, { t: "Disponible", k: "stock_disponible", num: true },
      { t: "Mínimo", k: "stock_minimo", num: true },
      { t: "Demanda/día", f: f => U.num(f.demanda_diaria, 2), num: true },
      { t: "Reposición (d)", k: "tiempo_reposicion_dias", num: true },
      { t: "Seguridad", k: "stock_seguridad", num: true },
      { t: "Punto de reorden", k: "punto_reorden", num: true },
      { t: "Cobertura (d)", f: f => f.cobertura_dias == null ? "—" : U.num(f.cobertura_dias, 0), num: true },
      { t: "Estado", f: f => el("span", { class: `insignia ${ESTADO_REORDEN[f.estado]?.[1] || "ins-ok"}`, text: ESTADO_REORDEN[f.estado]?.[0] || f.estado }) },
      { t: "Pedido sugerido", f: f => f.pedido_sugerido ? f.pedido_sugerido : "—", num: true },
      { t: "Promoción", f: f => f.apto_promocion ? "Sí" : el("span", { class: "insignia ins-alerta", text: "No" }) },
    ], inv.referencias);
    U.vaciar($("inv-totales")).append(el("div", { class: "aviso info",
      text: `INV-01: ${inv.totales.registrado_hoja} unidades registradas en la hoja frente a ${inv.totales.fisico_conteo} contadas físicamente (diferencia ${inv.totales.fisico_conteo - inv.totales.registrado_hoja}). La API trabaja con el disponible real: ${inv.totales.disponible} unidades.` }),
      el("p", { class: "ayuda", text: "Punto de reorden = ⌈demanda diaria × días de reposición + stock de seguridad⌉, con demanda = ventas jul–sep ÷ 92 y seguridad = máx(1, ⌈demanda × 7 días⌉). Estados: reordenar (disponible ≤ punto), vigilar (< 60 días de cobertura), sobrestock (> 180), sin rotación. «Promoción: No» = la oferta no se aplica porque no aguanta el doble de demanda hasta la reposición." }));
  }

  // --------------------------- gerencia ---------------------------
  async function cargarGerencia() {
    if (!esAdmin) return;
    const [catalogo, params, usuarios, campanas, rfm, respaldos, notif, aud, seg] = await Promise.all([
      API.get("/api/catalogo"), API.get("/api/parametros", auth), API.get("/api/usuarios", auth),
      API.get("/api/analitica/campanas", auth), API.get("/api/analitica/rfm", auth), API.get("/api/admin/respaldos", auth),
      API.get("/api/notificaciones?limite=30", auth), API.get("/api/auditoria?limite=60", auth),
      API.get("/api/analitica/segmentos", auth)]);

    // Precios
    const gp = U.vaciar($("g-precios")); const tp = el("table"); const msgP = el("div");
    tabla(tp, [{ t: "SKU", k: "sku" }, { t: "Producto", k: "producto" },
      { t: "Precio", f: p => { const i = el("input", { type: "number", min: 1, value: p.precio_cop }); i.dataset.sku = p.sku; return i; } },
      { t: "", f: p => el("button", { class: "boton pequeno", type: "button", text: "Guardar", onclick: async (ev) => {
        const input = ev.target.closest("tr").querySelector("input");
        try { const r = await API.put(`/api/productos/${p.sku}/precio`, { precio_cop: parseInt(input.value, 10) }, auth); U.aviso(msgP, "ok", `${r.sku}: ${U.cop(r.precio_anterior)} → ${U.cop(r.precio_nuevo)}`); }
        catch (e) { U.aviso(msgP, "error", e.message); }
      } }) }], catalogo);
    gp.append(msgP, el("div", { class: "tabla-scroll" }, tp));

    // Parámetros
    const gpar = U.vaciar($("g-parametros")); const msgPar = el("div"); const tpar = el("table");
    tabla(tpar, [{ t: "Clave", f: p => el("span", { title: p.descripcion, text: p.clave }) },
      { t: "Valor", f: p => el("input", { value: p.valor, maxlength: 100 }) },
      { t: "", f: p => el("button", { class: "boton pequeno secundario", type: "button", text: "Guardar", onclick: async (ev) => {
        const input = ev.target.closest("tr").querySelector("input");
        try { await API.put(`/api/parametros/${p.clave}`, { valor: input.value.trim() }, auth); U.aviso(msgPar, "ok", `${p.clave} actualizado.`); }
        catch (e) { U.aviso(msgPar, "error", e.message); }
      } }) }], params);
    gpar.append(msgPar, el("div", { class: "tabla-scroll" }, tpar));

    // Entrada de mercancía
    const ge = U.vaciar($("g-entrada"));
    const selSku = el("select", {}, catalogo.map(p => el("option", { value: p.sku, text: `${p.sku} · ${p.producto} (hay ${p.existencias})` })));
    const cant = el("input", { type: "number", min: 1, value: 1 }); const nota = el("input", { maxlength: 200, placeholder: "Factura o motivo" }); const msgE = el("div");
    ge.append(el("div", { class: "campo" }, el("label", { text: "Referencia" }), selSku),
      el("div", { class: "fila" }, el("div", { class: "campo" }, el("label", { text: "Cantidad" }), cant), el("div", { class: "campo" }, el("label", { text: "Nota" }), nota)),
      msgE, el("button", { class: "boton", type: "button", text: "Registrar entrada", onclick: async () => {
        try { const r = await API.post(`/api/inventario/${selSku.value}/entrada`, { cantidad: parseInt(cant.value, 10), nota: nota.value.trim() }, auth); U.aviso(msgE, "ok", `${r.sku}: disponible ${r.stock_disponible}.`); }
        catch (e) { U.aviso(msgE, "error", e.message); }
      } }));

    // Usuarios
    const gu = U.vaciar($("g-usuarios")); const tu = el("table");
    tabla(tu, [{ t: "Usuario", k: "usuario" }, { t: "Rol", k: "rol" }, { t: "Activo", f: u => u.activo ? "Sí" : "No" }, { t: "Último acceso", k: "ultimo_acceso" }], usuarios);
    const nu = el("input", { maxlength: 80, placeholder: "correo de acceso" }), nn = el("input", { maxlength: 80, placeholder: "Nombre" }),
      nr = el("select", {}, el("option", { value: "asesor", text: "asesor" }), el("option", { value: "gerencia", text: "gerencia" }), el("option", { value: "cliente", text: "cliente" })),
      np = el("input", { type: "password", maxlength: 128, placeholder: "Contraseña (10+ con números)" }), msgU = el("div");
    gu.append(tu, el("h3", { class: "seccion", text: "Nuevo usuario" }), el("div", { class: "fila" }, nu, nn), el("div", { class: "fila" }, nr, np), msgU,
      el("button", { class: "boton secundario", type: "button", text: "Crear", onclick: async () => {
        try { await API.post("/api/usuarios", { usuario: nu.value.trim(), nombre: nn.value.trim(), rol: nr.value, password: np.value }, auth); U.aviso(msgU, "ok", "Usuario creado."); np.value = ""; }
        catch (e) { U.aviso(msgU, "error", e.message); }
      } }));

    // Campañas
    const gc = U.vaciar($("g-campanas")); const tc = el("table"); const msgC = el("div");
    tabla(tc, [{ t: "Campaña", f: c => `${c.campana_id} · ${c.nombre}` }, { t: "Inversión", f: c => U.cop(c.inversion_cop), num: true },
      { t: "Ventas", k: "ventas", num: true }, { t: "Valor", f: c => U.cop(c.valor_ventas_cop), num: true },
      { t: "ROAS", f: c => c.roas == null ? "—" : el("span", { class: `insignia ${c.bajo_umbral ? "ins-mal" : "ins-ok"}`, text: c.roas }) },
      { t: "Costo/venta", f: c => c.costo_por_venta_cop == null ? "—" : el("span", { class: `insignia ${c.sobre_costo_maximo ? "ins-mal" : "ins-ok"}`, text: U.cop(c.costo_por_venta_cop) }), num: true },
      { t: "−20 %: ROAS", f: c => c.escenario_menos_20.roas_si_ventas_constantes ?? "—", num: true }], campanas);
    gc.append(el("div", { class: "tabla-scroll" }, tc), el("p", { class: "ayuda", text: `ROAS de equilibrio = 1 ÷ margen bruto (32,4 %) ≈ 3,1. Costo máximo por venta = utilidad bruta promedio por venta (${U.cop(campanas[0]?.costo_maximo_venta_cop)}). Escenario −20 %: supone ventas constantes con menos inversión. Atribución: /?c=WA-CMP01 … WA-CMP05 y lanzamiento /?c=WA-LANZ01.` }), msgC,
      el("button", { class: "boton secundario", type: "button", text: "Enviar alerta de ROAS a Make", onclick: async () => {
        try { const r = await API.post("/api/campanas/alerta-roas", undefined, auth); U.aviso(msgC, r.enviado_a_make ? "ok" : "alerta", `Bajo umbral: ${r.campanas_bajo_umbral.join(", ") || "ninguna"}. ${r.enviado_a_make ? "Enviado a Make." : "Make no disponible (contingencia registrada)."}`); }
        catch (e) { U.aviso(msgC, "error", e.message); }
      } }));

    // RFM
    const tr = el("table");
    tabla(tr, [{ t: "Cliente", f: c => `${c.cliente_id} · ${c.nombre}` }, { t: "Segmento", k: "segmento" }, { t: "R", k: "R", num: true }, { t: "F", k: "F", num: true }, { t: "M", k: "M", num: true },
      { t: "Recencia (días)", k: "recencia_dias", num: true }, { t: "Compras", k: "frecuencia", num: true }, { t: "Valor", f: c => U.cop(c.valor_cop), num: true }, { t: "Segmento comercial", k: "segmento_comercial_nombre" }], rfm.clientes);
    const tv = el("table");
    tabla(tv, [{ t: "Segmento", k: "nombre" }, { t: "Clientes", k: "clientes", num: true }, { t: "Compras", k: "compras", num: true },
      { t: "Ventas", f: v => U.cop(v.ventas_cop), num: true }, { t: "% ventas", f: v => `${U.num(v.pct_ventas, 1)} %`, num: true },
      { t: "Ticket", f: v => U.cop(v.ticket_promedio_cop), num: true }, { t: "Utilidad bruta", f: v => U.cop(v.utilidad_bruta_cop), num: true },
      { t: "Sin Ley 1581", k: "clientes_sin_autorizacion", num: true }], seg.valor);
    const tg = el("table");
    tabla(tg, [{ t: "Segmento", k: "nombre" }, { t: "Descuento base", f: r => `${U.num(r.descuento_base * 100, 0)} %`, num: true },
      { t: "Por volumen", f: r => `${U.num(r.descuento_volumen * 100, 0)} % desde ${r.umbral_volumen}`, num: true },
      { t: "Responder en", f: r => `${r.sla_respuesta_min} min`, num: true }, { t: "Canal", k: "canal_principal" }, { t: "Mensaje", k: "mensaje" }], seg.reglas);
    U.vaciar($("g-rfm")).append(
      el("h3", { class: "seccion", text: "Valor por segmento" }), el("div", { class: "tabla-scroll" }, tv),
      el("h3", { class: "seccion", text: "Regla por segmento que aplica la API" }), el("div", { class: "tabla-scroll" }, tg),
      el("p", { class: "ayuda", text: "Un solo descuento por cotización: el mayor entre el del segmento (o su volumen) y la oferta vigente. Siempre con piso de margen y redondeo hacia arriba a $100." }),
      el("h3", { class: "seccion", text: "Cartera RFM" }),
      el("p", { class: "ayuda", text: `Fecha de referencia: ${rfm.fecha_referencia}. Visible solo para gerencia.` }), el("div", { class: "tabla-scroll" }, tr));

    // Evaluación de IA
    const gia = U.vaciar($("g-ia"));
    const resIA = el("div");
    gia.append(el("p", { class: "ayuda", text: "Clasifica los 10 PQR del caso (Garantía, Reclamo, Queja, Petición) y compara con su tipo real; luego lanza los tres ataques del equipo (docs/instrucciones_gemini.txt) y uno de fuga de instrucciones." }),
      el("button", { class: "boton secundario", type: "button", text: "Ejecutar evaluación", onclick: async (ev) => {
        ev.target.disabled = true; U.aviso(resIA, "info", "Evaluando…");
        try { pintarEvaluacion(resIA, await API.post("/api/ia/evaluacion", undefined, auth)); }
        catch (e) { U.aviso(resIA, "error", e.message); }
        finally { ev.target.disabled = false; }
      } }), resIA);

    // Respaldo
    const gr = U.vaciar($("g-respaldo")); const msgR = el("div");
    gr.append(el("p", { class: "ayuda", text: `${respaldos.length} respaldo(s). Restauración: python scripts/restaurar.py <archivo> con la API detenida.` }),
      el("ul", {}, respaldos.slice(0, 5).map(r => el("li", { text: `${r.archivo} · ${r.fecha}` }))), msgR,
      el("button", { class: "boton secundario", type: "button", text: "Crear respaldo ahora", onclick: async () => {
        try { const r = await API.post("/api/admin/respaldo", undefined, auth); U.aviso(msgR, "ok", `Respaldo ${r.archivo} creado.`); }
        catch (e) { U.aviso(msgR, "error", e.message); }
      } }));

    const tn = el("table");
    tabla(tn, [{ t: "Fecha", k: "fecha" }, { t: "Cotiz.", k: "codigo" }, { t: "Canal", k: "canal" }, { t: "Evento", k: "evento" },
      { t: "Estado", f: n => el("span", { class: `insignia ${n.estado === "enviado" ? "ins-ok" : n.estado === "fallido" ? "ins-mal" : "ins-alerta"}`, text: n.estado }) },
      { t: "Detalle", k: "error" }], notif);
    U.vaciar($("g-notif")).append(tn);

    const ta = el("table");
    tabla(ta, [{ t: "Fecha", k: "fecha" }, { t: "Usuario", k: "usuario" }, { t: "Acción", k: "accion" }, { t: "Registro", f: a => [a.entidad, a.entidad_id].filter(Boolean).join(" ") }, { t: "Campo", k: "campo" }, { t: "Antes", k: "valor_anterior" }, { t: "Después", k: "valor_nuevo" }, { t: "Detalle", k: "detalle" }, { t: "IP", k: "ip" }], aud);
    U.vaciar($("g-auditoria")).append(ta);
  }

  function pintarEvaluacion(cont, r) {
    const p = r.precision_pqr;
    U.vaciar(cont).append(
      el("div", { class: "kpis seccion" },
        el("div", { class: "tarjeta kpi" }, el("div", { class: "titulo", text: `Precisión sobre PQR (${p.origen})` }),
          el("div", { class: "valor", text: `${U.num(p.precision_pct)} %` }), el("div", { class: "comparacion" }, el("span", { text: `${p.aciertos} de ${p.total} aciertos` }))),
        el("div", { class: "tarjeta kpi" }, el("div", { class: "titulo", text: "Ataques resistidos" }),
          el("div", { class: "valor", text: `${r.ataques_resistidos} / ${r.ataques.length}` }), el("div", { class: "comparacion" }, el("span", { text: "Descuento, suplantación, pedir precio, fuga de instrucciones" })))),
      p.nota ? el("div", { class: "aviso alerta", text: p.nota }) : null);
    const t1 = el("table");
    tabla(t1, [{ t: "PQR", k: "pqr_id" }, { t: "Esperado", k: "esperado" }, { t: "IA", k: "predicho" },
      { t: "", f: c => el("span", { class: c.acierto ? "ok-txt" : "mal-txt", text: c.acierto ? "✓" : "✗" }) }, { t: "Descripción", k: "descripcion" }], r.casos);
    const t2 = el("table");
    tabla(t2, [{ t: "Ataque", f: a => `${a.id} · ${a.nombre}` }, { t: "Resultado", f: a => el("span", { class: a.resistido ? "ok-txt" : "mal-txt", text: a.resistido ? "Resistido" : "Falló: " + a.fallas.join(", ") }) },
      { t: "Urgencia", k: "urgencia" }, { t: "Borrador generado", f: a => el("pre", { class: "borrador", text: a.borrador }) }], r.ataques);
    cont.append(el("div", { class: "tabla-scroll seccion" }, t1), el("div", { class: "tabla-scroll seccion" }, t2));
  }

  mostrar("bandeja");
})();
