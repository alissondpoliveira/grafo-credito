"""Simulador de carteiras (17/12/2026), parte 2 da página /calculadora; ver também site/calculadora.py.

Cada ativo da carteira tem o seu valor: renda fixa criada com os mesmos indexadores da calculadora, fundos (CVM), ações, FIIs
e ETFs (Yahoo Finance) e índices. Os dados de fundos, ações e índices ficam em /simulador/*.json (coletor/simulador_dados.py),
em séries mensais. O motor da calculadora (calcular, curvas de juros, IR) é reaproveitado: calculadora.py entrega as peças a
iniciarSim() quando a página carrega.
"""

CSS = """
.sim-li .ap-linha{flex-wrap:wrap}
.sim-li .ap-linha>*{min-width:0}
.sim-li select,.sim-li input[type=text],.sim-li input[type=number]{width:auto;flex:1 1 130px}
.sim-li .ap-valor{flex:1 1 120px}
.sim-li input.ap-num{flex:none;width:84px}
.sim-sel{font-size:.78rem;color:var(--ink-3);margin:6px 0 0}
.busca{position:relative;flex:1 1 100%}
.busca input{width:100%}
.busca-res{position:absolute;z-index:8;left:0;right:0;top:calc(100% + 4px);background:var(--surface);border:1px solid var(--line-2);border-radius:10px;max-height:280px;overflow:auto;box-shadow:0 6px 20px rgba(0,0,0,.14)}
.busca-res button{display:flex;flex-direction:column;gap:2px;width:100%;text-align:left;font:inherit;font-size:.84rem;color:var(--ink);background:transparent;border:0;border-bottom:1px solid var(--line);padding:8px 10px;cursor:pointer}
.busca-res button:last-child{border-bottom:0}
.busca-res button:hover,.busca-res button:focus{background:var(--surface-2);outline:none}
.busca-res small{color:var(--ink-3);font-size:.72rem}
.busca-res .vazio{padding:10px;font-size:.82rem;color:var(--ink-3)}
.sim-total{font-size:.85rem;color:var(--ink-2);margin:10px 0 0;font-variant-numeric:tabular-nums}
.sim-total b{color:var(--ink);font-weight:600}
.sim-opcoes{display:flex;align-items:center;gap:8px;font-size:.82rem;color:var(--ink-2);margin:0 0 10px}
.grafico .linha.ref{stroke:var(--ink-3);stroke-width:1.4;stroke-dasharray:2 4}
.grafico .linha.fina{stroke-width:1.4}
.grafico .linha.total{stroke:var(--ink);stroke-width:2.6}
.grafico .faixa-sim{fill:color-mix(in srgb,var(--accent) 14%,transparent);stroke:none}
.disclaimer{margin:14px 0 0;padding:12px 14px;border:1px solid var(--line-2);border-radius:10px;background:var(--surface-2);font-size:.82rem;color:var(--ink-2)}
.disclaimer h3{font-size:.86rem;margin:0 0 6px;color:var(--ink)}
.disclaimer ul{margin:0;padding-left:18px}
.disclaimer li{margin:4px 0}
.sim-vazio{font-size:.9rem;color:var(--ink-2);margin:0}
"""

