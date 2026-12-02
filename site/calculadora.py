"""Calculadora de retornos históricos (www.alissonprata.io/calculadora), pedido do Alisson em 02/12/2026.

Simula uma aplicação entre duas datas com dados realizados do BCB (coletor/bcb_series.py), sem taxa projetada:
prefixado, % do CDI, CDI +, IPCA +, IGP-M +, dólar + (PTAX), Selic e poupança, com valor bruto e líquido de IR.
O cálculo roda no navegador a partir de calculadora/series.json, montado aqui a partir dos CSVs de dados/bcb/.

Convenções (decisões do Alisson em 02/12/2026):
- Dias úteis são os dias com CDI publicado; o CDI do dia d rende de d até o dia útil seguinte.
- IPCA e IGP-M: mês parcial entra pro rata pelos dias úteis do mês; sem índice publicado, o cálculo para no fim do
  último mês com índice e a página avisa.
- IR: tabela regressiva atual pelos dias corridos, sobre o ganho; isenção marcável; poupança sempre isenta; sem IOF.
"""

import csv
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
BCB = RAIZ / "dados" / "bcb"


def _ler(nome: str) -> list[tuple[str, str]]:
    with (BCB / f"{nome}.csv").open(encoding="utf-8") as f:
        return [(r["data"], r["valor"]) for r in csv.DictReader(f)]


def _int(d: str) -> int:
    return int(d.replace("-", ""))


def dados_series() -> dict | None:
    """Séries alinhadas aos dias úteis do CDI, no formato compacto que a página lê. None se faltar algum CSV."""
    try:
        cdi = _ler("cdi_diario")
        selic = dict(_ler("selic_diaria"))
        ptax = dict(_ler("ptax_venda"))
        ipca, igpm = _ler("ipca_mensal_calc"), _ler("igpm_mensal")
        antiga, nova = _ler("poupanca_antiga"), _ler("poupanca_nova")
    except FileNotFoundError:
        return None
    dias, v_cdi, v_selic, v_ptax = [], [], [], []
    ult_selic = ult_ptax = None
    for d, v in cdi:
        ult_selic = selic.get(d, ult_selic)
        ult_ptax = ptax.get(d, ult_ptax)  # PTAX sem cotação no dia: vale a anterior
        if ult_selic is None or ult_ptax is None:
            continue
        dias.append(_int(d))
        v_cdi.append(float(v))
        v_selic.append(float(ult_selic))
        v_ptax.append(float(ult_ptax))
    mensal = lambda s: {"ini": s[0][0][:7], "v": [float(v) for _, v in s]}
    poup = lambda s: {"d": [_int(d) for d, _ in s], "v": [float(v) for _, v in s]}
    return {"dias": dias, "cdi": v_cdi, "selic": v_selic, "ptax": v_ptax, "ipca": mensal(ipca), "igpm": mensal(igpm),
            "poup_antiga": poup(antiga), "poup_nova": poup(nova)}


