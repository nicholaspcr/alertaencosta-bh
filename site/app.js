const HORA_MS = 60 * 60 * 1000;

const FRASES_NIVEL = {
  habitual: "Parecido com a maioria das situações do histórico.",
  elevado: "Mais alto que em 3 de cada 4 situações do histórico.",
  "muito elevado": "Mais alto que em 19 de cada 20 situações do histórico.",
};

const porcentagem = (p) => `${Math.round(p * 100)}%`;

const dataHora = (iso) =>
  new Date(iso).toLocaleString("pt-BR", {
    timeZone: "America/Sao_Paulo",
    dateStyle: "short",
    timeStyle: "short",
  });

const semValor = (mm) => mm === null || mm === undefined;

function textoChuva(mm, horas) {
  if (semValor(mm)) {
    return "— (sem leitura completa no período)";
  }
  return mm === 0 ? `Não choveu nas últimas ${horas} horas` : `${mm.toLocaleString("pt-BR")} mm`;
}

const textoChuvaCurto = (mm) => (semValor(mm) ? "—" : `${mm.toLocaleString("pt-BR")} mm`);

function comIdadeConferida(regional, idadeMaximaHoras, agoraMs) {
  const ultima = regional.ultima_leitura ? Date.parse(regional.ultima_leitura) : NaN;
  const idadeHoras = (agoraMs - ultima) / HORA_MS;
  if (Number.isFinite(idadeHoras) && idadeHoras <= idadeMaximaHoras) {
    return regional;
  }
  const motivo = `a última leitura de chuva tem mais de ${idadeMaximaHoras} horas`;
  return {
    ...regional,
    estado: "dados_insuficientes",
    nivel: null,
    probabilidade: null,
    intervalo_95: null,
    chuva_24h_mm: null,
    chuva_72h_mm: null,
    motivos: regional.motivos.includes(motivo) ? regional.motivos : [...regional.motivos, motivo],
  };
}

const textoVistorias = (r) =>
  semValor(r.chuva_72h_mm) ? "—" : `${r.vistorias_na_faixa} (chuva de ${r.faixa_72h} em 72 horas)`;

const emCada100 = (p) => Math.min(100, Math.max(0, Math.round(p * 100)));

function frasePrincipal(r, baselineEmUso) {
  const n = emCada100(r.probabilidade);
  return baselineEmUso
    ? `Nesta época do ano, cerca de ${n} em cada 100 vistorias nesta regional deram risco alto ou muito alto.`
    : `Com chuva parecida, cerca de ${n} em cada 100 vistorias nesta regional deram risco alto ou muito alto.`;
}

function fraseMargem(r) {
  const [baixo, alto] = r.intervalo_95.map(emCada100);
  return `A conta tem margem: o valor provável fica entre ${baixo}% e ${alto}%.`;
}

const PALAVRAS_MINUSCULAS = new Set(["da", "das", "de", "do", "dos", "e"]);

function nomeRegional(chave) {
  return chave
    .toLocaleLowerCase("pt-BR")
    .split(" ")
    .map((palavra, i) =>
      i > 0 && PALAVRAS_MINUSCULAS.has(palavra)
        ? palavra
        : palavra.replace(/(^|-)(\p{L})/gu, (_, sep, letra) => sep + letra.toLocaleUpperCase("pt-BR")),
    )
    .join(" ");
}

const normalizar = (texto) =>
  texto
    .normalize("NFC")
    .normalize("NFD")
    .replace(/\p{M}/gu, "")
    .toLocaleLowerCase("pt-BR");

function posicaoDoTermo(nome, termo) {
  const alvo = normalizar(nome);
  if (alvo.startsWith(termo)) return { ordem: 0, inicio: 0 };
  const palavra = alvo.indexOf(` ${termo}`);
  if (palavra >= 0) return { ordem: 1, inicio: palavra + 1 };
  const meio = alvo.indexOf(termo);
  return meio >= 0 ? { ordem: 2, inicio: meio } : null;
}

function buscar(termoDigitado, bairros, regionais, limite = 8) {
  const termo = normalizar(termoDigitado.trim().replace(/\s+/g, " "));
  const opcoesRegionais = regionais.map((chave) => ({
    tipo: "regional",
    nome: `Regional ${nomeRegional(chave)}`,
    regionais: [chave],
  }));
  if (!termo) {
    return opcoesRegionais.map((o) => ({ ...o, inicio: 0, fim: 0 }));
  }
  const candidatos = [
    ...opcoesRegionais,
    ...bairros.map(([nome, regs]) => ({ tipo: "bairro", nome, regionais: regs })),
  ];
  const achados = [];
  for (const c of candidatos) {
    const pos = posicaoDoTermo(c.nome, termo);
    if (!pos) continue;
    achados.push({
      tipo: c.tipo,
      nome: c.nome,
      regionais: c.regionais,
      inicio: pos.inicio,
      fim: pos.inicio + termo.length,
      peso: (c.tipo === "regional" ? 0 : 10) + pos.ordem,
    });
  }
  achados.sort((a, b) => a.peso - b.peso || normalizar(a.nome).localeCompare(normalizar(b.nome), "pt-BR"));
  return achados.slice(0, limite).map(({ peso, ...resto }) => resto);
}

