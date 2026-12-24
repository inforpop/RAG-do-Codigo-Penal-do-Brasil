"use strict";
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];

// Cria elementos sempre com textContent: nada do PDF ou da pergunta vira HTML.
function el(tag, props = {}, ...filhos) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k === "classe") e.className = v;
    else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else e.setAttribute(k, v);
  }
  e.append(...filhos.filter(f => f !== null && f !== undefined && f !== ""));
  return e;
}
const num = (v, casas = 0) => v.toLocaleString("pt-BR", { minimumFractionDigits: casas, maximumFractionDigits: casas });
const link = (href, texto) => el("a", { href, target: "_blank", rel: "noopener" }, texto);

/* Abas */
const abas = $$("[role=tab]");
function abre(aba) {
  for (const a of abas) {
    const ativa = a === aba;
    a.setAttribute("aria-selected", ativa);
    a.tabIndex = ativa ? 0 : -1;
    $("#" + a.getAttribute("aria-controls")).hidden = !ativa;
  }
}
abas.forEach((a, i) => {
  a.addEventListener("click", () => abre(a));
  a.addEventListener("keydown", e => {
    if (e.key === "ArrowRight" || e.key === "ArrowLeft") { const b = abas[(i + 1) % 2]; abre(b); b.focus(); }
  });
});

/* Gráficos */
function barras(alvo, itens, formato) {
  const max = Math.max(...itens.map(i => i.valor), 1e-9);
  alvo.replaceChildren(...itens.map(i => {
    const b = el("i"); b.style.width = `calc((100% - 6rem) * ${i.valor / max})`;
    return el("div", { classe: "barra", title: `${i.nome}: ${formato(i.valor)}` }, el("span", {}, i.nome), el("span", { classe: "trilho" }, b, el("span", {}, formato(i.valor))));
  }));
}
const dados = JSON.parse($("#dados").textContent);
$$("[data-grafico]").forEach(d => barras(d, dados[d.dataset.grafico], v => `${num(v)} ${v === 1 ? d.dataset.unidade.slice(0, -1) : d.dataset.unidade}`));

function svg(tag, attrs, texto) {
  const e = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const k in attrs) e.setAttribute(k, attrs[k]);
  if (texto !== undefined) e.textContent = texto;
  return e;
}
function desenhaGrover(painel, r) {
  const caixa = $(".grover", painel);
  if (!caixa || !r.grover) return;
  const g = r.grover, n = g.curva.length - 1, X = i => 48 + i * 440 / n, Y = p => 170 - p * 140;
  const s = svg("svg", { viewBox: "0 0 520 215", class: "curva", role: "img", "aria-label": `Chance de medir os artigos certos: ${num(g.curva[0] * 100, 1)}% no início e ${num(g.curva[n] * 100, 1)}% após ${n} iterações` });
  for (const p of [0, .5, 1]) s.append(svg("line", { x1: 48, x2: 500, y1: Y(p), y2: Y(p), class: "g" }), svg("text", { x: 40, y: Y(p) + 4, "text-anchor": "end" }, num(p * 100) + "%"));
  s.append(svg("polyline", { class: "l", points: g.curva.map((p, i) => `${X(i)},${Y(p)}`).join(" ") }));
  g.curva.forEach((p, i) => {
    const c = svg("circle", { cx: X(i), cy: Y(p), r: 5 });
    c.append(svg("title", {}, `Iteração ${i}: ${num(p * 100, 1)}%`));
    s.append(c, svg("text", { x: X(i), y: 190, "text-anchor": "middle" }, i));
  });
  s.append(svg("text", { x: 268, y: 209, "text-anchor": "middle" }, "iterações"),
    svg("text", { x: X(0) + 8, y: Y(g.curva[0]) - 10, class: "v" }, num(g.curva[0] * 100, 1) + "%"),
    svg("text", { x: X(n) + 8, y: Y(g.curva[n]) - 10, "text-anchor": "end", class: "v" }, num(g.curva[n] * 100, 1) + "%"));
  const corpo = el("tbody", {}, ...g.medidas.map(m => el("tr", {}, el("td", {}, m.artigo ? "Art. " + m.artigo : "Outros"), el("td", {}, m.artigo ? `|${m.estado}⟩` : "–"), el("td", {}, `${num(m.vezes)} de 1.024`))));
  caixa.replaceChildren(el("p", { classe: "nota" }, `${g.qubits} qubits e ${n} iterações. Chance de medir um dos ${g.medidas.length - 1} artigos marcados pelo SWAP test:`), s,
    el("table", {}, el("thead", {}, el("tr", {}, el("th", {}, "Artigo"), el("th", {}, "Estado"), el("th", {}, "Medições"))), corpo));
  $(".medida", painel).textContent = `Nesta consulta, com ${r.swap.qubits} qubits, o auxiliar deu 0 em ${num(r.swap.zeros)} de ${num(r.swap.shots)} medições no artigo mais parecido.`;
}

