/* Tela local da prospeccao: conversa so' com o app.py desta maquina. */
const $ = (id) => document.getElementById(id);
let ESTADO = null;
let editando = null;

async function api(caminho, opcoes = {}) {
  const resposta = await fetch(caminho, {
    headers: { "Content-Type": "application/json" },
    ...opcoes,
    body: opcoes.body ? JSON.stringify(opcoes.body) : undefined,
  });
  const dados = await resposta.json().catch(() => ({}));
  if (!resposta.ok) throw new Error(dados.erro || "Algo deu errado.");
  return dados;
}

function avisar(texto, erro = false) {
  const caixa = $("aviso");
  caixa.textContent = texto;
  caixa.className = "aviso" + (erro ? " erro" : "");
  caixa.hidden = false;
  clearTimeout(avisar.t);
  avisar.t = setTimeout(() => (caixa.hidden = true), 3500);
}

function esc(texto) {
  return String(texto ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
}

/* ------------------------------ navegacao ------------------------------ */
function abrir(tela) {
  document.querySelectorAll("nav button").forEach((b) => b.classList.toggle("on", b.dataset.tela === tela));
  document.querySelectorAll("section.tela").forEach((s) => s.classList.toggle("on", s.dataset.tela === tela));
  if (tela === "resultados") carregarResultados();
}
document.querySelectorAll("nav button").forEach((b) => b.addEventListener("click", () => abrir(b.dataset.tela)));

function status(ok, texto) {
  $("status").className = "status " + (ok === null ? "" : ok ? "ok" : "erro");
  $("status-txt").textContent = texto;
}

/* ------------------------------ conexao ------------------------------ */
function mostrarPassos(resultado) {
  $("c-passos").innerHTML = (resultado.passos || [])
    .map((p) => `<li class="${p.ok ? "" : "erro"}">${esc(p.nome)}${p.detalhe ? ` <span>— ${esc(p.detalhe)}</span>` : ""}</li>`)
    .join("");
  status(resultado.ok, resultado.ok ? "Conectado" : "Conexão com problema");
}

$("c-salvar").addEventListener("click", async () => {
  const botao = $("c-salvar");
  botao.disabled = true;
  try {
    const resultado = await api("/api/config", {
      method: "POST",
      body: { url: $("c-url").value, chave: $("c-chave").value, google: $("c-google").value },
    });
    $("c-chave").value = "";
    $("c-google").value = "";
    mostrarGoogle(resultado.config);
    $("c-chave-ok").textContent = resultado.config.tem_chave ? `Chave guardada, termina em …${resultado.config.chave_final}` : "";
    mostrarPassos(resultado);
    if (resultado.ok) {
      avisar("Conectado ao Odoo.");
      carregarVendedores();
    }
  } catch (erro) {
    $("c-passos").innerHTML = `<li class="erro">${esc(erro.message)}</li>`;
    status(false, "Conexão com problema");
  } finally {
    botao.disabled = false;
  }
});

function mostrarGoogle(c) {
  if (c.tem_google) $("c-google-ok").textContent = `Chave do Google guardada, termina em …${c.google_final}. Busca por localização ligada.`;
}

/* ------------------------------ perfis ------------------------------ */
function chips(caixa, opcoes, escolhidos) {
  $(caixa).innerHTML = Object.entries(opcoes)
    .map(([chave, nome]) => `<span class="chip ${escolhidos.includes(chave) ? "on" : ""}" data-chave="${chave}">${esc(nome)}</span>`)
    .join("");
  $(caixa).querySelectorAll(".chip").forEach((c) => c.addEventListener("click", () => c.classList.toggle("on")));
}
const lidos = (caixa) => [...$(caixa).querySelectorAll(".chip.on")].map((c) => c.dataset.chave);

function listarPerfis() {
  const perfis = ESTADO.perfis;
  $("p-lista").innerHTML = perfis.length
    ? perfis.map((p) => `
      <div class="perfil" data-id="${p.id}">
        <b>${esc(p.nome)}</b>
        <span>${esc(p.segmento)} · ${esc(p.cidade)}</span>
        <div class="meta">
          <span class="tag ${p.ativo ? "" : "off"}">${p.ativo ? "Ativo" : "Pausado"}</span>
          <span class="tag">${p.quantidade} por dia</span>
          ${p.vendedor_nome ? `<span class="tag">${esc(p.vendedor_nome)}</span>` : ""}
        </div>
      </div>`).join("")
    : `<div class="vazio">Nenhum perfil ainda. Clique em <b>Novo perfil</b> e diga o que buscar.</div>`;
  $("p-lista").querySelectorAll(".perfil").forEach((card) =>
    card.addEventListener("click", () => editar(perfis.find((p) => p.id === card.dataset.id))));
}

function editar(perfil) {
  editando = perfil || null;
  const p = perfil || { ativo: true, quantidade: 5, marcador: "IA-Prospecção", tipo: "opportunity",
    sinais: ["whatsapp", "sem_site"], trazer: ["telefone", "email", "site"], portes: ["micro", "pequena"] };
  $("p-titulo").textContent = perfil ? "Editar perfil" : "Novo perfil";
  $("p-ativo").checked = p.ativo !== false;
  $("p-nome").value = p.nome || "";
  $("p-cidade").value = p.cidade || "";
  $("p-segmento").value = p.segmento || "";
  $("p-oferta").value = p.oferta || "";
  $("p-ideal").value = p.cliente_ideal || "";
  $("p-sinais-extra").value = p.sinais_extra || "";
  $("p-quantidade").value = p.quantidade || 5;
  $("p-marcador").value = p.marcador || "";
  $("p-tipo").value = p.tipo || "opportunity";
  $("p-cnaes").value = p.cnaes || "";
  $("p-diferenciais").value = p.diferenciais || "";
  $("p-local").value = p.local || "";
  $("p-raio").value = p.raio_km || 15;
  $("p-termos").value = p.termos || "";
  $("p-exigir").checked = p.exigir_cnpj !== false;
  $("p-vendedor").value = p.vendedor_id || "";
  chips("p-sinais", ESTADO.opcoes.sinais, p.sinais || []);
  chips("p-trazer", ESTADO.opcoes.trazer, p.trazer || []);
  chips("p-portes", ESTADO.opcoes.portes, p.portes || []);
  $("p-apagar").hidden = !perfil;
  $("p-form").hidden = false;
  $("p-form").scrollIntoView({ behavior: "smooth", block: "start" });
}

$("p-novo").addEventListener("click", () => editar(null));
$("p-cancelar").addEventListener("click", () => ($("p-form").hidden = true));

$("p-salvar").addEventListener("click", async () => {
  const vendedor = $("p-vendedor");
  const perfil = {
    id: editando?.id, ativo: $("p-ativo").checked, nome: $("p-nome").value.trim(),
    cidade: $("p-cidade").value.trim(), segmento: $("p-segmento").value.trim(), oferta: $("p-oferta").value.trim(),
    cliente_ideal: $("p-ideal").value.trim(), sinais: lidos("p-sinais"), sinais_extra: $("p-sinais-extra").value.trim(),
    trazer: lidos("p-trazer"), portes: lidos("p-portes"), quantidade: Number($("p-quantidade").value) || 5,
    marcador: $("p-marcador").value.trim(), tipo: $("p-tipo").value,
    cnaes: $("p-cnaes").value.trim(), exigir_cnpj: $("p-exigir").checked,
    diferenciais: $("p-diferenciais").value.trim(),
    local: $("p-local").value.trim(), raio_km: Number($("p-raio").value) || 15, termos: $("p-termos").value.trim(),
    vendedor_id: vendedor.value ? Number(vendedor.value) : null,
    vendedor_nome: vendedor.value ? vendedor.selectedOptions[0].textContent : "",
  };
  if (!perfil.nome || !perfil.segmento || !perfil.cidade || !perfil.oferta) {
    return avisar("Preencha nome, cidade, segmento e o que você vende.", true);
  }
  await api("/api/perfis", { method: "POST", body: perfil });
  await recarregar();
  $("p-form").hidden = true;
  avisar("Perfil salvo.");
});

$("p-apagar").addEventListener("click", async () => {
  if (!editando || !confirm(`Apagar o perfil "${editando.nome}"? As oportunidades no Odoo continuam.`)) return;
  await api(`/api/perfis/${editando.id}`, { method: "DELETE" });
  await recarregar();
  $("p-form").hidden = true;
  avisar("Perfil apagado.");
});

async function carregarVendedores() {
  try {
    const lista = await api("/api/vendedores");
    const atual = $("p-vendedor").value;
    $("p-vendedor").innerHTML = `<option value="">Quem é dono da chave</option>` +
      lista.map((u) => `<option value="${u.id}">${esc(u.name)}</option>`).join("");
    $("p-vendedor").value = atual;
  } catch (erro) { /* sem conexao: fica so' a opcao padrao */ }
}

/* ------------------------------ agendar ------------------------------ */
$("a-copiar").addEventListener("click", async () => {
  await navigator.clipboard.writeText(ESTADO.rotina.prompt);
  avisar("Texto copiado. Cole nas instruções da tarefa.");
});

/* ------------------------------ resultados ------------------------------ */
const motivos = (e) => e.pulados.map((p) => `${p.empresa || "?"}: ${p.motivo}`).join("\n") || "Nenhuma pulada";
const estrelas = (n) => "★".repeat(Number(n) || 0) + "☆".repeat(3 - (Number(n) || 0));

async function carregarResultados() {
  $("r-recentes").innerHTML = `<div class="vazio">Carregando…</div>`;
  try {
    const { execucoes, recentes } = await api("/api/resultados");
    const hoje = new Date().toISOString().slice(0, 10);
    const deHoje = execucoes.filter((e) => e.quando.startsWith(hoje));
    const soma = (lista, campo) => lista.reduce((t, e) => t + (e[campo] || []).length, 0);
    $("r-kpis").innerHTML = `
      <div class="kpi"><span>Criadas hoje</span><b>${soma(deHoje, "criados")}</b></div>
      <div class="kpi"><span>Puladas hoje (repetidas ou reprovadas)</span><b>${soma(deHoje, "pulados")}</b></div>
      <div class="kpi"><span>Criadas no total</span><b>${soma(execucoes, "criados")}</b></div>`;
    $("r-recentes").innerHTML = recentes.length ? recentes.map((l) => `
      <div class="item"><div>${esc(l.name)} <span class="estrelas">${estrelas(l.priority)}</span>
        <small>${esc(l.city || "")}${l.contact_name ? " · " + esc(l.contact_name) : ""}${l.phone ? " · " + esc(l.phone) : ""} · ${esc(l.stage)}</small></div>
        <a href="${esc(l.link)}" target="_blank">Abrir no Odoo</a></div>`).join("")
      : `<div class="vazio">Nenhuma oportunidade da prospecção ainda.</div>`;
    $("r-execucoes").innerHTML = execucoes.length ? execucoes.map((e) => `
      <div class="item"><div>${esc(e.perfil)}<small>${new Date(e.quando).toLocaleString("pt-BR")}</small></div>
        <div>${e.erro ? `<span style="color:var(--erro)">${esc(e.erro)}</span>`
          : `${e.criados.length} criadas · <span title="${esc(motivos(e))}" class="dica-motivo">${e.pulados.length} puladas</span>`}</div></div>`).join("")
      : `<div class="vazio">A rotina ainda não rodou.</div>`;
  } catch (erro) {
    $("r-recentes").innerHTML = `<div class="vazio">${esc(erro.message)}</div>`;
  }
}
$("r-atualizar").addEventListener("click", carregarResultados);

/* ------------------------------ inicio ------------------------------ */
async function recarregar() {
  ESTADO = await api("/api/estado");
  listarPerfis();
  $("a-prompt").textContent = ESTADO.rotina.prompt;
}

(async function iniciar() {
  await recarregar();
  const c = ESTADO.config;
  $("c-url").value = c.url;
  $("c-chave-ok").textContent = c.tem_chave ? `Chave guardada, termina em …${c.chave_final}` : "";
  mostrarGoogle(c);
  if (c.url && c.tem_chave) {
    status(null, "Conferindo…");
    try {
      mostrarPassos(await api("/api/testar", { method: "POST", body: {} }));
      carregarVendedores();
    } catch (erro) {
      status(false, "Conexão com problema");
    }
    if (!ESTADO.perfis.length) abrir("perfis");
  }
})();