CORPO = """<section class="parte" id="p-sim">
<div class="parte-cab"><h2 class="parte-tit"><span class="parte-num">2</span>Simulador de carteiras</h2>
<p class="parte-desc">Monte uma carteira com renda fixa, fundos, ações e índices, cada ativo com o seu valor, e veja como ela se comportou nos últimos anos e como pode se comportar daqui para frente.</p></div>
<div class="calc-grid">
<div class="calc-lado">
<section class="painel">
<h2>Período</h2>
<div class="grupo-chips"><span class="sub">Backtest: anos até hoje</span><div class="chips" id="s-periodos"></div></div>
<div class="grupo-chips" id="s-grupo-futuro"><span class="sub">Simulação: anos a partir de hoje</span><div class="chips" id="s-futuros"></div></div>
<div class="campo" id="s-cenario" hidden><span class="rotulo">Cenário da simulação</span><div class="chips" id="s-cenarios"></div></div>
<p class="aviso" id="s-intervalo"></p>
</section>
<section class="painel">
<h2>Ativos da carteira</h2>
<ul class="aplicacoes" id="s-lista"></ul>
<button type="button" class="adicionar" id="s-add">Adicionar ativo</button>
<p class="sim-total" id="s-total"></p>
</section>
</div>
<div class="calc-resultados">
<section class="resumo" id="s-resumo" aria-live="polite"></section>
<section class="painel" id="s-sec-graf">
<h2>Evolução do valor líquido da carteira</h2>
<label class="sim-opcoes"><input type="checkbox" id="s-por-ativo"> Mostrar cada ativo</label>
<div class="legenda" id="s-legenda"></div>
<div class="grafico" id="s-grafico"></div>
<p class="aviso" id="s-nota-graf"></p>
<div class="disclaimer" id="s-disc" hidden>
<h3>Como são os cenários da simulação</h3>
<ul>
<li><b>Renda fixa:</b> a mesma nos três cenários, pela curva de juros da ANBIMA ou pelo Focus, conforme o cenário escolhido acima.</li>
<li><b>Cenário base:</b> renda variável (ações, FIIs, ETFs, índices e fundos que não são de renda fixa) rende o CDI projetado mais um prêmio de risco ao ano. O prêmio parte do excesso médio histórico do próprio ativo sobre o CDI nos últimos 10 anos (no máximo), limitado a −3% e +5% ao ano, e pode ser alterado em cada linha.</li>
<li><b>Cenários pessimista e otimista:</b> sorteamos 500 trajetórias combinando, mês a mês, os desvios que cada ativo teve em relação ao seu próprio prêmio médio no passado, mantendo a correlação entre eles. O pessimista é o percentil 10 do valor líquido da carteira e o otimista é o percentil 90: em 1 de cada 10 trajetórias parecidas com o passado o resultado foi pior que o pessimista, e em 1 de cada 10 foi melhor que o otimista.</li>
<li><b>Limites:</b> o pessimista não é o pior caso possível, porque crises que não aparecem na amostra histórica ficam de fora. Os cenários não são previsões, a rentabilidade passada não garante a futura, o IR é simplificado e isto não é recomendação de investimento.</li>
</ul>
</div>
</section>
<section class="painel" id="s-sec-tab">
<h2>Ativo por ativo</h2>
<div class="tabela-wrap"><table id="s-tab"><thead><tr><th>Ativo</th><th>Valor aplicado</th><th>Peso</th><th>Valor líquido hoje</th><th>Backtest ao ano (líquido)</th><th>Valor líquido projetado</th><th>Simulação ao ano (líquido)</th></tr></thead><tbody></tbody></table></div>
<div id="s-avisos"></div>
</section>
</div>
</div>
<details class="painel metodo">
<summary>Como o simulador calcula</summary>
<ul>
<li>Todo ativo começa com o valor que você informou, no primeiro mês-fim do backtest, e a carteira é a soma dos ativos. Os pontos do gráfico são fins de mês e o último é hoje. Se algum ativo só tem histórico a partir de uma data, o backtest começa nela, para todos terem o mesmo ponto de partida.</li>
<li>Renda fixa: o mesmo cálculo da Calculadora (CDI, Selic, IPCA, IGP-M, prefixado e poupança), com a curva de juros da ANBIMA ou o Focus na simulação.</li>
<li>Fundos: cotas dos dados abertos da CVM (informe diário dos fundos e informe mensal dos FIDCs), em retorno mensal; os FIDCs aparecem por série (sênior, mezanino, subordinada). O IR é o da tabela regressiva (ações: 15%) sobre o ganho, como se tudo fosse resgatado na data, sem come-cotas. Os dados dos FIDCs saem com um a dois meses de atraso. Na simulação, fundos de renda fixa e FIDCs rendem o CDI projetado vezes a média móvel dos últimos 12 meses do % do CDI do próprio fundo. Os demais (ações, multimercados, cambiais) seguem a regra das ações, abaixo.</li>
<li>Ações, FIIs, ETFs e índices: fechamento ajustado por dividendos e desdobramentos (Yahoo Finance), com os dividendos reinvestidos. Os índices vêm da B3, da ANBIMA e do Yahoo Finance: o Ibovespa é o índice de pontos, sem dividendos, enquanto IFIX, IDIV, IMA e S&amp;P 500 incluem os proventos. O S&amp;P 500 e o ouro estão convertidos em reais pela PTAX. Na simulação, o ativo rende o CDI projetado mais um prêmio de risco ao ano, que começa no excesso médio histórico sobre o CDI (limitado a −3% e +5%) e que você pode trocar. É uma hipótese, não uma previsão: ninguém sabe o retorno futuro da bolsa.</li>
<li>Faixa de incerteza: 500 trajetórias sorteadas dos meses do passado em que todos os ativos de renda variável existem, mantendo a correlação entre eles. O pessimista é o percentil 10 e o otimista é o percentil 90 do valor líquido da carteira; o cenário base é o central. A renda fixa entra com o cenário escolhido, sem faixa.</li>
<li>IR: valor líquido = aplicado + ganho × (1 − alíquota), pela alíquota do prazo desde o início (tabela regressiva) ou fixa, conforme o ativo. Não considera a isenção das vendas de ações até R$ 20 mil por mês, prejuízos compensáveis, IOF nem custos de corretagem.</li>
<li>Rentabilidade passada não garante rentabilidade futura. Conteúdo educacional, sem recomendação de investimento.</li>
</ul>
</details>
</section>
"""