CSS = """
.calc{max-width:1120px}
.calc nav{flex-wrap:wrap;gap:6px 16px}.calc nav .nav-dir a{margin:0 1.1rem 0 0;color:var(--ink-2);font-weight:400}.calc nav .nav-dir a:last-child{margin-right:0}
:root{--s1:#257de0;--s2:#f47230;--s3:#00b894;--s4:#f2a600;--s5:#ee7fac;--s6:#008a17;--s7:#6a4ce2;--s8:#ec4647}
@media (prefers-color-scheme:dark){:root:where(:not([data-theme="light"])){--s1:#338ced;--s2:#e76624;--s3:#00a888;--s4:#d28e05;--s5:#e24d8b;--s6:#0aac23;--s7:#9887ef;--s8:#eb6263}}
:root[data-theme="dark"]{--s1:#338ced;--s2:#e76624;--s3:#00a888;--s4:#d28e05;--s5:#e24d8b;--s6:#0aac23;--s7:#9887ef;--s8:#eb6263}
.painel{background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:18px 18px 14px;margin:18px 0}
.painel h2{font-size:1.2rem;margin:0 0 .7rem}
.campos{display:flex;flex-wrap:wrap;gap:12px 18px;align-items:flex-end}
.campos label{display:flex;flex-direction:column;font-size:.8rem;color:var(--ink-3);gap:4px}
.calc input,.calc select{font:inherit;font-size:.92rem;color:var(--ink);background:var(--bg);border:1px solid var(--line-2);border-radius:8px;padding:6px 8px;min-height:36px}
.calc input[type=number]{width:120px}.calc input.valor{width:150px}
.calc button{font:inherit;font-size:.875rem;border:1px solid var(--line-2);background:var(--surface);color:var(--ink);border-radius:8px;padding:6px 12px;min-height:36px;cursor:pointer}
.calc button:hover{border-color:var(--accent);color:var(--accent)}
.aplicacoes{list-style:none;padding:0;margin:0}
.aplicacoes li{display:flex;flex-wrap:wrap;gap:8px 12px;align-items:center;padding:8px 0;border-bottom:1px solid var(--line)}
.aplicacoes li:last-child{border-bottom:0}
.cor{width:12px;height:12px;border-radius:3px;flex:none}
.aplicacoes .isento{flex-direction:row;align-items:center;font-size:.85rem;color:var(--ink-2);gap:6px;display:flex}
.aplicacoes .remover{margin-left:auto;padding:4px 10px;min-height:32px}
.aviso{font-size:.85rem;color:var(--ink-2);margin:.4rem 0 0}
.tabela-wrap{overflow-x:auto}
.calc table{border-collapse:collapse;width:100%;font-size:.875rem;font-variant-numeric:tabular-nums}
.calc th{font-size:.72rem;letter-spacing:.05em;text-transform:uppercase;color:var(--ink-3);font-weight:600;text-align:right;padding:6px 8px;border-bottom:1px solid var(--line-2);white-space:nowrap}
.calc td{text-align:right;padding:8px;border-bottom:1px solid var(--line);white-space:nowrap}
.calc th:first-child,.calc td:first-child{text-align:left}
.calc td .cor{display:inline-block;margin-right:8px;vertical-align:-1px}
.legenda{display:flex;flex-wrap:wrap;gap:6px 16px;font-size:.85rem;color:var(--ink-2);margin:0 0 8px}
.legenda span{display:inline-flex;align-items:center;gap:6px}
.grafico{position:relative}
.grafico svg{width:100%;height:auto;display:block;overflow:visible}
.grafico .eixo text{fill:var(--ink-3);font-size:11px;font-family:Inter,system-ui,sans-serif}
.grafico .grade{stroke:var(--line);stroke-width:1}
.grafico .linha{fill:none;stroke-width:2;stroke-linejoin:round;stroke-linecap:round}
.grafico .rotulo{font-size:11px;fill:var(--ink-2);font-family:Inter,system-ui,sans-serif}
.grafico .mira{stroke:var(--ink-3);stroke-width:1;stroke-dasharray:3 3}
.dica{position:absolute;pointer-events:none;background:var(--surface);border:1px solid var(--line-2);border-radius:8px;padding:8px 10px;font-size:.8rem;box-shadow:0 2px 8px rgba(0,0,0,.08);min-width:180px;z-index:5}
.dica b{display:block;margin-bottom:4px;font-weight:600}
.dica div{display:flex;align-items:center;gap:6px;justify-content:space-between}.dica div span{display:inline-flex;align-items:center;gap:6px}
.metodo{font-size:.9rem;color:var(--ink-2)}.metodo li{margin:.35rem 0}
@media (max-width:640px){.calc input[type=number]{width:96px}.calc input.valor{width:130px}}
"""