/* Chamadas */
async function chama(url, opcoes) {
  let resp, corpo;
  try { resp = await fetch(url, opcoes); } catch { throw new Error("Sem conexão com o servidor. Tente de novo."); }
  try { corpo = await resp.json(); } catch { throw new Error("O servidor não respondeu como esperado. Tente de novo."); }
  if (!resp.ok) throw new Error(corpo.erro || "Não foi possível concluir.");
  return corpo;
}
const falha = e => el("p", { classe: "erro", role: "alert" }, "⚠️ " + e.message);

function fonte(a, i, modo, max) {
  const d = el("details", {}, el("summary", {}, `Art. ${a.rotulo}: ${a.assunto} `, el("small", {}, a.titulo)));
  if (a.ponto != null) {
    const b = el("i"); b.style.width = (100 * a.ponto / max) + "%";
    d.append(el("p", { classe: "nota" }, (modo === "quantica" ? "Semelhança medida: " + num(a.ponto, 2) : "Pontuação BM25: " + num(a.ponto, 1)), el("span", { classe: "medidor" }, b)));
  }
  d.append(el("p", {}, a.resumo || a.texto_oficial));
  if (a.pena) d.append(el("p", {}, el("b", {}, "Pena: "), a.pena));
  if (a.texto_oficial && a.resumo) d.append(el("p", {}, el("b", {}, "Texto oficial: "), a.texto_oficial));
  d.append(el("p", { classe: "nota" }, a.lei ? "Redação: " + a.lei + ". " : "", link(a.url, "Ver no Planalto")));
  return d;
}

/* Consulta */
async function consulta(painel, pergunta) {
  const modo = painel.dataset.modo, saida = $(".saida-consulta", painel), botao = $(".consulta .principal", painel);
  $("[name=pergunta]", painel).value = pergunta;
  botao.disabled = true;
  try {
    const r = await chama("/api/consulta", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ pergunta, modo }) });
    const caixa = el("div", { classe: "resposta" });
    if (r.encontrou && r.confianca === "baixa") caixa.append(el("p", { classe: "nota" }, "⚠️ Só parte da pergunta aparece na base. Confira se o artigo é mesmo o que você procura."));
    caixa.append(el("p", {}, r.resposta));
    if (r.por_ia) caixa.append(el("p", { classe: "nota" }, "Texto redigido por IA a partir dos artigos abaixo."));
    if (r.itens.length) {
      const max = Math.max(...r.itens.map(a => a.ponto || 0), 1e-9);
      caixa.append(el("h3", {}, "📖 Artigos recuperados"), ...r.itens.map((a, i) => fonte(a, i, modo, max)));
      const outra = modo === "classica" ? "quantica" : "classica";
      caixa.append(el("p", { classe: "nota" }, `Busca feita em ${num(r.ms, 1)} ms. `),
        el("button", { type: "button", classe: "outra", onclick: () => { abre($("#aba-" + outra)); consulta($("#painel-" + outra), pergunta); } }, `Repetir na Computação ${outra === "quantica" ? "Quântica ⚛️" : "Clássica 🖥️"}`));
    }
    saida.replaceChildren(caixa);
    desenhaGrover(painel, r);
  } catch (e) { saida.replaceChildren(falha(e)); } finally { botao.disabled = false; }
}