const textoRegionaisDoBairro = (regionais) =>
  regionais.length === 1
    ? `Regional ${nomeRegional(regionais[0])}`
    : `Entre as regionais ${regionais.slice(0, -1).map(nomeRegional).join(", ")} e ` +
      `${nomeRegional(regionais.at(-1))}`;

function tempoDesde(iso, agoraMs) {
  const minutos = Math.floor((agoraMs - Date.parse(iso)) / 60000);
  if (!Number.isFinite(minutos)) return "";
  if (minutos < 2) return "agora há pouco";
  if (minutos < 60) return `há ${minutos} minutos`;
  const horas = Math.floor(minutos / 60);
  if (horas < 48) return horas === 1 ? "há 1 hora" : `há ${horas} horas`;
  return `há ${Math.floor(horas / 24)} dias`;
}

function regionalInicial(hash, salva, regionais) {
  let pedida = "";
  try {
    pedida = decodeURIComponent((hash ?? "").replace(/^#/, "")).toUpperCase();
  } catch {
    pedida = "";
  }
  if (regionais.includes(pedida)) return pedida;
  return regionais.includes(salva) ? salva : null;
}

function textoCompartilhar(r, baselineEmUso) {
  const nome = `Regional ${nomeRegional(r.regional)}`;
  const corpo =
    r.estado === "calculado"
      ? frasePrincipal(r, baselineEmUso)
      : "Sem estimativa agora: dados insuficientes.";
  return `${nome}: ${corpo} Não é alerta oficial. Em emergência, ligue 199 (Defesa Civil).`;
}

const CHAVE_SALVA = "alertaencosta.regional";

const el = (id) => document.getElementById(id);

const estado = { dados: null, bairros: [], opcoes: [], ativa: -1, regional: null };

const salvar = (regional) => {
  try {
    localStorage.setItem(CHAVE_SALVA, regional);
  } catch {
  }
};

const lerSalva = () => {
  try {
    return localStorage.getItem(CHAVE_SALVA);
  } catch {
    return null;
  }
};

function mostrarMedidor(probabilidade) {
  const n = emCada100(probabilidade);
  el("valor").textContent = `${n}%`;
  el("barra-cheia").style.width = `${n}%`;
}

function mostrarMotivos(motivos) {
  const lista = el("motivos");
  lista.replaceChildren(
    ...motivos.map((m) => {
      const item = document.createElement("li");
      item.textContent = m;
      return item;
    }),
  );
  lista.hidden = motivos.length === 0;
}

function botaoRegional(chave, opcao) {
  const botao = document.createElement("button");
  botao.type = "button";
  botao.className = "link";
  botao.textContent = `ver ${nomeRegional(chave)}`;
  botao.addEventListener("click", () => mostrarRegional(chave, opcao));
  return botao;
}

function mostrarNotaBairro(opcao, chave) {
  const nota = el("nota-bairro");
  if (!opcao || opcao.tipo !== "bairro") {
    nota.hidden = true;
    return;
  }
  const onde = textoRegionaisDoBairro(opcao.regionais);
  const fica = opcao.regionais.length > 1 ? onde.replace(/^E/, "e") : `na ${onde}`;
  const outras = opcao.regionais.filter((r) => r !== chave);
  nota.replaceChildren(`${opcao.nome} fica ${fica}. A estimativa é da regional inteira, não do bairro.`);
  outras.forEach((r) => nota.append(" ", botaoRegional(r, opcao)));
  nota.hidden = false;
}

function mostrarRegional(chave, opcao = null) {
  const { dados } = estado;
  const bruto = dados.regionais.find((r) => r.regional === chave);
  if (!bruto) {
    el("resultado").hidden = true;
    return;
  }
  estado.regional = chave;
  const r = comIdadeConferida(bruto, dados.idade_maxima_horas, Date.now());
  const calculado = r.estado === "calculado";

  el("titulo-regional").textContent = `Regional ${nomeRegional(r.regional)}`;
  mostrarNotaBairro(opcao, chave);
  el("atualizado").textContent = `Estimativa atualizada ${tempoDesde(dados.gerado_em, Date.now())}.`;

  const nivel = el("nivel");
  nivel.hidden = calculado && dados.baseline_em_uso;
  nivel.className = `nivel ${calculado ? r.nivel.replace(" ", "-") : "insuficiente"}`;
  nivel.textContent = calculado ? `Nível de atenção: ${r.nivel}` : "Dados insuficientes";

  el("medidor").hidden = !calculado;
  if (calculado) {
    mostrarMedidor(r.probabilidade);
    el("explicacao").textContent = dados.baseline_em_uso
      ? frasePrincipal(r, true)
      : `${frasePrincipal(r, false)} ${FRASES_NIVEL[r.nivel]}`;
    el("margem").textContent = fraseMargem(r);
  } else {
    el("explicacao").textContent = "Não mostramos a estimativa agora, porque:";
    el("margem").textContent = "";
  }
  el("margem").hidden = !calculado;
  mostrarMotivos(calculado ? [] : r.motivos);
  el("nota-baseline").hidden = !(calculado && dados.baseline_em_uso);

  el("chuva24").textContent = textoChuva(r.chuva_24h_mm, 24);
  el("chuva72").textContent = textoChuva(r.chuva_72h_mm, 72);
  el("vistorias").textContent = textoVistorias(r);
  el("nota-chuva").textContent =
    `Chuva estimada por modelo meteorológico no ponto ${r.ponto_chuva}, ` +
    "não medida em pluviômetro. Em dias de chuva forte, costuma marcar menos que o pluviômetro. " +
    `Última leitura: ${r.ultima_leitura ? dataHora(r.ultima_leitura) : "—"}.`;
  el("retorno-compartilhar").textContent = "";
  el("resultado").hidden = false;

  salvar(chave);
  history.replaceState(null, "", `#${encodeURIComponent(chave)}`);
}

function itemSugestao(opcao, i) {
  const item = document.createElement("li");
  item.id = `sugestao-${i}`;
  item.setAttribute("role", "option");
  item.setAttribute("aria-selected", "false");
  const nome = document.createElement("span");
  nome.className = "sugestao-nome";
  if (opcao.fim > opcao.inicio) {
    const achado = document.createElement("strong");
    achado.textContent = opcao.nome.slice(opcao.inicio, opcao.fim);
    nome.append(opcao.nome.slice(0, opcao.inicio), achado, opcao.nome.slice(opcao.fim));
  } else {
    nome.textContent = opcao.nome;
  }
  item.append(nome);
  if (opcao.tipo === "bairro") {
    const onde = document.createElement("span");
    onde.className = "sugestao-onde";
    onde.textContent = textoRegionaisDoBairro(opcao.regionais);
    item.append(onde);
  }
  item.addEventListener("mousedown", (e) => e.preventDefault());
  item.addEventListener("click", () => escolher(opcao));
  return item;
}

function marcarAtiva(i) {
  const itens = el("sugestoes").children;
  estado.ativa = i;
  [...itens].forEach((item, j) => item.setAttribute("aria-selected", String(j === i)));
  const input = el("busca");
  if (i >= 0 && itens[i]) {
    input.setAttribute("aria-activedescendant", itens[i].id);
    itens[i].scrollIntoView({ block: "nearest" });
  } else {
    input.removeAttribute("aria-activedescendant");
  }
}

function abrirSugestoes() {
  const input = el("busca");
  const regionais = estado.dados.regionais.map((r) => r.regional).sort((a, b) => a.localeCompare(b, "pt-BR"));
  let opcoes = buscar(input.value, estado.bairros, regionais);
  const semResultado = el("sem-resultado");
  if (!opcoes.length) {
    semResultado.textContent = `Nenhum bairro encontrado com “${input.value.trim()}”. Escolha a regional na lista.`;
    semResultado.hidden = false;
    opcoes = buscar("", [], regionais);
  } else {
    semResultado.hidden = true;
  }
  estado.opcoes = opcoes;
  el("sugestoes").replaceChildren(...opcoes.map(itemSugestao));
  el("sugestoes").hidden = false;
  input.setAttribute("aria-expanded", "true");
  marcarAtiva(-1);
}

function fecharSugestoes() {
  el("sugestoes").hidden = true;
  el("sem-resultado").hidden = true;
  el("busca").setAttribute("aria-expanded", "false");
  marcarAtiva(-1);
}

function escolher(opcao) {
  const input = el("busca");
  input.value = opcao.nome;
  el("limpar").hidden = false;
  fecharSugestoes();
  mostrarRegional(opcao.regionais[0], opcao);
}

function prepararBusca() {
  const input = el("busca");
  const semResultado = document.createElement("p");
  semResultado.id = "sem-resultado";
  semResultado.className = "dica";
  semResultado.setAttribute("role", "status");
  semResultado.hidden = true;
  el("sugestoes").before(semResultado);

  input.addEventListener("input", () => {
    el("limpar").hidden = input.value === "";
    abrirSugestoes();
  });
  input.addEventListener("focus", () => {
    input.select();
    abrirSugestoes();
  });
  input.addEventListener("blur", fecharSugestoes);
  input.addEventListener("keydown", (e) => {
    const aberta = !el("sugestoes").hidden;
    const total = estado.opcoes.length;
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      if (!aberta) abrirSugestoes();
      const passo = e.key === "ArrowDown" ? 1 : -1;
      marcarAtiva((Math.max(estado.ativa, passo > 0 ? -1 : 0) + passo + total) % total);
    } else if (e.key === "Enter" && aberta && total) {
      e.preventDefault();
      escolher(estado.opcoes[Math.max(estado.ativa, 0)]);
    } else if (e.key === "Escape" && aberta) {
      e.preventDefault();
      fecharSugestoes();
    }
  });
  el("limpar").addEventListener("click", () => {
    input.value = "";
    el("limpar").hidden = true;
    input.focus();
  });
  input.placeholder = "Ex.: Taquaril, Serra, Barreiro";
  input.disabled = false;
}

function prepararCompartilhar() {
  const botao = el("compartilhar");
  if (!navigator.share && !navigator.clipboard) return;
  botao.hidden = false;
  botao.addEventListener("click", async () => {
    const bruto = estado.dados.regionais.find((r) => r.regional === estado.regional);
    const r = comIdadeConferida(bruto, estado.dados.idade_maxima_horas, Date.now());
    const texto = textoCompartilhar(r, estado.dados.baseline_em_uso);
    const url = `${location.origin}${location.pathname}#${encodeURIComponent(estado.regional)}`;
    const retorno = el("retorno-compartilhar");
    try {
      if (navigator.share) {
        await navigator.share({ title: "AlertaEncosta BH", text: texto, url });
      } else {
        await navigator.clipboard.writeText(`${texto} ${url}`);
        retorno.textContent = "Texto e link copiados. Cole na conversa para enviar.";
      }
    } catch (erro) {
      if (erro?.name !== "AbortError") {
        retorno.textContent = "Não deu para compartilhar daqui. Copie o endereço da página.";
      }
    }
  });
}

function mostrarProcedencia(dados) {
  el("procedencia").textContent =
    `Estimativa calculada em ${dataHora(dados.gerado_em)}. Modelo ${dados.versao_modelo}` +
    `${dados.baseline_em_uso ? " (referência sazonal)" : ""}; dados ${dados.versao_dados}. ` +
    `Fonte da chuva: ${dados.fonte_chuva}. Bairros: Portal de Dados Abertos da PBH.`;
  el("atribuicao").textContent = dados.atribuicao;
}

function celula(tag, texto) {
  const c = document.createElement(tag);
  c.textContent = texto;
  return c;
}

function mostrarComparacao(dados) {
  const agora = Date.now();
  const linhas = [...dados.regionais]
    .sort((a, b) => a.regional.localeCompare(b.regional, "pt-BR"))
    .map((r) => comIdadeConferida(r, dados.idade_maxima_horas, agora))
    .map((r) => {
      const nome = celula("th", nomeRegional(r.regional));
      nome.scope = "row";
      const valor = dados.baseline_em_uso ? porcentagem(r.probabilidade ?? 0) : r.nivel;
      const tr = document.createElement("tr");
      tr.replaceChildren(
        nome,
        celula("td", r.estado === "calculado" ? valor : "dados insuficientes"),
        celula("td", textoChuvaCurto(r.chuva_72h_mm)),
      );
      return tr;
    });
  el("coluna-comparacao").textContent = dados.baseline_em_uso ? "Probabilidade" : "Nível de atenção";
  el("linhas-comparacao").replaceChildren(...linhas);
  el("comparacao").hidden = false;
}

async function carregarBairros() {
  try {
    const resposta = await fetch("bairros.json");
    if (resposta.ok) estado.bairros = (await resposta.json()).bairros;
  } catch {
  }
}

async function iniciar() {
  try {
    const resposta = await (window.pedidoEstimativas ?? fetch("estimativas.json", { cache: "no-store" }));
    if (!resposta?.ok) {
      throw new Error("estimativas indisponíveis");
    }
    const dados = await resposta.json();
    estado.dados = dados;
    prepararBusca();
    prepararCompartilhar();
    mostrarComparacao(dados);
    mostrarProcedencia(dados);
    carregarBairros();

    const chaves = dados.regionais.map((r) => r.regional);
    const inicial = regionalInicial(location.hash, lerSalva(), chaves);
    if (inicial) {
      el("busca").value = `Regional ${nomeRegional(inicial)}`;
      el("limpar").hidden = false;
      mostrarRegional(inicial);
    }
  } catch {
    const erro = el("erro");
    erro.textContent =
      "Não foi possível carregar as estimativas agora. Os telefones acima continuam valendo.";
    erro.hidden = false;
    el("busca").placeholder = "Indisponível no momento";
  }
}

iniciar();