JS = r"""
function iniciarSim(A) {
const {calcular, idx, T, N, HOJE, LIM, S, P, aliquota, diasCorridos, fmtN, fmtR, fmtP, dataTxt, el, somaMes, mesTxt} = A;
const TXT = {
  aplicado: 'Valor aplicado', ativo: 'Ativo', tipoAtivo: 'Tipo de ativo', remover: 'Remover',
  kRF: 'Renda fixa (criar)', kFundo: 'Fundo', kBolsa: 'Ação, FII ou ETF', kIndice: 'Índice',
  buscaFundo: 'Nome ou CNPJ do fundo', buscaBolsa: 'Código ou nome (PETR4, BOVA11...)', semResultado: 'Nada encontrado.', carregando: 'Carregando...',
  premio: 'Prêmio sobre o CDI na simulação (% ao ano)', irReg: 'IR: tabela regressiva', ir15: 'IR: 15% sobre o ganho', ir20: 'IR: 20% sobre o ganho', irIsento: 'Isento de IR',
  isento: 'Isento de IR', escolha: 'Escolha o ativo', indice: 'Índice',
  total: 'Total aplicado: ', soma: ' em ', ativosN: ' ativos',
  backtest: 'Backtest', simulacao: 'Simulação', hoje: 'Hoje', curva: 'Curva de mercado', focus: 'Focus',
  titAplicado: 'Total aplicado', titHoje: 'Valor líquido hoje', titProj: 'Valor líquido projetado', faixa: 'Pessimista a otimista: ',
  aoAno: ' ao ano', liquido: 'Valor líquido', bruto: 'Valor bruto', central: 'cenário base', pess: 'Pessimista', base: 'Base', otim: 'Otimista', legPess: 'Cenário pessimista (p10)', legOtim: 'Cenário otimista (p90)',
  legTotal: 'Carteira, cenário base (líquido)', legCdi: '100% do CDI (líquido, mesmo valor)', legFaixa: 'Faixa entre pessimista e otimista',
  semAtivos: 'Adicione ao menos um ativo com valor para ver a carteira.', semPeriodo: 'Escolha um período de backtest, de simulação ou os dois.',
  inicioTarde: 'O backtest começa em #: é quando começa o histórico de $.',
  parou: ': renda fixa calculada até o fim de ', fundoAte: ': dados até ', fundoMensal: ' (os informes dos fundos saem com atraso; o último valor foi mantido até hoje).',
  rhoFundo: ': na simulação rende o CDI × #% (média dos últimos 12 meses do fundo).',
  semFaixa: 'Sem histórico suficiente para a faixa de incerteza dos ativos de renda variável.',
  faixaIndep: 'A faixa trata os ativos de renda variável como independentes, porque não há 24 meses de histórico em comum.',
  nota: 'Valores líquidos de IR, com as simplificações descritas em "Como o simulador calcula". Linhas tracejadas: simulação nos três cenários.',
  falhaDados: 'Não foi possível carregar os dados. Tente recarregar a página.', add: 'Adicionar ativo', cdiRef: '100% do CDI'};
const MAX_LINHAS = 12, N_TRAJ = 500;
const ymDe = d => Math.floor(d / 100);
const somaYM = (m, k) => { const t = Math.floor(m / 100) * 12 + (m % 100 - 1) + k; return Math.floor(t / 12) * 100 + t % 12 + 1; };
const difYM = (a, b) => (Math.floor(b / 100) - Math.floor(a / 100)) * 12 + (b % 100 - a % 100);
const FIM_MES = new Map(); for (let i = 0; i < T.length; i++) FIM_MES.set(ymDe(T[i]), i);
const CDI_MES = new Map(); for (let i = 0; i < N; i++) CDI_MES.set(ymDe(T[i]), (CDI_MES.get(ymDe(T[i])) || 1) * (1 + S.cdi[i] / 100));
const HOJE_YM = ymDe(T[HOJE]);
const norm = s => String(s).normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();
const lerValor = s => { const v = parseFloat(String(s).replace(/[^\d,]/g, '').replace(',', '.')); return isNaN(v) ? 0 : v; };

const TIPOS_RF = ['pcdi', 'pre', 'cdimais', 'ipca', 'igpm', 'selic', 'poup'];
const KINDS = [['rf', TXT.kRF], ['fundo', TXT.kFundo], ['bolsa', TXT.kBolsa], ['indice', TXT.kIndice]];
const PER_BT = [1, 2, 3, 5, 10], PER_SIM = [0, 1, 2, 3, 5, 10];
let linhas = [], prox = 1, nbt = 5, nsim = 3, mostrarAtivos = false;

// ---------- dados sob demanda ----------
const cache = new Map();
const carregar = url => { if (!cache.has(url)) cache.set(url, fetch(url).then(r => { if (!r.ok) throw new Error(url); return r.json(); })); return cache.get(url); };
const idxFundos = () => carregar('/simulador/fundos_idx.json').then(j => { if (!j._n) { j._n = j.f.map(x => norm(x[1]) + ' ' + x[0].split(/[#|]/)[0]); } return j; });
const nivelFundo = s => { const v = [1]; s.r.forEach(x => v.push(v[v.length - 1] * (1 + x / 10000))); return {i: somaYM(s.i, -1), v}; };
const nivel = (s, ym) => s.v[Math.max(0, Math.min(s.v.length - 1, difYM(s.i, ym)))];
const ultimoYM = s => somaYM(s.i, s.v.length - 1);

function carregarSerie(l) {
  l.s = null; l.erro = false;
  let p;
  if (l.kind === 'fundo' && l.fundo) p = carregar('/simulador/fundos/' + l.fundo.key.slice(0, 2) + '.json').then(j => nivelFundo(j[l.fundo.key]));
  else if (l.kind === 'bolsa' && l.bolsa) p = carregar('/simulador/acoes.json').then(j => j.a[l.bolsa]);
  else if (l.kind === 'indice') p = carregar('/simulador/indices.json').then(j => j.x[l.indice]);
  else return;
  p.then(s => { if (!s) throw new Error(l.kind); l.s = s; if (l.kind === 'bolsa' && s.k === 'FII' && l.ir === '15') l.ir = '20'; if (l.premio == null) l.premio = premioPadrao(s); desenharLista(); recalcular(); })
    .catch(() => { l.erro = true; recalcular(); });
}

// ---------- estatística dos ativos ----------
function excessos(s) {  // excesso mensal sobre o CDI, mês a mês, dos últimos 120 meses completos
  const mapa = new Map(), fim = Math.min(ultimoYM(s), somaYM(HOJE_YM, -1));
  for (let m = Math.max(somaYM(s.i, 1), somaYM(fim, -119)); m <= fim; m = somaYM(m, 1)) {
    const a = nivel(s, somaYM(m, -1)), b = nivel(s, m), c = CDI_MES.get(m);
    if (a > 0 && b > 0 && c) mapa.set(m, (b / a) / c - 1);
  }
  return mapa;
}
function premioPadrao(s) {
  const e = excessos(s); if (e.size < 6) return 0;
  let prod = 1; e.forEach(x => { prod *= 1 + x; });
  return Math.max(-3, Math.min(5, (Math.pow(prod, 12 / e.size) - 1) * 100));
}
function rhoCdi(s) {  // % do CDI do fundo nos últimos 12 meses completos
  let a = 1, c = 1, n = 0;
  for (let m = somaYM(Math.min(ultimoYM(s), somaYM(HOJE_YM, -1)), -11); m <= Math.min(ultimoYM(s), somaYM(HOJE_YM, -1)); m = somaYM(m, 1)) {
    if (m <= s.i) continue; a *= nivel(s, m) / nivel(s, somaYM(m, -1)); c *= CDI_MES.get(m) || 1; n++;
  }
  const g = c - 1;
  return n >= 6 && g > 0 ? Math.max(0, Math.min(2.5, (a - 1) / g)) : null;
}
const ehRF = l => l.kind === 'fundo' && l.fundo && (l.fundo.t === 'FIDC' || /renda fixa/i.test(l.fundo.c || ''));

// ---------- IR ----------
const irAliq = (ir, dc) => ir === 'reg' ? aliquota(dc) : ir === 'isento' ? 0 : +ir / 100;
const irDe = l => l.kind === 'rf' ? (l.isento || l.tipo === 'poup' ? 'isento' : 'reg') : l.ir;
const liquido = (v, v0, ir, dc) => v > v0 ? v0 + (v - v0) * (1 - irAliq(ir, dc)) : v;

// ---------- simulação ----------
function rng(sem) { let a = sem >>> 0; return () => { a = (a + 0x6D2B79F5) >>> 0; let t = a; t = Math.imul(t ^ t >>> 15, t | 1); t ^= t + Math.imul(t ^ t >>> 7, t | 61); return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }

function simular() {
  const prontos = linhas.filter(l => l.valor > 0 && (l.kind === 'rf' || l.s));
  const avisos = [];
  if (!prontos.length) return {vazio: true, avisos};
  const temProj = nsim > 0 && !!P();
  const iHoje = HOJE;
  let ymIni = nbt > 0 ? somaYM(HOJE_YM, -12 * nbt) : HOJE_YM;
  prontos.forEach(l => { if (l.s && l.s.i > ymIni) { ymIni = l.s.i; avisos.push(TXT.inicioTarde.replace('#', mesTxt(ymIni)).replace('$', nomeLinha(l))); } });
  const comBt = nbt > 0 && ymIni < HOJE_YM;
  const i0 = comBt ? FIM_MES.get(ymIni) : iHoje;
  const iEnd = temProj ? Math.min(LIM, idx(somaMes(T[HOJE], 12 * nsim))) : iHoje;
  if (i0 >= iEnd && !comBt) return {vazio: true, avisos, semPeriodo: true};
  const gi = [];
  if (comBt) for (let m = ymIni; m < HOJE_YM; m = somaYM(m, 1)) gi.push(FIM_MES.get(m));
  gi.push(iHoje);
  if (iEnd > iHoje) { for (let m = HOJE_YM; ; m = somaYM(m, 1)) { const i = FIM_MES.get(m); if (i === undefined || i > iEnd) break; if (i > gi[gi.length - 1]) gi.push(i); }
    if (gi[gi.length - 1] < iEnd) gi.push(iEnd); }
  const kH = gi.indexOf(iHoje), K = gi.length;
  const dc = gi.map(i => diasCorridos(T[i0], T[i]));
  const cdiH = iEnd > iHoje ? calcular({tipo: 'pcdi', taxa: 100}, iHoje, iEnd, T[iHoje], T[iEnd]).f : [1];
  const cdiR = (k) => cdiH[gi[k] - iHoje] / cdiH[gi[k - 1] - iHoje];

  // 1) ativos determinísticos e de renda variável (central)
  const ativos = prontos.map(l => {
    const a = {l, V: [], ir: irDe(l), rv: false, nota: []};
    if (l.kind === 'rf') {
      const r = calcular({tipo: l.tipo, taxa: l.taxa}, i0, iEnd, T[i0], T[iEnd]), ult = r.f.length - 1;
      a.V = gi.map(i => l.valor * r.f[Math.min(i - i0, ult)]);
      if (r.fim < iEnd) a.nota.push(nomeLinha(l) + TXT.parou + mesTxt(ymDe(T[Math.max(r.fim - 1, i0)])) + '.');
      return a;
    }
    const s = l.s, base = nivel(s, comBt ? ymIni : HOJE_YM), rho = ehRF(l) ? rhoCdi(s) : null, erp = l.premio || 0;
    a.rv = !(ehRF(l) && rho != null);
    a.rho = rho; a.erp = erp;
    for (let k = 0; k < K; k++) {
      if (gi[k] <= iHoje) a.V.push(l.valor * nivel(s, gi[k] === iHoje ? HOJE_YM : ymDe(T[gi[k]])) / base);
      else a.V.push(a.V[k - 1] * (rho != null ? 1 + rho * (cdiR(k) - 1) : cdiR(k) * Math.pow(1 + erp / 100, (gi[k] - gi[k - 1]) / 252)));
    }
    if (l.kind === 'fundo' && ultimoYM(s) < somaYM(HOJE_YM, -1)) a.nota.push(nomeLinha(l) + TXT.fundoAte + mesTxt(ultimoYM(s)) + TXT.fundoMensal);
    if (ehRF(l) && rho != null && temProj) a.nota.push(nomeLinha(l) + TXT.rhoFundo.replace('#', fmtN(rho * 100, 0)));
    return a;
  });
  ativos.forEach(a => { a.N = a.V.map((v, k) => liquido(v, a.V[0], a.ir, dc[k])); });
  const sum = (arr, k) => arr.reduce((t, a) => t + a.N[k], 0), sumB = k => ativos.reduce((t, a) => t + a.V[k], 0);
  const total = ativos.reduce((t, a) => t + a.V[0], 0);
  const central = gi.map((_, k) => sum(ativos, k)), bruto = gi.map((_, k) => sumB(k));

  // 2) faixa de incerteza: trajetórias sorteadas dos excessos históricos mensais dos ativos de renda variável
  let faixa = null;
  const rvs = ativos.filter(a => a.rv);
  if (temProj && rvs.length && kH < K - 1) {
    const exc = rvs.map(a => excessos(a.l.s)), medias = exc.map(e => { let t = 0; e.forEach(x => { t += x; }); return e.size ? t / e.size : 0; });
    let pool = [...exc[0].keys()].filter(m => exc.every(e => e.has(m)));
    const conjunto = pool.length >= 24;
    const alguma = exc.some(e => e.size >= 12);
    if (!alguma) avisos.push(TXT.semFaixa);
    else {
      if (!conjunto && rvs.length > 1) avisos.push(TXT.faixaIndep);
      const fixo = new Array(K).fill(0); ativos.filter(a => !a.rv).forEach(a => a.N.forEach((v, k) => { fixo[k] += v; }));
      const alea = rng(20261217), saidas = Array.from({length: K}, () => new Float64Array(N_TRAJ));
      const listas = exc.map(e => [...e.keys()]);
      for (let p = 0; p < N_TRAJ; p++) {
        const V = rvs.map(a => a.V[kH]);
        for (let k = kH; k < K; k++) {
          const mes = conjunto ? pool[Math.floor(alea() * pool.length)] : null;
          let t = fixo[k];
          rvs.forEach((a, j) => {
            if (k > kH) {
              const du = gi[k] - gi[k - 1], m = conjunto ? mes : (listas[j].length >= 12 ? listas[j][Math.floor(alea() * listas[j].length)] : null);
              const dev = m != null ? exc[j].get(m) - medias[j] : 0;
              V[j] *= cdiR(k) * Math.pow(1 + a.erp / 100, du / 252) * Math.max(0.05, 1 + dev * du / 21);
            }
            t += liquido(V[j], a.V[0], a.ir, dc[k]);
          });
          saidas[k][p] = t;
        }
      }
      faixa = {lo: new Array(K).fill(null), hi: new Array(K).fill(null)};
      for (let k = kH; k < K; k++) { const o = Array.from(saidas[k]).sort((x, y) => x - y); faixa.lo[k] = o[Math.floor(0.1 * N_TRAJ)]; faixa.hi[k] = o[Math.floor(0.9 * N_TRAJ)]; }
    }
  }

  // 3) referência: 100% do CDI do mesmo valor total, líquido pela tabela regressiva
  const cdiTodo = calcular({tipo: 'pcdi', taxa: 100}, i0, iEnd, T[i0], T[iEnd]).f, ultC = cdiTodo.length - 1;
  const ref = gi.map((i, k) => liquido(total * cdiTodo[Math.min(i - i0, ultC)], total, 'reg', dc[k]));
  ativos.forEach(a => a.nota.forEach(n => avisos.push(n)));
  return {gi, kH, K, dc, ativos, central, bruto, total, faixa, ref, avisos, comBt, temProj, i0, iEnd};
}

// ---------- tela ----------
const nomeLinha = l => {
  if (l.kind === 'rf') { const t = A.TIPOS[l.tipo]; return l.tipo === 'pcdi' ? fmtN(l.taxa, l.taxa % 1 ? 2 : 0) + t.rot : l.tipo === 'selic' || l.tipo === 'poup' ? t.rot : t.rot + ' ' + fmtN(l.taxa, 2) + '%'; }
  if (l.kind === 'fundo') return l.fundo ? l.fundo.nome : TXT.kFundo;
  if (l.kind === 'bolsa') return l.bolsa && l.s ? l.bolsa + ' · ' + l.s.n : l.bolsa || TXT.kBolsa;
  return l.s ? l.s.n : TXT.kIndice;
};
const corDe = l => 'var(--s' + l.cor + ')';
function corLivre() { const u = new Set(linhas.map(l => l.cor)); for (let k = 1; k <= 8; k++) if (!u.has(k)) return k; return 1 + linhas.length % 8; }
function novaLinha(kind, extra) {
  if (linhas.length >= MAX_LINHAS) return;
  const l = Object.assign({id: prox++, kind, valor: 100000, cor: corLivre(), tipo: 'pcdi', taxa: 100, isento: false, ir: '15', premio: null, s: null}, extra || {});
  linhas.push(l); carregarSerie(l); return l;
}

function busca(l, tipo) {
  const wrap = el('div', {className: 'busca'});
  const inp = el('input', {type: 'text', autocomplete: 'off', placeholder: tipo === 'fundo' ? TXT.buscaFundo : TXT.buscaBolsa,
    value: tipo === 'fundo' ? (l.fundo ? l.fundo.nome : '') : (l.bolsa ? l.bolsa : ''), ariaLabel: tipo === 'fundo' ? TXT.buscaFundo : TXT.buscaBolsa});
  const res = el('div', {className: 'busca-res', hidden: true});
  const escolher = f => { res.hidden = true; if (tipo === 'fundo') { l.fundo = {key: f[0], nome: f[1], t: f[2], c: f[3]}; l.ir = /a[cç][oõ]es/i.test(f[3] || '') ? '15' : 'reg'; } else { l.bolsa = f; l.ir = '15'; }
    l.premio = null; carregarSerie(l); desenharLista(); recalcular(); };
  const mostrar = () => {
    const q = norm(inp.value).trim(); res.textContent = '';
    if (q.length < 2) { res.hidden = true; return; }
    res.hidden = false; res.append(el('div', {className: 'vazio', textContent: TXT.carregando}));
    const fonte = tipo === 'fundo' ? idxFundos() : carregar('/simulador/acoes.json');
    fonte.then(j => {
      if (norm(inp.value).trim() !== q) return;
      const tk = q.split(/\s+/), dig = q.replace(/\D/g, ''), lista = [];
      if (tipo === 'fundo') { for (let n = 0; n < j.f.length && lista.length < 12; n++) if (dig.length >= 4 && dig.length === q.replace(/[.\/-]/g, '').length ? j.f[n][0].split(/[#|]/)[0].includes(dig) : tk.every(t => j._n[n].includes(t))) lista.push(j.f[n]); }
      else { Object.keys(j.a).forEach(c => { if (lista.length < 12 && (norm(c).startsWith(q) || tk.every(t => norm(c + ' ' + j.a[c].n).includes(t)))) lista.push(c); }); }
      res.textContent = '';
      if (!lista.length) { res.append(el('div', {className: 'vazio', textContent: TXT.semResultado})); return; }
      lista.forEach(f => {
        const nome = tipo === 'fundo' ? f[1] : f, sub = tipo === 'fundo' ? f[0].split(/[#|]/)[0].replace(/(\d{2})(\d{3})(\d{3})(\d{4})(\d{2})/, '$1.$2.$3/$4-$5') + ' · ' + f[2] + (f[3] ? ' · ' + f[3] : '') : j.a[f].k + ' · ' + j.a[f].n;
        const b = el('button', {type: 'button'}, [el('span', {textContent: nome}), el('small', {textContent: sub})]);
        b.addEventListener('mousedown', e => { e.preventDefault(); escolher(f); }); b.addEventListener('click', () => escolher(f)); res.append(b);
      });
    }).catch(() => { res.textContent = ''; res.append(el('div', {className: 'vazio', textContent: TXT.falhaDados})); });
  };
  inp.addEventListener('input', mostrar); inp.addEventListener('focus', () => { inp.select(); if (norm(inp.value).trim().length >= 2) mostrar(); });
  inp.addEventListener('blur', () => setTimeout(() => { res.hidden = true; }, 150));
  wrap.append(inp, res); return wrap;
}

function selectIR(l, opcoes) {
  const rot = {reg: TXT.irReg, '15': TXT.ir15, '20': TXT.ir20, isento: TXT.irIsento};
  const s = el('select', {ariaLabel: 'IR'}); opcoes.forEach(o => s.append(el('option', {value: o, textContent: rot[o], selected: l.ir === o})));
  s.addEventListener('change', () => { l.ir = s.value; recalcular(); }); return s;
}

function desenharLista() {
  const ul = document.getElementById('s-lista'); ul.textContent = '';
  linhas.forEach(l => {
    const sel = el('select', {ariaLabel: TXT.tipoAtivo});
    KINDS.forEach(([k, r]) => sel.append(el('option', {value: k, textContent: r, selected: k === l.kind})));
    sel.addEventListener('change', () => { l.kind = sel.value; l.s = null; l.fundo = null; l.bolsa = null; l.indice = l.kind === 'indice' ? 'IBOV' : null; l.premio = null; l.ir = '15'; carregarSerie(l); desenharLista(); recalcular(); });
    const cor = el('span', {className: 'cor'}); cor.style.background = corDe(l);
    const rm = el('button', {type: 'button', className: 'remover', textContent: '×', ariaLabel: TXT.remover, title: TXT.remover});
    rm.addEventListener('click', () => { linhas = linhas.filter(x => x !== l); desenharLista(); recalcular(); });
    const li = el('li', {className: 'sim-li'}, [el('div', {className: 'ap-cab'}, [cor, sel, rm])]);
    const linha = el('div', {className: 'ap-linha'});
    const valor = el('input', {type: 'text', inputMode: 'numeric', className: 'ap-valor', value: fmtR(l.valor), ariaLabel: TXT.aplicado});
    valor.addEventListener('input', () => { l.valor = lerValor(valor.value); recalcular(); });
    valor.addEventListener('blur', () => { valor.value = fmtR(l.valor); });
    if (l.kind === 'rf') {
      const tp = el('select', {ariaLabel: TXT.ativo}); TIPOS_RF.forEach(k => tp.append(el('option', {value: k, textContent: A.TIPOS[k].rot, selected: k === l.tipo})));
      tp.addEventListener('change', () => { l.tipo = tp.value; l.taxa = A.TIPOS[l.tipo].padrao; desenharLista(); recalcular(); });
      linha.append(tp);
      if (A.TIPOS[l.tipo].taxa) { const inp = el('input', {type: 'number', step: 'any', value: l.taxa, ariaLabel: A.TIPOS[l.tipo].taxa, title: A.TIPOS[l.tipo].taxa});
        inp.addEventListener('input', () => { const v = parseFloat(inp.value); if (!isNaN(v)) { l.taxa = v; recalcular(); } }); linha.append(inp); }
      linha.append(valor);
      if (l.tipo !== 'poup') { const cb = el('input', {type: 'checkbox', checked: l.isento}); cb.addEventListener('change', () => { l.isento = cb.checked; recalcular(); }); linha.append(el('label', {className: 'isento'}, [cb, TXT.isento])); }
    } else if (l.kind === 'indice') {
      const ix = el('select', {ariaLabel: TXT.indice}); const meta = cache.get('/simulador/indices.json');
      if (!meta) carregar('/simulador/indices.json').then(() => desenharLista()).catch(() => {});
      else meta.then(j => { Object.keys(j.x).forEach(k => ix.append(el('option', {value: k, textContent: j.x[k].n, selected: k === l.indice}))); }).catch(() => {});
      ix.addEventListener('change', () => { l.indice = ix.value; l.premio = null; carregarSerie(l); recalcular(); });
      linha.append(ix, valor, selectIR(l, ['15', 'isento']));
    } else {
      linha.append(busca(l, l.kind), valor, selectIR(l, l.kind === 'fundo' ? ['reg', '15', 'isento'] : ['15', '20', 'isento']));
    }
    li.append(linha);
    const rv = l.s && (l.kind === 'bolsa' || l.kind === 'indice' || (l.kind === 'fundo' && !ehRF(l)));
    if (rv) { const inp = el('input', {type: 'number', step: '0.5', value: l.premio == null ? 0 : +l.premio.toFixed(1), ariaLabel: TXT.premio});
      inp.addEventListener('input', () => { const v = parseFloat(inp.value); if (!isNaN(v)) { l.premio = v; recalcular(); } });
      inp.className = 'ap-num'; li.append(el('div', {className: 'ap-linha'}, [inp, el('span', {className: 'unid', textContent: TXT.premio})])); }
    if (l.erro) li.append(el('p', {className: 'sim-sel', textContent: TXT.falhaDados}));
    ul.append(li);
  });
  document.getElementById('s-add').disabled = linhas.length >= MAX_LINHAS;
}

function desenharGraficoSim(g) {
  const box = document.getElementById('s-grafico'), leg = document.getElementById('s-legenda'); box.textContent = ''; leg.textContent = '';
  if (!g) return;
  const W = Math.max(300, Math.round(box.clientWidth || 960)), estreito = W < 600, H = estreito ? 260 : 380, m = estreito ? {t: 12, r: 8, b: 26, l: 52} : {t: 14, r: 12, b: 28, l: 74}, iw = W - m.l - m.r, ih = H - m.t - m.b;
  const linhasG = [{nome: TXT.legTotal, v: g.central, cls: 'total', cor: 'var(--ink)'}, {nome: TXT.legCdi, v: g.ref, cls: 'ref', cor: 'var(--ink-3)'}];
  if (mostrarAtivos) g.ativos.forEach(a => linhasG.push({nome: nomeLinha(a.l), v: a.N, cls: 'fina', cor: corDe(a.l)}));
  let lo = Infinity, hi = -Infinity;
  linhasG.forEach(s => s.v.forEach(x => { lo = Math.min(lo, x); hi = Math.max(hi, x); }));
  if (g.faixa) for (let k = g.kH; k < g.K; k++) { lo = Math.min(lo, g.faixa.lo[k]); hi = Math.max(hi, g.faixa.hi[k]); }
  const pad = (hi - lo) * 0.06 || hi * 0.05; lo = Math.max(0, lo - pad); hi += pad;
  const x0 = g.gi[0], x1 = g.gi[g.K - 1] || x0 + 1, X = i => m.l + (x1 > x0 ? (i - x0) / (x1 - x0) : 0.5) * iw, Y = v => m.t + (1 - (v - lo) / (hi - lo)) * ih;
  const passo = (() => { const bruto = (hi - lo) / 5, p = Math.pow(10, Math.floor(Math.log10(bruto))), r = bruto / p; return (r < 1.5 ? 1 : r < 3.5 ? 2 : r < 7.5 ? 5 : 10) * p; })();
  const ns = 'http://www.w3.org/2000/svg', mk = (t, at) => { const e = document.createElementNS(ns, t); Object.keys(at || {}).forEach(k => e.setAttribute(k, at[k])); return e; };
  const svg = mk('svg', {viewBox: '0 0 ' + W + ' ' + H, role: 'img'}); svg.append(mk('title')); svg.firstChild.textContent = TXT.legTotal;
  const eixo = mk('g', {class: 'eixo'});
  for (let v = Math.ceil(lo / passo) * passo; v <= hi; v += passo) {
    svg.append(mk('line', {class: 'grade', x1: m.l, x2: W - m.r, y1: Y(v), y2: Y(v)}));
    const t = mk('text', {x: m.l - 8, y: Y(v) + 4, 'text-anchor': 'end'}); t.textContent = v >= 1e6 ? fmtN(v / 1e6, 1) + ' mi' : fmtN(v / 1e3, 0) + ' mil'; eixo.append(t);
  }
  let anoAnt = null; const nAnos = (T[g.gi[g.K - 1]] - T[g.gi[0]]) / 10000, cada = nAnos > 12 ? 2 : 1;
  g.gi.forEach((i, k) => { const a = Math.floor(T[i] / 10000); if (a !== anoAnt && k > 0 && (a - Math.floor(T[g.gi[0]] / 10000)) % cada === 0) { const t = mk('text', {x: X(i), y: H - 8, 'text-anchor': 'middle'}); t.textContent = a; eixo.append(t); } anoAnt = a; });
  svg.append(eixo);
  if (g.faixa) { const ks = []; for (let k = g.kH; k < g.K; k++) ks.push(k);
    svg.append(mk('path', {class: 'faixa-sim', d: 'M' + ks.map(k => X(g.gi[k]) + ' ' + Y(g.faixa.hi[k])).join('L') + 'L' + ks.slice().reverse().map(k => X(g.gi[k]) + ' ' + Y(g.faixa.lo[k])).join('L') + 'Z'})); }
  linhasG.forEach(s => {
    const caminho = (a, b) => { let d = ''; for (let k = a; k <= b; k++) d += (k === a ? 'M' : 'L') + X(g.gi[k]).toFixed(1) + ' ' + Y(s.v[k]).toFixed(1); return d; };
    const cls = 'linha ' + (s.cls || '');
    if (g.kH > 0) svg.append(mk('path', {class: cls, d: caminho(0, g.kH), style: 'stroke:' + s.cor}));
    if (g.kH < g.K - 1) svg.append(mk('path', {class: cls + ' proj', d: caminho(g.kH, g.K - 1), style: 'stroke:' + s.cor}));
    const sp = el('span'); const dot = el('span', {className: 'cor'}); dot.style.background = s.cor; sp.append(dot, s.nome); leg.append(sp);
  });
  if (g.faixa) {
    [[TXT.legPess, g.faixa.lo, '#e0675a'], [TXT.legOtim, g.faixa.hi, '#4cb782']].forEach(([nome, v, cor]) => {
      let d = ''; for (let k = g.kH; k < g.K; k++) d += (k === g.kH ? 'M' : 'L') + X(g.gi[k]).toFixed(1) + ' ' + Y(v[k]).toFixed(1);
      svg.append(mk('path', {class: 'linha fina proj', d, style: 'stroke:' + cor}));
      const sp = el('span'), dot = el('span', {className: 'cor'}); dot.style.background = cor; sp.append(dot, nome); leg.append(sp);
    });
  }
  if (g.kH > 0 && g.kH < g.K - 1) { svg.append(mk('line', {class: 'hoje', x1: X(g.gi[g.kH]), x2: X(g.gi[g.kH]), y1: m.t, y2: H - m.b}));
    const t = mk('text', {class: 'hoje-rot', x: X(g.gi[g.kH]) + 4, y: m.t + 10}); t.textContent = TXT.hoje; svg.append(t); }
  const mira = mk('line', {class: 'mira', y1: m.t, y2: H - m.b, visibility: 'hidden'}); svg.append(mira);
  const dica = el('div', {className: 'dica', hidden: true});
  svg.addEventListener('pointermove', e => {
    const r = svg.getBoundingClientRect(), px = (e.clientX - r.left) / r.width * W; let k = 0, melhor = Infinity;
    g.gi.forEach((i, kk) => { const d = Math.abs(X(i) - px); if (d < melhor) { melhor = d; k = kk; } });
    mira.setAttribute('x1', X(g.gi[k])); mira.setAttribute('x2', X(g.gi[k])); mira.setAttribute('visibility', 'visible');
    dica.textContent = ''; dica.hidden = false; dica.append(el('b', {textContent: dataTxt(T[g.gi[k]])}));
    const lin = (cor, n, v) => { const d = el('div'); const c = el('span', {className: 'cor'}); c.style.background = cor; d.append(el('span', {}, [c, n]), el('span', {textContent: v})); dica.append(d); };
    linhasG.forEach(s => lin(s.cor, s.nome, fmtR(s.v[k])));
    if (g.faixa && k >= g.kH) { lin('#e0675a', TXT.pess, fmtR(g.faixa.lo[k])); lin('#4cb782', TXT.otim, fmtR(g.faixa.hi[k])); }
    const lx = X(g.gi[k]) / W * r.width; dica.style.left = Math.min(Math.max(lx + 12, 0), r.width - 215) + 'px'; dica.style.top = '8px';
  });
  svg.addEventListener('pointerleave', () => { mira.setAttribute('visibility', 'hidden'); dica.hidden = true; });
  box.append(svg, dica);
}

function recalcular() {
  const resumo = document.getElementById('s-resumo'), av = document.getElementById('s-avisos'), tb = document.getElementById('s-tab').tBodies[0];
  resumo.textContent = ''; av.textContent = ''; tb.textContent = '';
  const tot = linhas.reduce((t, l) => t + (l.valor || 0), 0);
  document.getElementById('s-total').textContent = linhas.length ? TXT.total + fmtR(tot) + TXT.soma + linhas.length + TXT.ativosN : '';
  const sg = document.getElementById('s-sec-graf'), st = document.getElementById('s-sec-tab');
  const g = simular();
  if (!g || g.vazio) {
    sg.hidden = st.hidden = true; resumo.append(el('p', {className: 'sim-vazio', textContent: g && g.semPeriodo ? TXT.semPeriodo : TXT.semAtivos}));
    (g && g.avisos || []).forEach(a => av.append(el('p', {className: 'aviso', textContent: a}))); return;
  }
  sg.hidden = st.hidden = false;
  const kH = g.kH, K = g.K, anual = (a, b, du) => du > 0 && a > 0 ? Math.pow(b / a, 252 / du) - 1 : 0;
  const duBt = g.gi[kH] - g.gi[0], duSim = g.gi[K - 1] - g.gi[kH];
  const cards = el('div', {className: 'resumo-cards'});
  const tile = (tit, v, sub, linhasT) => el('article', {className: 'tile'}, [el('div', {className: 'tile-nome', textContent: tit}), el('div', {className: 'tile-valor', textContent: v})].concat(
    sub ? [el('div', {className: 'tile-ir', textContent: sub})] : [], [el('div', {className: 'tile-linhas'}, linhasT.map(([r, x]) => el('div', {}, [el('span', {className: 'tl-rot', textContent: r}), el('span', {className: 'tl-v', textContent: x})])))]));
  cards.append(tile(TXT.titAplicado, fmtR(g.total), '', []));
  if (g.comBt) cards.append(tile(TXT.titHoje, fmtR(g.central[kH]), TXT.backtest + ' · ' + dataTxt(T[g.gi[0]]) + ' – ' + dataTxt(T[g.gi[kH]]),
    [[TXT.bruto, fmtR(g.bruto[kH])], [TXT.liquido + TXT.aoAno, fmtP(anual(g.total, g.central[kH], duBt))], [TXT.legCdi, fmtR(g.ref[kH])]]));
  if (g.temProj && K - 1 > kH) cards.append(tile(TXT.titProj, fmtR(g.central[K - 1]), TXT.simulacao + ' · ' + dataTxt(T[g.gi[kH]]) + ' – ' + dataTxt(T[g.gi[K - 1]]) + ' · ' + TXT.central,
    [[TXT.liquido + TXT.aoAno, fmtP(anual(g.central[kH], g.central[K - 1], duSim))]].concat(g.faixa ? [[TXT.pess, fmtR(g.faixa.lo[K - 1]) + ' (' + fmtP(anual(g.central[kH], g.faixa.lo[K - 1], duSim)) + ')'], [TXT.otim, fmtR(g.faixa.hi[K - 1]) + ' (' + fmtP(anual(g.central[kH], g.faixa.hi[K - 1], duSim)) + ')']] : [], [[TXT.legCdi, fmtR(g.ref[K - 1])]])));
  resumo.append(cards);
  g.ativos.forEach(a => {
    const cor = el('span', {className: 'cor'}); cor.style.background = corDe(a.l);
    const cel = [el('td', {}, [cor, nomeLinha(a.l)]), fmtR(a.V[0]), fmtN(a.V[0] / g.total * 100, 1) + '%', fmtR(a.N[kH]), g.comBt ? fmtP(anual(a.V[0], a.N[kH], duBt)) : '–',
      g.temProj && K - 1 > kH ? fmtR(a.N[K - 1]) : '–', g.temProj && K - 1 > kH ? fmtP(anual(a.N[kH], a.N[K - 1], duSim)) : '–'];
    tb.append(el('tr', {}, cel.map(v => v instanceof Node ? v : el('td', {textContent: v}))));
  });
  g.avisos.forEach(a => av.append(el('p', {className: 'aviso', textContent: a})));
  document.getElementById('s-nota-graf').textContent = g.temProj ? TXT.nota : '';
  document.getElementById('s-disc').hidden = !(g.temProj && K - 1 > kH);
  desenharGraficoSim(g);
}

// ---------- controles ----------
function marcar() {
  document.querySelectorAll('#s-periodos .chip').forEach(b => b.setAttribute('aria-pressed', String(+b.dataset.n === nbt)));
  document.querySelectorAll('#s-futuros .chip').forEach(b => b.setAttribute('aria-pressed', String(+b.dataset.n === nsim)));
  document.querySelectorAll('#s-cenarios .chip').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.cen === A.getCen())));
}
PER_BT.forEach(n => { const b = el('button', {type: 'button', className: 'chip', textContent: n === 1 ? '1 ano' : n + ' anos'}); b.dataset.n = n;
  b.addEventListener('click', () => { nbt = n; marcar(); recalcular(); }); document.getElementById('s-periodos').append(b); });
if (P()) {
  PER_SIM.forEach(n => { const b = el('button', {type: 'button', className: 'chip', textContent: n === 0 ? '0' : n === 1 ? '1 ano' : n + ' anos'}); b.dataset.n = n;
    b.addEventListener('click', () => { nsim = n; marcar(); recalcular(); }); document.getElementById('s-futuros').append(b); });
  ['curva', 'focus'].filter(k => A.PROJ[k]).forEach(k => { const b = el('button', {type: 'button', className: 'chip', textContent: TXT[k]}); b.dataset.cen = k;
    b.addEventListener('click', () => { A.setCen(k); marcar(); recalcular(); A.atualizar(); }); document.getElementById('s-cenarios').append(b); });
  document.getElementById('s-cenario').hidden = false;
} else { document.getElementById('s-grupo-futuro').hidden = true; nsim = 0; }
document.getElementById('s-add').addEventListener('click', () => { novaLinha('rf'); desenharLista(); recalcular(); });
document.getElementById('s-por-ativo').addEventListener('change', e => { mostrarAtivos = e.target.checked; recalcular(); });
window.simAtualizar = () => { marcar(); recalcular(); };

// carteira de exemplo
novaLinha('rf', {tipo: 'pcdi', taxa: 100, valor: 100000});
novaLinha('rf', {tipo: 'pcdi', taxa: 94, valor: 100000, isento: true});
novaLinha('rf', {tipo: 'ipca', taxa: 7, valor: 50000, isento: true});
novaLinha('indice', {indice: 'IBOV', valor: 50000, ir: '15'});
novaLinha('indice', {indice: 'SP500', valor: 50000, ir: '15'});
marcar(); desenharLista(); recalcular();
let esperaSim; window.addEventListener('resize', () => { clearTimeout(esperaSim); esperaSim = setTimeout(recalcular, 150); });
}
"""