/* PDF */
const ICONES = { inconstitucional: "❌", atencao: "⚠️", constitucional: "✅", fora: "ℹ️" };
function achado(a) {
  return el("article", { classe: "achado" },
    el("h3", {}, `${a.icone} ${a.nome} `, el("span", { classe: "selo " + a.gravidade }, a.gravidade === "grave" ? "❌ Violação" : "⚠️ Atenção")),
    el("blockquote", {}, `Página ${a.pagina}: “${a.trecho}”`),
    el("p", {}, a.explicacao),
    el("p", { classe: "nota" }, el("b", {}, a.artigo + ". "), a.principio),
    a.stf ? el("p", { classe: "nota" }, "🔨 ", link(a.stf.url, a.stf.id), ": " + a.stf.resumo) : null);
}
async function analisa(painel, arquivo) {
  const modo = painel.dataset.modo, saida = $(".saida-pdf", painel), botao = $(".envio .principal", painel);
  if (!arquivo) { saida.replaceChildren(falha(new Error("Escolha um arquivo PDF primeiro."))); return; }
  $(".nome", painel).textContent = arquivo.name;
  botao.disabled = true; botao.textContent = "Analisando…";
  try {
    const corpo = new FormData();
    corpo.append("pdf", arquivo); corpo.append("modo", modo);
    const r = await chama("/api/pdf", { method: "POST", body: corpo });
    const caixa = el("div", {},
      el("div", { classe: "veredito v-" + r.veredito }, el("strong", {}, `${ICONES[r.veredito]} ${r.titulo}`), el("p", {}, r.motivo)),
      el("p", { classe: "nota" }, `${r.arquivo}: ${r.paginas} ${r.paginas === 1 ? "página" : "páginas"}, ${r.trechos} trechos lidos, ${r.penais} com termos penais. ` +
        (r.contexto.ente ? `Norma identificada como ${r.contexto.ente}. ` : "") + "Triagem automática: confirme com um advogado."));
    if (r.achados.length) caixa.append(...r.achados.map(achado));
    if (r.total_achados > r.achados.length) caixa.append(el("p", { classe: "nota" }, `Mostrando ${r.achados.length} de ${r.total_achados} ocorrências.`));
    if (r.mapa.length) {
      const g = el("div");
      barras(g, r.mapa, v => num(v, 2));
      caixa.append(el("div", { classe: "bloco" }, el("h3", {}, "🧭 Princípios mais próximos do assunto do PDF"), el("p", { classe: "nota" }, (modo === "quantica" ? "Semelhança pelo SWAP test simulado" : "Semelhança por cosseno") + ", de 0 a 1. Indica o assunto, não a violação."), g));
    }
    if (r.relacionados.length) caixa.append(el("div", { classe: "bloco" }, el("h3", {}, "📖 Artigos do Código Penal relacionados"), ...r.relacionados.map((a, i) => fonte(a, i, modo, 1))));
    caixa.append(el("button", { type: "button", classe: "outra imprimir", onclick: () => print() }, "🖨️ Imprimir ou salvar o resultado"));
    saida.replaceChildren(caixa);
  } catch (e) { saida.replaceChildren(falha(e)); } finally { botao.disabled = false; botao.textContent = "Analisar PDF"; }
}

$$(".painel").forEach(painel => {
  let escolhido = null;
  const campo = $("[name=pdf]", painel), solta = $(".solta", painel);
  const escolhe = f => { if (f) { escolhido = f; $(".nome", painel).textContent = f.name; } };
  $(".consulta", painel).addEventListener("submit", e => { e.preventDefault(); consulta(painel, $("[name=pergunta]", painel).value); });
  $$(".sugestoes button", painel).forEach(b => b.addEventListener("click", () => consulta(painel, b.textContent)));
  campo.addEventListener("change", () => escolhe(campo.files[0]));
  for (const t of ["dragover", "dragleave", "drop"]) solta.addEventListener(t, e => { e.preventDefault(); solta.classList.toggle("sobre", t === "dragover"); if (t === "drop") escolhe(e.dataTransfer.files[0]); });
  $(".envio", painel).addEventListener("submit", e => { e.preventDefault(); analisa(painel, escolhido); });
  $$("[data-ex]", painel).forEach(b => b.addEventListener("click", async () => {
    try {
      const r = await fetch("/exemplos/" + b.dataset.ex);
      if (!r.ok) throw new Error("O exemplo não foi encontrado.");
      escolhido = new File([await r.blob()], b.dataset.ex, { type: "application/pdf" });
      analisa(painel, escolhido);
    } catch (e) { $(".saida-pdf", painel).replaceChildren(falha(e)); }
  }));
});