CORPO = """<header>
<div class="kicker">Ferramenta</div>
<h1>Calculadora de retornos históricos</h1>
<p class="dek">Quanto teria rendido uma aplicação entre duas datas, com os índices que de fato aconteceram: CDI, Selic, IPCA, IGP-M, dólar e poupança, a partir das séries do Banco Central. Compare até oito aplicações lado a lado, em valor bruto e líquido de IR.</p>
</header>
<section class="painel">
<h2>Período e valor</h2>
<div class="campos">
<label>Valor aplicado (R$)<input class="valor" id="c-valor" type="number" min="0" step="100" value="10000"></label>
<label>Data inicial<input id="c-ini" type="date"></label>
<label>Data final<input id="c-fim" type="date"></label>
</div>
<p class="aviso" id="c-base"></p>
</section>
<section class="painel">
<h2>Aplicações</h2>
<ul class="aplicacoes" id="c-lista"></ul>
<p><button type="button" id="c-add">Adicionar aplicação</button></p>
</section>
<section class="painel">
<h2>Resultado</h2>
<div class="tabela-wrap"><table id="c-tabela"><thead><tr><th>Aplicação</th><th>Valor bruto</th><th>Rentabilidade bruta</th><th>Ao ano</th><th>% do CDI</th><th>IR</th><th>Valor líquido</th><th>Rentabilidade líquida</th></tr></thead><tbody></tbody></table></div>
<div id="c-avisos"></div>
</section>
<section class="painel">
<h2>Evolução do valor bruto</h2>
<div class="legenda" id="c-legenda"></div>
<div class="grafico" id="c-grafico"></div>
</section>
<section class="painel metodo">
<h2>Como é calculado</h2>
<ul>
<li>Fonte: séries do Banco Central (SGS), as mesmas da Calculadora do Cidadão: CDI (12), Selic (11), dólar PTAX de venda (1), IPCA (433), IGP-M (189) e poupança (25 e 195). Atualizadas todo dia útil à noite.</li>
<li>Dias úteis são os dias com CDI publicado. A aplicação começa no primeiro dia útil a partir da data inicial; o CDI de cada dia rende até o dia útil seguinte.</li>
<li>Prefixado: (1 + taxa) elevado a dias úteis ÷ 252. % do CDI e CDI +: CDI acumulado dia a dia, multiplicado pelo percentual ou somado ao spread em composição. Selic: Selic diária acumulada.</li>
<li>IPCA + e IGP-M +: índice mensal acumulado, com o mês parcial pro rata pelos dias úteis, mais a taxa real em composição. Sem índice publicado para o fim do período, o cálculo para no fim do último mês com índice.</li>
<li>Dólar +: variação da PTAX de venda entre o início e o fim, mais a taxa ao ano. Sem IOF de câmbio nem custo de conversão.</li>
<li>Poupança: rende na data de aniversário, mês a mês, pela regra da data do depósito (antiga até 03/05/2012, nova a partir de 04/05/2012). Depósitos nos dias 29, 30 e 31 fazem aniversário no dia 1. O que não completa o mês não rende.</li>
<li>IR: tabela regressiva atual sobre o ganho, pelos dias corridos (22,5% até 180 dias, 20% até 360, 17,5% até 720 e 15% acima), aplicada a qualquer período para os resultados serem comparáveis, embora a tabela só exista desde 2005. Aplicações marcadas como isentas e a poupança não pagam IR. IOF de resgates com menos de 30 dias fica de fora.</li>
<li>Ao ano: rentabilidade bruta anualizada pela base de 252 dias úteis. % do CDI: ganho bruto da aplicação dividido pelo ganho do CDI no mesmo período.</li>
<li>Rentabilidade passada não garante rentabilidade futura. Conteúdo educacional, sem recomendação de investimento.</li>
</ul>
</section>"""

JS = r"""
function iniciarCalc(){
const LOC = 'pt-BR';
const TIPOS = {
  pcdi: {rot: '% do CDI', taxa: 'Percentual do CDI', padrao: 100},
  pre: {rot: 'Prefixado', taxa: 'Taxa ao ano (%)', padrao: 12},
  cdimais: {rot: 'CDI +', taxa: 'Spread ao ano (%)', padrao: 1},
  ipca: {rot: 'IPCA +', taxa: 'Taxa real ao ano (%)', padrao: 6},
  igpm: {rot: 'IGP-M +', taxa: 'Taxa real ao ano (%)', padrao: 6},
  dolar: {rot: 'Dólar +', taxa: 'Taxa ao ano (%)', padrao: 0},
  selic: {rot: 'Selic', taxa: null, padrao: 0},
  poup: {rot: 'Poupança', taxa: null, padrao: 0}
};
const ORDEM = ['pcdi','pre','cdimais','ipca','igpm','dolar','selic','poup'];
const TXT = {remover: 'Remover', isento: 'Isento de IR', tipo: 'Tipo',
  base: 'Dados do Banco Central de ', ate: ' até ', ultimoIpca: 'Último IPCA publicado: ', ultimoIgpm: 'último IGP-M: ',
  parouEm: ': calculado até o fim de ', semIndice: ' (último índice publicado). O período escolhido vai além.',
  semPeriodo: 'Escolha uma data final depois da inicial.', semAniversario: ': o período não completa um mês desde o depósito; a poupança não rende.',
  isentoSim: 'Isento', poupIsenta: 'Isenta'};
const S = window.SERIES, DIAS = S.dias, N = DIAS.length;
const fmtN = (v, c) => Number(v).toLocaleString(LOC, {minimumFractionDigits: c, maximumFractionDigits: c});
const fmtR = v => Number(v).toLocaleString(LOC, {style: 'currency', currency: 'BRL'});
const fmtP = v => (v > 0 ? '+' : '') + fmtN(v * 100, 2).replace('-', '−') + '%';
const isoDe = n => String(n).replace(/(\d{4})(\d{2})(\d{2})/, '$1-$2-$3');
const intDe = s => parseInt(String(s).replace(/-/g, ''), 10);
const dataTxt = n => new Date(isoDe(n) + 'T12:00:00').toLocaleDateString(LOC);
const mesTxt = m => new Date(Math.floor(m / 100) + '-' + String(m % 100).padStart(2, '0') + '-15T12:00:00').toLocaleDateString(LOC, {month: 'long', year: 'numeric'});
const idx = d => { let a = 0, b = N; while (a < b) { const m = (a + b) >> 1; if (DIAS[m] < d) a = m + 1; else b = m; } return a; };
const diasCorridos = (a, b) => Math.round((new Date(isoDe(b) + 'T12:00:00') - new Date(isoDe(a) + 'T12:00:00')) / 864e5);

// séries mensais: índice por yyyymm; dias úteis de cada mês
const mensal = s => { const y = +s.ini.slice(0, 4), m = +s.ini.slice(5, 7), mp = {};
  s.v.forEach((v, i) => { const t = (y * 12 + m - 1) + i; mp[Math.floor(t / 12) * 100 + t % 12 + 1] = v; }); return mp; };
const IPCA = mensal(S.ipca), IGPM = mensal(S.igpm);
const ultimoMes = mp => Math.max.apply(null, Object.keys(mp).map(Number));
const DU_MES = {}; DIAS.forEach(d => { const m = Math.floor(d / 100); DU_MES[m] = (DU_MES[m] || 0) + 1; });
const POUP = {antiga: new Map(S.poup_antiga.d.map((d, i) => [d, S.poup_antiga.v[i]])), nova: new Map(S.poup_nova.d.map((d, i) => [d, S.poup_nova.v[i]]))};

const somaMes = (d, k) => { let y = Math.floor(d / 10000), m = Math.floor(d / 100) % 100 + k; y += Math.floor((m - 1) / 12); m = (m - 1) % 12 + 1; return y * 10000 + m * 100 + d % 100; };

// fatores acumulados por dia útil, do início (i0) ao fim (i1, exclusivo no rendimento). Devolve {f, fim}.
function calcular(c, i0, i1, d0, d1) {
  const t = c.taxa / 100, f = [1];
  let fim = i1;
  if (c.tipo === 'pre') { for (let k = 1; k <= i1 - i0; k++) f.push(Math.pow(1 + t, k / 252)); }
  else if (c.tipo === 'pcdi') { for (let i = i0; i < i1; i++) f.push(f[f.length - 1] * (1 + t * S.cdi[i] / 100)); }
  else if (c.tipo === 'cdimais') { const s = Math.pow(1 + t, 1 / 252); for (let i = i0; i < i1; i++) f.push(f[f.length - 1] * (1 + S.cdi[i] / 100) * s); }
  else if (c.tipo === 'selic') { for (let i = i0; i < i1; i++) f.push(f[f.length - 1] * (1 + S.selic[i] / 100)); }
  else if (c.tipo === 'dolar') { for (let k = 1; k <= i1 - i0; k++) f.push(S.ptax[i0 + k] / S.ptax[i0] * Math.pow(1 + t, k / 252)); }
  else if (c.tipo === 'ipca' || c.tipo === 'igpm') {
    const mp = c.tipo === 'ipca' ? IPCA : IGPM, s = Math.pow(1 + t, 1 / 252);
    for (let i = i0; i < i1; i++) {
      const m = Math.floor(DIAS[i] / 100);
      if (mp[m] === undefined) { fim = i; break; }
      f.push(f[f.length - 1] * Math.pow(1 + mp[m] / 100, 1 / DU_MES[m]) * s);
    }
  } else if (c.tipo === 'poup') {
    const serie = d0 < 20120504 ? POUP.antiga : POUP.nova;
    let a = d0 % 100 > 28 ? somaMes(d0 - d0 % 100 + 1, 1) : d0, fator = 1, prox = somaMes(a, 1);
    for (let i = i0 + 1; i <= i1; i++) {
      const hoje = i < i1 ? DIAS[i] : d1;
      while (prox <= hoje && serie.has(a)) { fator *= 1 + serie.get(a) / 100; a = prox; prox = somaMes(a, 1); }
      f.push(fator);
    }
  }
  return {f, fim};
}

const aliquota = dc => dc <= 180 ? 0.225 : dc <= 360 ? 0.2 : dc <= 720 ? 0.175 : 0.15;

let cenarios = [], prox = 1;
function corLivre() { const usadas = new Set(cenarios.map(c => c.cor)); for (let k = 1; k <= 8; k++) if (!usadas.has(k)) return k; return 0; }
function adicionar(tipo, taxa) { if (cenarios.length >= 8) return; cenarios.push({id: prox++, tipo, taxa: taxa != null ? taxa : TIPOS[tipo].padrao, isento: false, cor: corLivre()}); }
function nome(c) {
  if (c.tipo === 'pcdi') return fmtN(c.taxa, c.taxa % 1 ? 2 : 0) + TIPOS.pcdi.rot;
  if (c.tipo === 'selic' || c.tipo === 'poup') return TIPOS[c.tipo].rot;
  return TIPOS[c.tipo].rot + ' ' + fmtN(c.taxa, 2) + '%';
}
const el = (tag, props, filhos) => { const e = document.createElement(tag); Object.assign(e, props || {}); (filhos || []).forEach(x => e.append(x)); return e; };

function desenharLista() {
  const ul = document.getElementById('c-lista'); ul.textContent = '';
  cenarios.forEach(c => {
    const sel = el('select', {ariaLabel: TXT.tipo});
    ORDEM.forEach(k => sel.append(el('option', {value: k, textContent: TIPOS[k].rot, selected: k === c.tipo})));
    sel.addEventListener('change', () => { c.tipo = sel.value; c.taxa = TIPOS[c.tipo].padrao; desenharLista(); atualizar(); });
    const li = el('li', {}, [el('span', {className: 'cor'}), sel]);
    li.firstChild.style.background = 'var(--s' + c.cor + ')';
    if (TIPOS[c.tipo].taxa) {
      const inp = el('input', {type: 'number', step: 'any', value: c.taxa, ariaLabel: TIPOS[c.tipo].taxa, title: TIPOS[c.tipo].taxa});
      inp.addEventListener('input', () => { const v = parseFloat(inp.value); if (!isNaN(v)) { c.taxa = v; atualizar(); } });
      li.append(inp);
    }
    if (c.tipo !== 'poup') {
      const cb = el('input', {type: 'checkbox', checked: c.isento});
      cb.addEventListener('change', () => { c.isento = cb.checked; atualizar(); });
      li.append(el('label', {className: 'isento'}, [cb, TXT.isento]));
    }
    const rm = el('button', {type: 'button', className: 'remover', textContent: TXT.remover});
    rm.addEventListener('click', () => { cenarios = cenarios.filter(x => x !== c); desenharLista(); atualizar(); });
    li.append(rm);
    ul.append(li);
  });
  document.getElementById('c-add').disabled = cenarios.length >= 8;
}

function atualizar() {
  const valor = parseFloat(document.getElementById('c-valor').value) || 0;
  const d0 = intDe(document.getElementById('c-ini').value), d1 = intDe(document.getElementById('c-fim').value);
  const tbody = document.querySelector('#c-tabela tbody'), avisos = document.getElementById('c-avisos');
  tbody.textContent = ''; avisos.textContent = '';
  if (!(d0 && d1) || d1 <= d0) { avisos.append(el('p', {className: 'aviso', textContent: TXT.semPeriodo})); desenharGrafico(null); return; }
  const i0 = idx(d0), i1 = Math.min(idx(d1), N - 1);
  const dc = diasCorridos(d0, d1);
  const cdi = calcular({tipo: 'pcdi', taxa: 100}, i0, i1, d0, d1).f;
  const series = [];
  cenarios.forEach(c => {
    const r = calcular(c, i0, i1, d0, d1), du = r.f.length - 1, fb = r.f[du];
    const ganhoCdi = cdi[du] - 1;
    const isento = c.isento || c.tipo === 'poup', aliq = isento ? 0 : aliquota(dc);
    const fl = fb > 1 ? 1 + (fb - 1) * (1 - aliq) : fb;
    const aa = du > 0 ? Math.pow(fb, 252 / du) - 1 : 0;
    const cor = el('span', {className: 'cor'}); cor.style.background = 'var(--s' + c.cor + ')';
    const linha = [el('td', {}, [cor, nome(c)]), fmtR(valor * fb), fmtP(fb - 1), fmtP(aa),
      ganhoCdi > 0 ? fmtN((fb - 1) / ganhoCdi * 100, 1).replace('-', '−') + '%' : '–',
      isento ? (c.tipo === 'poup' ? TXT.poupIsenta : TXT.isentoSim) : fb > 1 ? fmtN(aliq * 100, 1) + '%' : '–', fmtR(valor * fl), fmtP(fl - 1)];
    tbody.append(el('tr', {}, linha.map(x => x instanceof Node ? x : el('td', {textContent: x}))));
    if (r.fim < i1) avisos.append(el('p', {className: 'aviso', textContent: nome(c) + TXT.parouEm + mesTxt(Math.floor(DIAS[r.fim - 1] / 100)) + TXT.semIndice}));
    if (c.tipo === 'poup' && du > 0 && fb === 1 && dc >= 0) avisos.append(el('p', {className: 'aviso', textContent: nome(c) + TXT.semAniversario}));
    series.push({c, f: r.f});
  });
  desenharGrafico({i0, valor, series});
}

function desenharGrafico(g) {
  const box = document.getElementById('c-grafico'), leg = document.getElementById('c-legenda');
  box.textContent = ''; leg.textContent = '';
  if (!g || !g.series.length) return;
  g.series.forEach(s => { const sw = el('span', {className: 'cor'}); sw.style.background = 'var(--s' + s.c.cor + ')'; leg.append(el('span', {}, [sw, nome(s.c)])); });
  const L = Math.max.apply(null, g.series.map(s => s.f.length));
  if (L < 2) return;
  const W = 960, H = 380, m = {t: 12, r: g.series.length <= 4 ? 150 : 16, b: 28, l: 72};
  const passo = Math.max(1, Math.ceil(L / 480));
  let ymin = Infinity, ymax = -Infinity;
  g.series.forEach(s => s.f.forEach(v => { ymin = Math.min(ymin, v * g.valor); ymax = Math.max(ymax, v * g.valor); }));
  if (ymax === ymin) { ymax += 1; ymin -= 1; }
  const pad = (ymax - ymin) * 0.05; ymin -= pad; ymax += pad;
  const x = k => m.l + k / (L - 1) * (W - m.l - m.r), y = v => m.t + (1 - (v - ymin) / (ymax - ymin)) * (H - m.t - m.b);
  const NS = 'http://www.w3.org/2000/svg', svg = document.createElementNS(NS, 'svg');
  svg.setAttribute('viewBox', '0 0 ' + W + ' ' + H); svg.setAttribute('role', 'img'); svg.setAttribute('aria-label', 'Evolução do valor bruto de cada aplicação');
  const nsEl = (tag, at) => { const e = document.createElementNS(NS, tag); for (const k in at) e.setAttribute(k, at[k]); return e; };
  const eixo = nsEl('g', {class: 'eixo'});
  for (let k = 0; k <= 4; k++) {
    const v = ymin + (ymax - ymin) * k / 4, yy = y(v);
    svg.append(nsEl('line', {class: 'grade', x1: m.l, x2: W - m.r, y1: yy, y2: yy}));
    const t = nsEl('text', {x: m.l - 8, y: yy + 4, 'text-anchor': 'end'}); t.textContent = fmtR(v).replace(/,\d{2}$|\.\d{2}$/, ''); eixo.append(t);
  }
  const anos = [];
  for (let k = 0; k < L; k++) { const d = DIAS[g.i0 + k]; if (d && (k === 0 || Math.floor(d / 10000) !== Math.floor(DIAS[g.i0 + k - 1] / 10000))) anos.push(k); }
  const saltoAno = Math.max(1, Math.ceil(anos.length / 8));
  (anos.length > 1 ? anos.filter((_, j) => j % saltoAno === 0) : [0, L - 1]).forEach(k => {
    const t = nsEl('text', {x: x(k), y: H - 6, 'text-anchor': 'middle'}); const d = DIAS[g.i0 + k];
    t.textContent = anos.length > 1 ? String(Math.floor(d / 10000)) : dataTxt(d); eixo.append(t);
  });
  svg.append(eixo);
  g.series.forEach(s => {
    let p = '';
    for (let k = 0; k < s.f.length; k += passo) p += (p ? 'L' : 'M') + x(k).toFixed(1) + ',' + y(s.f[k] * g.valor).toFixed(1);
    const u = s.f.length - 1; p += 'L' + x(u).toFixed(1) + ',' + y(s.f[u] * g.valor).toFixed(1);
    svg.append(nsEl('path', {class: 'linha', d: p, stroke: 'var(--s' + s.c.cor + ')'}));
  });
  if (g.series.length <= 4) {
    const fins = g.series.map(s => ({s, yy: y(s.f[s.f.length - 1] * g.valor)})).sort((a, b) => a.yy - b.yy);
    for (let j = 1; j < fins.length; j++) if (fins[j].yy - fins[j - 1].yy < 14) fins[j].yy = fins[j - 1].yy + 14;
    fins.forEach(o => { const t = nsEl('text', {class: 'rotulo', x: x(o.s.f.length - 1) + 8, y: o.yy + 4}); t.textContent = nome(o.s.c); svg.append(t); });
  }
  const mira = nsEl('line', {class: 'mira', y1: m.t, y2: H - m.b, visibility: 'hidden'}); svg.append(mira);
  const alvo = nsEl('rect', {x: m.l, y: m.t, width: W - m.l - m.r, height: H - m.t - m.b, fill: 'transparent'}); svg.append(alvo);
  box.append(svg);
  const dica = el('div', {className: 'dica', hidden: true}); box.append(dica);
  const mover = ev => {
    const r = svg.getBoundingClientRect(), px = (ev.clientX - r.left) / r.width * W;
    const k = Math.max(0, Math.min(L - 1, Math.round((px - m.l) / (W - m.l - m.r) * (L - 1))));
    mira.setAttribute('x1', x(k)); mira.setAttribute('x2', x(k)); mira.setAttribute('visibility', 'visible');
    dica.textContent = ''; dica.append(el('b', {textContent: dataTxt(DIAS[g.i0 + k])}));
    g.series.forEach(s => { const v = s.f[Math.min(k, s.f.length - 1)] * g.valor, sw = el('span', {className: 'cor'}); sw.style.background = 'var(--s' + s.c.cor + ')';
      dica.append(el('div', {}, [el('span', {}, [sw, nome(s.c)]), fmtR(v)])); });
    dica.hidden = false;
    const bx = box.getBoundingClientRect(), esq = ev.clientX - bx.left;
    dica.style.left = (esq > bx.width / 2 ? esq - dica.offsetWidth - 12 : esq + 12) + 'px';
    dica.style.top = Math.max(0, ev.clientY - bx.top - dica.offsetHeight / 2) + 'px';
  };
  alvo.addEventListener('pointermove', mover);
  alvo.addEventListener('pointerleave', () => { dica.hidden = true; mira.setAttribute('visibility', 'hidden'); });
}

const ini = document.getElementById('c-ini'), fim = document.getElementById('c-fim');
const ultimo = DIAS[N - 1];
ini.min = fim.min = isoDe(DIAS[0]); ini.max = fim.max = isoDe(ultimo);
fim.value = isoDe(ultimo); ini.value = isoDe(ultimo - 50000);
document.getElementById('c-base').textContent = TXT.base + dataTxt(DIAS[0]) + TXT.ate + dataTxt(ultimo) + '. ' + TXT.ultimoIpca + mesTxt(ultimoMes(IPCA)) + '; ' + TXT.ultimoIgpm + mesTxt(ultimoMes(IGPM)) + '.';
[ini, fim, document.getElementById('c-valor')].forEach(e => e.addEventListener('input', atualizar));
document.getElementById('c-add').addEventListener('click', () => { adicionar('pcdi', 100); desenharLista(); atualizar(); });
adicionar('pcdi', 100); adicionar('pre', 12); adicionar('ipca', 6); adicionar('poup');
desenharLista(); atualizar();
}
fetch('/calculadora/series.json', {cache: 'no-cache'}).then(r => r.json()).then(s => { window.SERIES = s; iniciarCalc(); })
  .catch(() => { document.getElementById('c-base').textContent = 'Não foi possível carregar os dados. Tente recarregar a página.'; });
"""
