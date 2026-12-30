"""Simulador de carteiras (17/12/2026), parte 2 da página /calculadora; ver também site/calculadora.py.

Cada ativo da carteira tem o seu valor: renda fixa criada com os mesmos indexadores da calculadora, fundos (CVM), ações, FIIs
e ETFs (Yahoo Finance) e índices. Os dados de fundos, ações e índices ficam em /simulador/*.json (coletor/simulador_dados.py),
em séries mensais. O motor da calculadora (calcular, curvas de juros, IR) é reaproveitado: calculadora.py entrega as peças a
iniciarSim() quando a página carrega.
"""

import aviso

CSS = """
.sim-li .ap-linha{flex-wrap:wrap}
.tile-faixa{margin:6px 0 10px;padding:8px 10px;border-radius:8px;background:color-mix(in srgb,var(--accent) 10%,transparent);font-size:.82rem}.tile-faixa .tf-tit{font-weight:600;margin-bottom:4px}.tile-faixa>div{display:flex;flex-wrap:wrap;justify-content:space-between;gap:0 8px}.tile-faixa .tf-v{font-variant-numeric:tabular-nums}.sim-alvo{display:grid;grid-template-columns:repeat(auto-fit,minmax(120px,1fr));gap:0 12px;align-items:end}#s-cart .isento{display:flex;align-items:center;gap:8px}
.sim-modo{display:flex;flex-wrap:wrap;align-items:flex-end;gap:12px 24px;margin:0 0 14px}.sim-modo .campo{margin:0;min-width:200px}
.sim-li .ap-valorw{display:flex;align-items:center;gap:6px;flex:1 1 250px;min-width:240px}.sim-li .ap-valorw input.ap-pct{flex:none;width:112px}.ap-valorw span{font-size:.78rem;color:var(--ink-3);white-space:nowrap}
.sim-li .ap-linha>*{min-width:0}
@media(min-width:600px) and (max-width:1179px){.sim-li .ap-linha{display:grid;grid-template-columns:minmax(0,1fr) 150px 96px;gap:8px;align-items:center;flex:1 1 auto}.sim-li .ap-linha>*{width:auto;flex:none}.sim-li .ap-nome,.sim-li .ap-idx,.sim-li .busca{grid-column:1;grid-row:1}.sim-li .ap-linha.ap-rf .ap-tipo{grid-column:2;grid-row:1}.sim-li .ap-linha.ap-rf .ap-taxa{grid-column:3;grid-row:1}.sim-li .ap-linha:not(.ap-rf) .ap-idx,.sim-li .ap-linha:not(.ap-rf) .busca{grid-column:1/4}.sim-li .ap-linha .ap-valor,.sim-li .ap-linha .ap-valorw{grid-column:1;grid-row:2}.sim-li .ap-linha>select.ap-ir{grid-column:2/4;grid-row:2}.sim-li .ap-linha>.isento{grid-column:2/4;grid-row:2;justify-self:start}.sim-li .busca input{width:100%}.sim-li .ap-linha .ap-valorw input.ap-pct{width:96px}}
@media(min-width:1180px){.aplicacoes li.sim-li{display:grid;grid-template-columns:190px minmax(0,1fr) 32px;gap:8px 14px}.sim-li .ap-cab{flex:none;min-width:0}.sim-li>.sim-sel{grid-column:1/-1}.sim-li .ap-linha{display:grid;grid-template-columns:minmax(0,1.5fr) 150px 84px minmax(220px,1fr) 200px;gap:8px;align-items:center;flex:1 1 auto}.sim-li .ap-linha>*{width:auto;flex:none;grid-row:1}.sim-li .ap-nome,.sim-li .ap-idx,.sim-li .busca{grid-column:1}.sim-li .ap-linha.ap-rf .ap-tipo{grid-column:2}.sim-li .ap-linha.ap-rf .ap-taxa{grid-column:3}.sim-li .ap-linha:not(.ap-rf) .ap-idx,.sim-li .ap-linha:not(.ap-rf) .busca{grid-column:1/4}.sim-li .ap-linha .ap-valor,.sim-li .ap-linha .ap-valorw{grid-column:4}.sim-li .ap-linha .ap-valorw input.ap-pct{width:96px}.sim-li .busca input{width:100%}.sim-li .ap-linha>select.ap-ir,.sim-li .ap-linha>.isento{grid-column:5}.sim-li .ap-linha>.isento{justify-self:start}}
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
.sim-total{display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px 16px;font-size:.85rem;color:var(--ink-2);margin:12px 0 0;padding:12px 14px;border:1px solid var(--line);border-radius:10px;font-variant-numeric:tabular-nums}
.sim-total[hidden]{display:none}.sim-total .st-v{font-size:1rem;font-weight:600;color:var(--ink)}.sim-total .st-dica{font-size:.78rem;margin-left:10px;font-weight:500}.sim-total .st-ok{color:var(--alta)}.sim-total .st-alerta{color:var(--queda)}.sim-total .st-btn{font:inherit;font-size:.74rem;font-weight:500;margin-left:10px;padding:3px 10px;border-radius:999px;border:1px solid var(--line-2);background:var(--bg);color:var(--ink-2);cursor:pointer}.sim-total .st-btn:hover{border-color:var(--accent);color:var(--accent)}
.sim-opcoes{display:flex;align-items:center;gap:8px;font-size:.82rem;color:var(--ink-2);margin:0 0 10px}
.grafico .linha.ref{stroke:var(--ink-3);stroke-width:1.4;stroke-dasharray:2 4}
.grafico .linha.fina{stroke-width:1.4}
.grafico .linha.total{stroke:var(--ink);stroke-width:2.6}
.grafico .faixa-sim{fill:color-mix(in srgb,var(--accent) 14%,transparent);stroke:none}
.grafico .faixa-sim2{fill:color-mix(in srgb,var(--accent) 24%,transparent);stroke:none}
.resumo-cards.sim-mc{grid-template-columns:1fr;margin-top:12px}
.resumo-cards.sim-bm{grid-template-columns:1fr;margin-bottom:16px}
.resumo-cards.sim-risco{grid-template-columns:repeat(auto-fit,minmax(min(340px,100%),1fr));margin-bottom:16px}
.resumo-cards.sim-risco .tile.largo{grid-column:1/-1}
.sim-dia-fig{margin:0 0 16px;padding:16px;border:1px solid var(--line);border-radius:14px;background:var(--surface)}
.sim-dia-tit{font-weight:600;font-size:.95rem}.sim-dia-sub{font-size:.78rem;color:var(--ink-3);margin:2px 0 12px}
.sim-dia-par{display:grid;grid-template-columns:1fr 1fr;gap:20px}@media(max-width:900px){.sim-dia-par{grid-template-columns:1fr}}
.sim-dia-painel{margin:0;min-width:0}.sim-dia-painel figcaption{font-size:.8rem;font-weight:500;margin-bottom:4px}.sim-dia-painel svg{width:100%;height:auto;display:block}.sim-dia-painel .legenda{margin:6px 0 0}
.sim-dia-painel .grade{stroke:var(--line);stroke-width:1}.sim-dia-painel .rot{font-size:10px;fill:var(--ink-3)}.sim-dia-painel .rot.neg{fill:var(--queda);font-weight:600}
.sim-dia-painel .barra{fill:var(--accent);opacity:.55}.sim-dia-painel .bsim{fill:none;stroke:var(--ouro);stroke-width:2}
.sim-dia-painel .lvar{stroke:var(--queda);stroke-width:1.5}.sim-dia-painel .lcvar{stroke:var(--queda);stroke-width:1.5;stroke-dasharray:4 3}
.sim-dia-painel .pt{stroke:var(--ink-3);stroke-width:1;opacity:.5}.sim-dia-painel .pt.exc{stroke:var(--queda);opacity:1}
.sim-vazio{font-size:.9rem;color:var(--ink-2);margin:0}
.resumo-cards.sim-topo{grid-template-columns:minmax(0,1.6fr) minmax(0,1fr);margin-bottom:16px}
.resumo-cards.sim-tres{grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}
.sim-tres .tile{padding:14px}.sim-tres .tile-nome{font-size:.8rem}.sim-tres .tile-valor{font-size:1.25rem}.sim-tres .tile-linhas{font-size:.78rem;gap:5px}.sim-tres .tile-linhas div{gap:6px}
@media(max-width:900px){.resumo-cards.sim-topo,.resumo-cards.sim-tres,.resumo-cards.sim-risco{grid-template-columns:1fr}}
.tile.sim-total-tile{padding:16px}.tile-classes{margin-top:14px;padding-top:12px;border-top:1px solid var(--line);overflow-x:auto}
.tile-classes table{width:100%;border-collapse:collapse;font-size:.74rem;font-variant-numeric:tabular-nums}
.tile-classes th{font-size:.64rem;font-weight:500;color:var(--ink-3);text-align:right;padding:0 4px 6px;vertical-align:bottom}
.tile-classes td{text-align:right;padding:5px 4px;border-top:1px solid var(--line);white-space:nowrap}
.tile-classes th:first-child,.tile-classes td:first-child{text-align:left;padding-left:0;color:var(--ink-3)}
.tile-classes td:last-child,.tile-classes th:last-child{font-weight:600}
.sim-acoes{display:flex;justify-content:flex-end;margin:0 0 12px}
.sim-pdf{font:inherit;font-size:.85rem;font-weight:500;min-height:38px;padding:0 16px;border:1px solid var(--line-2);background:var(--surface);color:var(--ink);border-radius:10px;cursor:pointer}
.sim-pdf:hover{border-color:var(--accent);color:var(--accent)}
#s-pdf{display:none}
@media print{
body.imprimindo-sim>*:not(#s-pdf){display:none!important}
body.imprimindo-sim #s-pdf{display:block;position:static;width:auto;margin:0;padding:0}
}
#s-pdf{--bg:#fff;--surface:#fff;--surface-2:#f4f4f5;--ink:#111;--ink-2:#333;--ink-3:#666;--line:#ddd;--line-2:#bbb;--accent:#0b6b5c;--sombra:none;background:#fff;color:#111;font-family:Inter,system-ui,sans-serif;font-size:11px;line-height:1.4}
#s-pdf h1{font-size:20px;margin:0 0 2px}
#s-pdf h2{font-size:13px;margin:16px 0 6px;break-after:avoid}
#s-pdf .pdf-sub{color:#666;margin:0 0 10px}
#s-pdf .resumo-cards{grid-template-columns:repeat(3,1fr);gap:8px}
#s-pdf .tile{padding:10px;box-shadow:none;break-inside:avoid}
#s-pdf .resumo-cards.sim-topo{grid-template-columns:1.7fr 1fr;margin-bottom:8px}
#s-pdf .resumo-cards.sim-tres{grid-template-columns:repeat(3,1fr)}
#s-pdf .tile-valor{font-size:15px}
#s-pdf table{width:100%;border-collapse:collapse;font-size:9px}
#s-pdf th{white-space:normal;vertical-align:bottom}
#s-pdf .tabela-wrap{overflow:visible}
#s-pdf th,#s-pdf td{border-bottom:1px solid #ddd;padding:3px 5px;text-align:right}
#s-pdf th:first-child,#s-pdf td:first-child{text-align:left}
#s-pdf .grafico{margin:4px 0}
#s-pdf .grafico svg{width:100%;height:auto}
#s-pdf .legenda{display:flex;flex-wrap:wrap;gap:4px 12px;font-size:10px;margin:0 0 4px}
#s-pdf .legenda .cor,#s-pdf .tabela-wrap .cor{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:5px}
#s-pdf .dica{display:none}
#s-pdf p.sim-sel,#s-pdf p.aviso{font-size:10px;color:#444;margin:3px 0}
#s-pdf details{border:1px solid #ddd;border-radius:6px;padding:6px 10px;margin-top:10px}
#s-pdf details summary a,#s-pdf details summary button{display:none}
#s-pdf ul{margin:4px 0 0;padding-left:16px}
#s-pdf .pdf-rodape{margin-top:14px;padding-top:6px;border-top:1px solid #ddd;color:#666;font-size:10px}
@page{margin:14mm}
"""

CORPO = """<section class="parte" id="p-sim">
<div class="parte-cab"><h2 class="parte-tit"><span class="parte-num">2</span>Simulador de carteiras</h2>
<p class="parte-desc">Monte uma carteira com renda fixa, fundos, ações e índices, cada ativo com o seu valor, e veja como ela se comportou nos últimos anos e como pode se comportar daqui para frente.</p></div>
<div class="calc-grid">
<div class="calc-lado">
<section class="painel">
<h2>Ativos da carteira</h2>
<div class="sim-modo"><div class="campo"><span class="rotulo">Como montar</span><div class="chips" id="s-montar"></div></div></div>
<div class="hist" id="s-hist" hidden><span class="rotulo">Seus últimos preenchimentos <small>(salvos só neste navegador, nada é enviado)</small></span><span class="chips" id="s-hist-lista"></span><button type="button" class="hist-limpar" id="s-hist-limpar">Limpar histórico</button></div>
<div id="s-ativos"><div class="sim-modo"><div class="campo"><span class="rotulo">Valor de cada ativo</span><div class="chips" id="s-modos"></div></div><label class="campo" id="s-tot-pct-w">Valor total da carteira<input id="s-tot-pct" type="text" inputmode="numeric" autocomplete="off" value="R$ 500.000,00"></label></div>
<ul class="aplicacoes" id="s-lista"></ul>
<button type="button" class="adicionar" id="s-add">Adicionar ativo</button>
<p class="sim-total" id="s-total"></p>
</div>
<div id="s-cart" hidden>
<label class="campo">Nome da carteira (opcional)<input id="s-c-nome" type="text" maxlength="60" autocomplete="off" placeholder="Ex.: Moderada"></label>
<label class="campo">Valor total<input id="s-c-valor" type="text" inputmode="numeric" autocomplete="off"></label>
<div class="sim-alvo"><label class="campo">Retorno alvo<select id="s-c-tipo"><option value="pcdi">% do CDI</option><option value="cdimais">CDI +</option><option value="ipca">IPCA +</option></select></label>
<label class="campo"><span id="s-c-taxa-rot">% ao ano</span><input id="s-c-taxa" type="number" step="any"></label>
<label class="campo">Volatilidade (% ao ano)<input id="s-c-vol" type="number" step="any" min="0"></label></div>
<label class="isento"><input type="checkbox" id="s-c-isento">Isento de IR</label>
<p class="sim-sel">O retorno alvo é uma expectativa, não um histórico: neste modo há só a simulação, por Monte Carlo, sem backtest.</p>
</div>
</section>
<section class="painel param">
<h2>Período</h2>
<div class="linhas-param">
<div class="lp" id="s-lp-bt"><span class="rotulo">Backtest</span><div class="passo" id="s-passo-bt"></div><label class="campo lp-extra">Data inicial<input id="s-ini" type="date"></label></div>
<div class="lp" id="s-grupo-futuro"><span class="rotulo">Simulação</span><div class="passo" id="s-passo-sim"></div><label class="campo lp-extra">Data final<input id="s-fim" type="date"></label></div>
<div class="lp" id="s-cenario" hidden><span class="rotulo">Cenário da simulação</span><div class="chips" id="s-cenarios"></div>
<div class="desc-txt lp-extra"><p><b>Curva de mercado:</b> juros e inflação pelas taxas a termo da curva da ANBIMA. Já embute prêmios, então tende a ficar acima do que o mercado espera.</p>
<p><b>Focus:</b> juros e inflação pelas medianas do boletim Focus, do Banco Central (Selic de fim de ano e IPCA); o CDI fica 0,10 ponto abaixo da Selic.</p></div></div>
<div class="lp" id="s-metodo" hidden><span class="rotulo">Método dos cenários</span><div class="chips" id="s-metodos"></div>
<div class="desc-txt lp-extra"><p><b>Monte Carlo:</b> mil trajetórias sorteadas. Juros e inflação se afastam da curva e a renda variável repete meses reais dos últimos 10 anos. Pessimista, base e otimista são os percentis 5, 50 e 95 (95% de confiança em cada ponta, z = 1,65).</p>
<p><b>Estresse:</b> cada ativo tem um cenário pessimista, base e otimista, e a carteira é a soma deles. Todos ficam pessimistas ou otimistas ao mesmo tempo, então é mais extremo.</p></div></div>
</div>
<p class="aviso" id="s-intervalo"></p>
</section>
</div>
<div class="calc-resultados">
<div class="sim-acoes" id="s-acoes" hidden><button type="button" class="sim-pdf" id="s-pdf-btn">Gerar PDF</button></div>
<section class="resumo" id="s-resumo" aria-live="polite"></section>
<section class="painel" id="s-sec-tab">
<h2>Ativo por ativo</h2>
<div class="tabela-wrap"><table id="s-tab"><thead><tr><th>Ativo</th><th>Valor aplicado</th><th>Peso</th><th>Valor líquido hoje</th><th>Backtest ao ano (líquido)</th><th>Valor líquido projetado (base)</th><th>Simulação ao ano (líquido, base)</th><th>Valor líquido pessimista</th><th>Valor líquido otimista</th><th>Pior mês nos últimos 10 anos</th><th>Pior 5% ao fim da simulação (líquido, Monte Carlo)</th><th>Contribuição ao risco no backtest</th></tr></thead><tbody></tbody></table></div>
<div id="s-avisos"></div>
</section>
<section class="resumo" id="s-resumo2" aria-live="polite"></section>
<section class="painel" id="s-sec-graf">
<h2>Evolução do valor bruto da carteira</h2>
<label class="sim-opcoes"><input type="checkbox" id="s-por-ativo"> Mostrar cada ativo</label>
<div class="legenda" id="s-legenda"></div>
<div class="grafico" id="s-grafico"></div>
<p class="aviso" id="s-nota-graf"></p>
<!--AVISO_SIM-->
</section>
<section class="painel" id="s-sec-est">
<h2>Testes de estresse históricos</h2>
<p class="sim-sel">Quanto a carteira de hoje teria rendido em episódios do passado, em valor bruto e sem rebalancear. A renda fixa é mantida até o vencimento, sem marcação a mercado, e os ativos sem histórico no período rendem o CDI.</p>
<div class="tabela-wrap"><table id="s-est"><thead><tr><th>Episódio</th><th>Período</th><th>Carteira</th><th>Em R$</th><th>CDI no período</th><th>Pior ativo</th></tr></thead><tbody></tbody></table></div>
<div id="s-est-notas"></div>
</section>
</div>
</div>
<details class="painel metodo">
<summary>Como o simulador calcula</summary>
<ul>
<li>Todo ativo começa com o valor que você informou, no primeiro mês-fim do backtest, e a carteira é a soma dos ativos. Os pontos do gráfico são fins de mês e o último é hoje. Se algum ativo só tem histórico a partir de uma data, o backtest começa nela, para todos terem o mesmo ponto de partida.</li>
<li>Renda fixa: o mesmo cálculo da Calculadora (CDI, Selic, IPCA, IGP-M, dólar +, prefixado e poupança), com a curva de juros da ANBIMA ou o Focus na simulação.</li>
<li>Fundos: cotas dos dados abertos da CVM (informe diário dos fundos e informe mensal dos FIDCs), em retorno mensal; os FIDCs aparecem por série (sênior, mezanino, subordinada). O IR é o da tabela regressiva (ações: 15%) sobre o ganho, como se tudo fosse resgatado na data, sem come-cotas. Os dados dos FIDCs saem com um a dois meses de atraso.</li>
<li>Ações, FIIs, ETFs e índices: fechamento ajustado por dividendos e desdobramentos (Yahoo Finance), com os dividendos reinvestidos. Os índices vêm da B3, da ANBIMA e do Yahoo Finance: o Ibovespa é o índice de pontos, sem dividendos, enquanto IFIX, IDIV, IMA e S&amp;P 500 incluem os proventos. O S&amp;P 500 e o ouro estão convertidos em reais pela PTAX.</li>
<li>Cenários de estresse: cada ativo tem um cenário pessimista, um base e um otimista, e a carteira é a soma dos ativos em cada cenário, pelo valor de cada um. Renda fixa atrelada ao CDI, à Selic, à poupança, ao IPCA ou ao IGP-M: o base é a curva de juros da ANBIMA ou o Focus; o pessimista e o otimista deslocam o CDI e o IPCA para baixo e para cima em um desvio-padrão da variação anual dos últimos 10 anos (o choque cresce ao longo dos primeiros 12 meses). Prefixados não mudam. Ações, FIIs, ETFs, índices e fundos sem histórico: o base rende o CDI projetado mais o prêmio médio histórico sobre o CDI (de até 10 anos, limitado a −3% e +5% ao ano, e zero com menos de 36 meses de histórico); pessimista e otimista ficam a um desvio-padrão da volatilidade histórica do ativo, que cresce com a raiz do tempo. Fundos de renda fixa e FIDCs: o % do CDI dos últimos 12 meses sobre o CDI de cada cenário, com o pior e o melhor % do CDI em janelas de 12 meses (sem 24 meses de histórico, 60% e 140% do base). Demais fundos: o retorno anualizado dos últimos 36 meses, com o pior e o melhor retorno de 12 meses.</li>
<li>Cenários de Monte Carlo (padrão): mil trajetórias mensais com semente fixa, então os mesmos dados dão o mesmo resultado. Em cada trajetória, o CDI e o IPCA se afastam da curva com o desvio-padrão da variação anual dos últimos 10 anos (o choque cresce nos primeiros 12 meses, persiste de mês a mês e os dois têm a correlação histórica). Ações, FIIs, ETFs, índices e fundos repetem o excesso mensal sobre o CDI (ou o retorno, nos fundos com retorno próprio) de meses sorteados dos últimos 10 anos, em blocos de 3 meses; o mesmo mês vale para todos os ativos. As oscilações são centradas de modo que a mediana de cada ativo siga o mesmo retorno esperado do estresse. Fundos de renda fixa e FIDCs rendem o seu % do CDI sobre o CDI da trajetória, mais as oscilações do próprio fundo. Renda fixa usa o CDI e o IPCA da trajetória. Ativos com menos de 12 meses de histórico usam uma oscilação normal. O pessimista, o base e o otimista são os percentis 10, 50 e 90 da carteira, mês a mês, e as probabilidades contam as trajetórias.</li>
<li>Testes de estresse históricos: aplicam à carteira de hoje, pelo valor de cada ativo hoje, o retorno que cada ativo teve em episódios do passado (pandemia de 2020, crise fiscal de 2015 e 2016, Joesley Day, alta de juros de 2021, estresse fiscal de 2024 e eleição de 2026), em valor bruto e sem rebalancear. A renda fixa é mantida até o vencimento, sem marcação a mercado, e ativos sem histórico no período rendem o CDI. Na tabela ativo por ativo, o pior mês é o pior retorno mensal do ativo nos últimos 10 anos e o pior 5% é o percentil 5 das trajetórias do Monte Carlo ao fim da simulação.</li>
<li>Benchmark da carteira e Information Ratio: o benchmark usa os pesos da própria carteira no início do backtest, rebalanceados todo mês, e dá a cada grupo o seu índice: renda fixa e fundos rendem o CDI, a renda variável do Brasil rende o Ibovespa (o ETF BOVA11 ajustado por dividendos, para o índice ter os proventos como as ações) e a renda variável do mundo rende o S&amp;P 500 em reais. ETFs internacionais, ouro e criptomoedas entram em mundo, e ETFs de renda fixa em renda fixa. O Information Ratio é o retorno bruto ao ano da carteira acima do benchmark, dividido pelo tracking error, o desvio-padrão anualizado da diferença mensal entre os dois. Como a alocação já está no benchmark, o indicador mede a escolha dos ativos dentro de cada grupo. Sem seis meses de backtest, ou com tracking error quase zero, o valor não é calculado. No Monte Carlo, o benchmark acompanha cada trajetória: o CDI é o da própria trajetória, e o Ibovespa (BOVA11) e o S&amp;P 500 sorteiam os mesmos meses do histórico dos ativos da carteira, com o prêmio sobre o CDI de cada um. Os pesos são os da carteira de hoje, rebalanceados todo mês, e o benchmark parte do valor da carteira hoje. A chance de superar o benchmark compara o valor bruto final, e o Information Ratio da simulação é a mediana dos valores das trajetórias. Fundos de qualquer estratégia são comparados ao CDI, então um fundo que busca mais que o CDI aparece com diferença positiva mesmo assumindo mais risco.</li>
<li>Risco: no backtest, a queda máxima (drawdown) é a maior queda do valor bruto da carteira entre um pico e o fundo seguinte, medida na grade mensal, e por isso pode subestimar quedas dentro do mês; o VaR e o CVaR mensais usam os retornos mensais brutos do período (a partir de dois anos): o VaR a 5% é o retorno do percentil 5 dos meses, e o CVaR é a média dos 5% piores meses. Na simulação, o VaR a 5% é a perda do valor líquido da carteira, em relação ao valor de hoje, que só é superada em 5% das trajetórias, e o CVaR é a perda média nesses 5% piores casos; os dois são calculados em um mês, em um ano (quando a simulação é mais longa) e ao fim da simulação. Se o percentil 5 fica acima do valor de hoje, a perda é zero, e a coluna do percentil 5 mostra o resultado desse ponto, que é positivo: em horizontes longos, com juros positivos, isso é comum em carteiras de renda fixa. O VaR mede o valor ao fim do horizonte, e a queda máxima mede a maior queda ao longo do caminho, a partir do último pico; por isso uma carteira pode ter queda máxima mediana e, ainda assim, VaR zero: ela cai a partir de um pico, mas termina acima do valor de hoje. O drawdown da simulação é a mediana e o percentil 95 da queda máxima bruta das trajetórias.</li>
<li>Ponto de partida: o backtest faz o valor aplicado crescer com a rentabilidade do período. A simulação não parte desse resultado: ela recomeça do valor aplicado (por exemplo, R$ 500 hoje viram R$ 500 vezes o retorno simulado), com o IR contado a partir de hoje.</li>
<li>Risco diário: o VaR e o CVaR são valores em reais (a perda que a carteira de hoje teria), mostrados com o percentual ao lado, em todos os cartões de risco. O VaR e o CVaR de 1 dia usam os retornos diários da carteira de hoje, com os pesos de hoje, nos últimos dias úteis do período do backtest (até cerca de 5 anos de histórico diário): o VaR a 5% é o retorno do percentil 5 dos dias, ou seja, em 5% dos dias a carteira rendeu menos que ele, e o CVaR é a média desses piores dias. Índices e ações, FIIs e ETFs entram com a cotação diária (ajustada por proventos), e fundos, renda fixa e ativos sem cotação diária entram com o retorno do mês dividido igualmente pelos dias do mês, o que subestima o risco deles: uma carteira só de renda fixa tem VaR diário perto de zero. Na simulação, as trajetórias (mil, de até três anos de dias úteis) sorteiam blocos de 20 dias consecutivos desses retornos diários, com a média trocada pela do cenário base, e o VaR e o CVaR saem de todos os dias de todas as trajetórias; o pior dia por trajetória é a mediana, entre as trajetórias, do pior dia de cada uma.</li>
<li>Desempenho no backtest: o Sortino é o retorno bruto ao ano acima do CDI dividido pela volatilidade só dos meses em que a carteira rendeu menos que o CDI (desvio de baixa, anualizado); o Calmar é o retorno bruto ao ano dividido pela queda máxima. A parcela dos meses acima do CDI, o melhor e o pior mês e o melhor e o pior período de 12 meses usam o valor bruto na grade mensal. O beta e a correlação são calculados contra o Ibovespa (BOVA11, com dividendos) nos retornos mensais do backtest. A contribuição ao risco de cada ativo é a covariância entre a sua parcela do retorno mensal da carteira (variação do valor do ativo sobre o valor da carteira no mês anterior) e o retorno da carteira, dividida pela variância da carteira; a soma das contribuições é 100%, e um ativo pode ter contribuição negativa se reduz a oscilação do conjunto. Todos pedem pelo menos um ano de backtest.</li>
<li>Volatilidade e Sharpe: a volatilidade é a da carteira no backtest, a partir dos retornos mensais do valor bruto, anualizada. O Sharpe é o retorno bruto ao ano acima do CDI do mesmo período, dividido por essa volatilidade; na simulação usa a volatilidade do backtest no estresse e a volatilidade mediana das trajetórias no Monte Carlo. Sem seis meses de backtest, ou com volatilidade quase zero, o valor não é calculado.</li>
<li>IR: valor líquido = aplicado + ganho × (1 − alíquota), pela alíquota do prazo desde o início (tabela regressiva) ou fixa, conforme o ativo. Não considera a isenção das vendas de ações até R$ 20 mil por mês, prejuízos compensáveis, IOF nem custos de corretagem.</li>
<li>Rentabilidade passada não garante rentabilidade futura. Conteúdo educacional, sem recomendação de investimento.</li>
</ul>
</details>
</section>
"""

AVISO_SIM = aviso.aviso("Os cenários são hipóteses calculadas a partir do passado, não previsões nem garantias, e não são recomendação de investimento.",
    '''<ul>
<li><b>Monte Carlo (padrão):</b> mil trajetórias mensais. Em cada uma, o CDI e o IPCA são sorteados em torno da curva e os ativos de renda variável e os fundos repetem meses reais dos últimos 10 anos, em blocos de 3 meses e com o mesmo mês para todos os ativos, o que preserva a correlação entre eles. O pessimista, o base e o otimista são os percentis 5, 50 (mediana) e 95 da carteira: 95% das trajetórias ficam acima do pessimista e 95% abaixo do otimista (z = 1,65). O retorno esperado de cada ativo é o mesmo do estresse; só a dispersão vem do histórico.</li>
<li><b>Estresse, como é montado:</b> cada ativo tem um cenário pessimista, um base e um otimista, e a carteira é a soma dos ativos em cada cenário, pelo valor de cada um.</li>
<li><b>Renda fixa:</b> o base usa a curva de juros da ANBIMA ou o Focus. No pessimista e no otimista, o CDI e o IPCA ficam abaixo e acima da curva em um desvio-padrão da variação anual dos últimos 10 anos. Prefixados não mudam.</li>
<li><b>Dólar +:</b> a PTAX de venda do Banco Central mais a taxa contratada. O câmbio não tem projeção: no base o dólar fica na última PTAX e só a taxa rende. No pessimista e no otimista o dólar cai e sobe em um desvio-padrão da variação anual dos últimos 10 anos, e o Monte Carlo sorteia variações mensais do dólar desse período. Sem IOF de câmbio.</li>
<li><b>Ações, FIIs, ETFs e índices:</b> o base rende o CDI projetado mais o prêmio médio histórico sobre o CDI (de até 10 anos, limitado a −3% e +5% ao ano). O pessimista e o otimista ficam a um desvio-padrão da volatilidade histórica.</li>
<li><b>Carteira pronta:</b> a carteira rende o retorno alvo informado (% do CDI, CDI + ou IPCA +). Os três cenários mudam só os juros e a inflação (percentis 5, 50 e 95 de mil trajetórias), e cada um tem uma faixa da carteira: o retorno ao ano menos e mais 1,65 vezes a volatilidade informada, igual em qualquer prazo. O piso da faixa no cenário de juros para baixo é um caso de estresse, com os dois efeitos ruins juntos, e não um percentil 5. Nas probabilidades e no risco, juros e volatilidade são sorteados juntos. O alvo é uma hipótese de quem preenche, não um histórico, por isso não há backtest.</li>
<li><b>IPCA + nos resultados:</b> é o retorno ao ano acima da inflação do mesmo período. No Monte Carlo, cada trajetória é descontada pelo seu próprio IPCA antes de calcular os percentis.</li>
<li><b>Fundos:</b> fundos de renda fixa e FIDCs rendem o % do CDI dos últimos 12 meses, com o pior e o melhor % do CDI em janelas de 12 meses. Os demais usam o retorno anualizado, com o pior e o melhor retorno de 12 meses. Com histórico curto, as faixas são aproximadas e aparecem sinalizadas.</li>
<li><b>Limites:</b> no estresse, como todos os ativos ficam pessimistas ou otimistas ao mesmo tempo, os cenários são mais extremos do que uma carteira diversificada costuma ser. No Monte Carlo, as oscilações vêm dos últimos 10 anos do Brasil: o que não aconteceu nesse período não aparece, e ativos com menos de 12 meses de histórico usam uma oscilação normal estimada. O pessimista não é o pior caso possível. A rentabilidade passada não garante a futura, o IR é simplificado e isto não é recomendação de investimento.</li>
</ul>''', id_="s-disc").replace('<details ', '<details hidden ', 1)
CORPO = CORPO.replace("<!--AVISO_SIM-->", AVISO_SIM)

JS = r"""
function iniciarSim(A) {
const {calcular, idx, T, N, HOJE, LIM, S, P, aliquota, diasCorridos, fmtN, fmtR, fmtP, dataTxt, el, somaMes, mesTxt, criarMemoria} = A;
const TXT = {
  memAtivo1: ' ativo · ', memAtivoN: ' ativos · ',
  aplicado: 'Valor aplicado', nomeProduto: 'Nome do produto (opcional)', ativo: 'Ativo', tipoAtivo: 'Tipo de ativo', remover: 'Remover',
  kRF: 'Renda fixa', kFundo: 'Fundo', kBolsa: 'Ação, FII ou ETF', kIndice: 'Índice',
  buscaFundo: 'Nome ou CNPJ do fundo', buscaBolsa: 'Código ou nome (PETR4, BOVA11...)', semResultado: 'Nada encontrado.', carregando: 'Carregando...',
irReg: 'IR: tabela regressiva', ir15: 'IR: 15% sobre o ganho', ir20: 'IR: 20% sobre o ganho', irIsento: 'Isento de IR',
  isento: 'Isento de IR', escolha: 'Escolha o ativo', indice: 'Índice',
  totSoma: 'Soma dos ativos', totAloc: 'Total alocado', brlOk: 'bate com o total', btnIgualar: 'Usar a soma como total', btnNorm: 'Ajustar para 100%',
  somaErro: 'A soma dos ativos precisa bater com o total da carteira (100% no modo percentual). Ajuste os valores para ver o resultado.', semBt: 'sem backtest', semSim: 'sem simulação', ativosN: ' ativos', ativoUm: ' ativo', pctOk: 'soma completa', pctFalta: 'faltam ', pctExcede: 'acima em ',
  backtest: 'Backtest', simulacao: 'Simulação', hoje: 'Hoje', curva: 'Curva de mercado', focus: 'Focus',
  titAplicado: 'Total aplicado', titHoje: 'Valor líquido · Backtest', titProj: 'Valor líquido projetado', faixa: 'Pessimista a otimista: ',
  aoAno: ' ao ano', legBench: 'Benchmark da carteira',
  desTit: 'Desempenho no backtest', desSub: 'Retorno acima do CDI por unidade de risco de queda.', sortino: 'Sortino', calmar: 'Calmar (retorno ao ano / queda máxima)', pAcima: 'Meses acima do CDI',
  melhorMes: 'Melhor mês', piorMes: 'Pior mês', melhor12: 'Melhor período de 12 meses', pior12: 'Pior período de 12 meses', beta: 'Beta contra o Ibovespa', correl: 'Correlação com o Ibovespa', contribRisco: 'Contribuição ao risco no backtest',
  riscoBt: 'Risco no backtest', riscoBtSub: 'Valor bruto, grade mensal.', riscoSim: 'Risco na simulação', riscoSimSub: 'perda do valor líquido em relação a hoje, entre as trajetórias.',
  ddMax: 'Queda máxima (drawdown)', ddPico: 'Pico', ddFundo: 'Fundo', ddRecup: 'Tempo para recuperar', ddNaoRec: 'ainda não recuperada', semQueda: 'Sem queda',
  varMes: 'VaR mensal a 5% (histórico), sobre o valor de hoje', cvarMes: 'CVaR mensal (média dos 5% piores), sobre o valor de hoje',
  dGrafTit: 'VaR diário em gráficos', dGrafSub: 'Quantos dias tiveram cada retorno, com o VaR e o CVaR do backtest, e o retorno de cada dia do backtest contra a linha do VaR.', dGrafHist: 'Distribuição dos retornos diários', dGrafTempo: 'Retorno de cada dia e o VaR', dLegBt: 'Backtest (dias)', dLegSim: 'Simulação (dias sorteados)', dLegVar: 'VaR a 5%', dLegExc: ' dias abaixo do VaR',
  dTit: 'Risco diário', dSub: 'VaR e CVaR de 1 dia, a 5%: em 5% dos dias a carteira rendeu menos que o VaR; o CVaR é a média desses dias. Em reais, sobre o valor bruto da carteira hoje.', dVarBt: 'VaR diário a 5% no backtest', dCvarBt: 'CVaR diário a 5% no backtest', dPior: 'Pior dia do backtest', dDias: 'Dias no histórico', dVarSim: 'VaR diário a 5% na simulação', dCvarSim: 'CVaR diário a 5% na simulação', dPiorSim: 'Pior dia por trajetória (mediana)', dFlat: 'Carteira sem cotação diária (retorno do mês dividido pelos dias)', dCarregando: 'Carregando…', dIndisp: 'Dados diários indisponíveis.', dLimite: 'O histórico diário vai até cerca de 5 anos.',
  horM: '1 mês', horA: '1 ano', horF: 'Fim da simulação', cabHor: 'Horizonte', cabVar: 'VaR 5%', cabCvar: 'CVaR 5%', cabP5: 'Percentil 5', varDest: 'VaR a 5% em ', cvarDest: 'CVaR a 5% no mesmo horizonte', pctil5: 'percentil 5: ', ddMed: 'Queda máxima mediana', ddP95: 'Queda máxima, pior 5%',
  bmSimTit: 'Contra o benchmark, na simulação', bmSimSub: 'Mediana das trajetórias, com os pesos aplicados: CDI #1%, Ibovespa #2% e S&P 500 #3%, rebalanceado todo mês.',
  bmPBate: 'Chance de superar o benchmark', bmDifMed: 'Diferença mediana ao ano (bruto)', bmTEMed: 'Tracking error mediano ao ano',
  bmTit: 'Contra o benchmark da carteira', bmIR: 'Information Ratio', bmPesos: 'Benchmark com os pesos da carteira: CDI #1%, Ibovespa #2% e S&P 500 #3%, rebalanceado todo mês.',
  bmValor: 'Benchmark, valor bruto hoje', bmRet: 'Retorno do benchmark ao ano', bmCart: 'Retorno da carteira ao ano (bruto)', bmAlpha: 'Diferença ao ano', bmTE: 'Tracking error ao ano',
  bmGrupo: 'Grupo', bmCartA: 'Carteira ao ano', bmIdxA: 'Índice ao ano', bmDif: 'Diferença',
  gRF: 'Renda fixa (CDI)', gFundo: 'Fundos (CDI)', gBR: 'Renda variável Brasil (Ibovespa)', gMU: 'Renda variável mundo (S&P 500)', estAte: ' – ', modoBRL: 'Em R$', modoPct: 'Em % do total', pctCarteira: '% da carteira', estSem: ': ', estSemTxt: 'Ativos sem histórico no período rendem o CDI',
  pdfEst: 'Testes de estresse históricos', mMC: 'Monte Carlo', mEst: 'Estresse',
  pessMc: 'Pessimista (p5)', baseMc: 'Base (mediana)', otimMc: 'Otimista (p95)', legMed: 'Carteira, mediana',
  notaMC: 'Valores brutos, antes do IR (os valores líquidos estão nos cartões e na tabela). Linha tracejada: mediana da simulação; linhas pessimista e otimista: percentis 5 e 95 de mil trajetórias (95% de confiança em cada ponta); faixa escura: percentis 25 a 75.',
  notaCdi: 'A simulação parte do valor aplicado, e não do resultado do backtest: no gráfico, a projeção recomeça no valor aplicado a partir de “Hoje”, e o CDI de referência também.',
  mcProb: 'Monte Carlo: probabilidades', pBater: 'Chance de render mais que o CDI na simulação', pPerda: 'Chance de terminar abaixo do valor de hoje (líquido)', pior5: 'Pior 5% das trajetórias (líquido, ou menos)', nTraj: 'Trajetórias simuladas',
  mcJuros: 'Monte Carlo, juros e inflação: o CDI e o IPCA são sorteados em torno da curva, com desvio-padrão de #1 p.p. (CDI) e #2 p.p. (IPCA) ao fim de 12 meses, correlação de #3 e persistência de mês a mês.',
  mcRV: ': CDI mais prêmio histórico de #1% ao ano, com as oscilações sorteadas do histórico do próprio ativo', mcRF: ': rende #1% do CDI, com as oscilações sorteadas do histórico do próprio fundo', mcFundo: ': retorno de #1% ao ano, com as oscilações sorteadas do histórico do próprio fundo',
  mcCurto: ' (histórico com menos de 12 meses: oscilação normal, com volatilidade de #1% ao ano).', mes: ' mês', meses: ' meses', ano: ' ano', anos: ' anos', grossNota: 'Ativos isentos entram com gross-up: o ganho é dividido por (1 − IR) e vira o equivalente tributável, comparável ao CDI bruto (tabela regressiva na renda fixa e 15% nos demais).', pctCdi: '% do CDI (bruto, ao ano)', pctCdiB: '% do CDI (bruto)', classe: 'Classe', aplic: 'Aplicado', peso: 'Peso', btAno: 'Backtest ao ano', simAno: 'Simulação ao ano (base)', clRF: 'Renda fixa', clFundo: 'Fundos', clRV: 'Renda variável', clTotal: 'Carteira', liqHoje: 'Líquido hoje', pdfTit: 'Simulador de carteiras', pdfGerado: 'Gerado em ', pdfCarteira: 'Carteira', pdfResumo: 'Resultados', pdfGraf: 'Evolução do valor bruto', pdfAtivos: 'Ativo por ativo', pdfPremissas: 'Premissas e avisos', pdfMetodo: 'Metodologia', pdfPeriodo: 'Backtest: ', pdfSim: 'Simulação: ', pdfAnos: ' anos', pdfRodape: 'alissonprata.io/calculadora · Conteúdo educacional, sem recomendação de investimento.', rentBrutaPeriodo: 'Rentabilidade bruta no período', rentBrutaAno: 'Rentabilidade bruta ao ano', rentBrutaMes: 'Rentabilidade bruta ao mês', irMedio: 'Alíquota média do IR', volat: 'Volatilidade ao ano', sharpe: 'Sharpe (bruto, sobre o CDI)', nd: '–',
  pJuros: 'Cenários de juros e inflação: o CDI e a Selic ficam #1 p.p. ao ano abaixo ou acima da curva, e o IPCA #2 p.p. (um desvio-padrão da variação anual nos últimos 10 anos), com o choque crescendo ao longo dos primeiros 12 meses.',
  pFundoRF: ': rende #1% do CDI (média dos últimos 12 meses); pior janela de 12 meses #2% do CDI e melhor #3%', pCurto: ' (histórico curto: 60% e 140% da base).',
  pFundo: ': retorno de #1% ao ano; pior janela de 12 meses #2% e melhor #3%', pCurtoVol: ' (histórico curto: base menos e mais 1 desvio-padrão).',
  pDolar: ': dólar parado na última PTAX (R$ #1) mais a taxa contratada; pessimista e otimista a 1 desvio-padrão (volatilidade de #2% ao ano)',
  mcDolar: ': dólar na última PTAX (R$ #1) mais a taxa contratada, com as variações mensais do dólar sorteadas dos últimos 10 anos (volatilidade de #2% ao ano).',
  pBolsa: ': CDI mais prêmio histórico de #1% ao ano; pessimista e otimista a 1 desvio-padrão (volatilidade de #2% ao ano)', pCurtoPremio: ' (histórico com menos de 36 meses: prêmio zero).', liquido: 'Valor líquido', bruto: 'Valor bruto', central: 'cenário base', pess: 'Pessimista', base: 'Base', otim: 'Otimista', legPess: 'Cenário pessimista (p5)', legOtim: 'Cenário otimista (p95)',
  legTotal: 'Carteira, cenário base', legCdi: 'CDI', cdiNoPeriodo: 'CDI no período', cdiAoAno: 'CDI ao ano', legFaixa: 'Faixa entre pessimista e otimista',
  modoAtivos: 'Ativo a ativo', modoCart: 'Carteira pronta', cartNome: 'Carteira', taxaPcdi: '% do CDI', taxaMais: '% ao ano', semCart: 'Informe o valor da carteira para ver a simulação.', cartMem: 'Carteira pronta · ',
  cartPrem: ': retorno alvo de #1, com volatilidade de #2% ao ano. Os três cenários mudam só os juros e a inflação; a faixa de cada um é o retorno ao ano menos e mais 1,65 vezes a volatilidade.', jurosBaixa: 'Juros para baixo', jurosAlta: 'Juros para cima', infBaixa: 'Inflação para baixo', infAlta: 'Inflação para cima', faixaTit: 'Faixa da carteira (−/+ # p.p. ao ano)', faixaA: ' – ', faixaCurta: ', faixa', faixaRB: 'Acima do IPCA, bruto', faixaRL: 'Acima do IPCA, líquido', notaCart: 'Valores brutos, antes do IR (os valores líquidos estão nos cartões). Cada linha é um cenário de juros e inflação (percentis 5, 50 e 95 de mil trajetórias) e a sombra em volta é a faixa da carteira: o retorno ao ano menos e mais 1,65 vezes a volatilidade informada.', pdfAlvo: 'Retorno alvo', pdfVol: 'Volatilidade ao ano',
  realB: 'Acima da inflação (bruto, ao ano)', realL: 'Acima da inflação (líquido, ao ano)',
  semAtivos: 'Adicione ao menos um ativo com valor para ver a carteira.', semPeriodo: 'Escolha um período de backtest, de simulação ou os dois.',
  inicioTarde: 'O backtest começa em #: é quando começa o histórico de $.',
  parou: ': renda fixa calculada até o fim de ', fundoAte: ': dados até ', fundoMensal: ' (os informes dos fundos saem com atraso; o último valor foi mantido até hoje).',
  fundoZero: ': a CVM não informa variação de cota para este fundo (rentabilidade de 0% em todos os meses). O valor entra na carteira, mas sem rendimento; para dar uma taxa a ele, lance como renda fixa (% do CDI, CDI + ou prefixado).',
  rhoFundo: ': na simulação rende o CDI × #% (média dos últimos 12 meses do fundo).',
  semFaixa: 'Sem histórico suficiente para a faixa de incerteza dos ativos de renda variável.',
  faixaIndep: 'A faixa trata os ativos de renda variável como independentes, porque não há 24 meses de histórico em comum.',
  nota: 'Valores brutos, antes do IR (os valores líquidos estão nos cartões e na tabela). Linhas tracejadas: simulação nos cenários pessimista, base e otimista.',
  falhaDados: 'Não foi possível carregar os dados. Tente recarregar a página.', add: 'Adicionar ativo', cdiRef: '100% do CDI'};
const MAX_LINHAS = 12;
const ymDe = d => Math.floor(d / 100);
const somaYM = (m, k) => { const t = Math.floor(m / 100) * 12 + (m % 100 - 1) + k; return Math.floor(t / 12) * 100 + t % 12 + 1; };
const difYM = (a, b) => (Math.floor(b / 100) - Math.floor(a / 100)) * 12 + (b % 100 - a % 100);
const FIM_MES = new Map(); for (let i = 0; i < T.length; i++) FIM_MES.set(ymDe(T[i]), i);
const CDI_MES = new Map(); for (let i = 0; i < N; i++) CDI_MES.set(ymDe(T[i]), (CDI_MES.get(ymDe(T[i])) || 1) * (1 + S.cdi[i] / 100));
const HOJE_YM = ymDe(T[HOJE]);
const norm = s => String(s).normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();
const lerValor = s => { const v = parseFloat(String(s).replace(/[^\d,]/g, '').replace(',', '.')); return isNaN(v) ? 0 : v; };

const TIPOS_RF = ['pcdi', 'pre', 'cdimais', 'ipca', 'igpm', 'dolar', 'selic', 'poup'];
const KINDS = [['rf', TXT.kRF], ['fundo', TXT.kFundo], ['bolsa', TXT.kBolsa], ['indice', TXT.kIndice]];
const MAX_BT = 120;  // meses de backtest (10 anos)
let modoPct = false, totalPct = 350000;
let modoCart = false;
const cart = {id: 0, kind: 'rf', cart: true, nome: '', tipo: 'cdimais', taxa: 1, vol: 1.25, valor: 500000, isento: false, ir: '15', cor: 1, s: null};
const ALVO_PADRAO = {pcdi: 100, cdimais: 1, ipca: 5};
const alvoTxt = l => l.tipo === 'pcdi' ? fmtN(l.taxa, l.taxa % 1 ? 2 : 0) + TXT.taxaPcdi : (l.tipo === 'ipca' ? 'IPCA + ' : 'CDI + ') + fmtN(l.taxa, 2) + '%';
const ipcaTxt = r => 'IPCA ' + (r < 0 ? '− ' : '+ ') + fmtN(Math.abs(r) * 100, 2) + '%';
let linhas = [], prox = 1, nbtM = 60, fimD = A.deslocaMes(T[HOJE], 36), mostrarAtivos = false, metodo = 'mc', tmrCalc = 0;
const agendar = () => { clearTimeout(tmrCalc); tmrCalc = setTimeout(recalcular, 250); };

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
  p.then(s => { if (!s) throw new Error(l.kind); l.s = s; if (l.kind === 'bolsa' && s.k === 'FII' && l.ir === '15') l.ir = '20'; l.premio = premioPadrao(s); desenharLista(); recalcular(); })
    .catch(() => { l.erro = true; recalcular(); });
}

const BEN = {br: null, mu: null, pronto: false, carregando: false};
function carregarBench() {
  if (BEN.pronto || BEN.carregando) return; BEN.carregando = true;
  Promise.all([carregar('/simulador/acoes.json'), carregar('/simulador/indices.json')]).then(([a, i]) => { BEN.br = a.a.BOVA11; BEN.mu = i.x.SP500; BEN.pronto = !!(BEN.br && BEN.mu); BEN.carregando = false; recalcular(); })
    .catch(() => { BEN.carregando = false; });
}

// ---------- estatística dos ativos ----------
const desvio = a => { if (a.length < 2) return 0; const mu = a.reduce((t, x) => t + x, 0) / a.length; return Math.sqrt(a.reduce((t, x) => t + (x - mu) * (x - mu), 0) / (a.length - 1)); };
const fimDados = s => Math.min(ultimoYM(s), somaYM(HOJE_YM, -1));
function excessos(s) {  // excesso mensal sobre o CDI, mês a mês, dos últimos 120 meses completos
  const mapa = new Map(), fim = fimDados(s);
  for (let m = Math.max(somaYM(s.i, 1), somaYM(fim, -119)); m <= fim; m = somaYM(m, 1)) {
    const a = nivel(s, somaYM(m, -1)), b = nivel(s, m), c = CDI_MES.get(m);
    if (a > 0 && b > 0 && c) mapa.set(m, (b / a) / c - 1);
  }
  return mapa;
}
function premioPadrao(s) {  // excesso anualizado sobre o CDI, limitado a [-3%, +5%]; sem 36 meses de histórico, 0
  const e = excessos(s); if (e.size < 36) return 0;
  let prod = 1; e.forEach(x => { prod *= 1 + x; });
  return Math.max(-3, Math.min(5, (Math.pow(prod, 12 / e.size) - 1) * 100));
}
function volAnual(s) {  // desvio-padrão dos retornos mensais (log), anualizado; sem 6 meses, 20%
  const r = [], fim = fimDados(s);
  for (let m = Math.max(somaYM(s.i, 1), somaYM(fim, -119)); m <= fim; m = somaYM(m, 1)) { const a = nivel(s, somaYM(m, -1)), b = nivel(s, m); if (a > 0 && b > 0) r.push(Math.log(b / a)); }
  return r.length >= 6 ? desvio(r) * Math.sqrt(12) : 0.2;
}
function janelas12(s) {  // retorno de 12 meses (e % do CDI) das janelas que terminam em cada mês dos últimos 120 meses
  const fim = fimDados(s), out = [];
  for (let m = Math.max(somaYM(s.i, 12), somaYM(fim, -119)); m <= fim; m = somaYM(m, 1)) {
    const a = nivel(s, somaYM(m, -12)), b = nivel(s, m); let c = 1;
    for (let j = 0; j < 12; j++) c *= CDI_MES.get(somaYM(m, -j)) || 1;
    if (a > 0 && b > 0) out.push({ret: b / a - 1, rho: c - 1 > 0.02 ? (b / a - 1) / (c - 1) : null});
  }
  return out;
}
const limita = (x, a, b) => Math.max(a, Math.min(b, x));
function rhoCdi(s) {  // % do CDI do fundo nos últimos 12 meses completos
  const fim = fimDados(s); let a = 1, c = 1, n = 0;
  for (let m = somaYM(fim, -11); m <= fim; m = somaYM(m, 1)) { if (m <= s.i) continue; a *= nivel(s, m) / nivel(s, somaYM(m, -1)); c *= CDI_MES.get(m) || 1; n++; }
  return n >= 6 && c > 1 ? limita((a - 1) / (c - 1), 0, 2.5) : null;
}
const ehRF = l => l.kind === 'fundo' && l.fundo && (l.fundo.t === 'FIDC' || /renda fixa/i.test(l.fundo.c || ''));
// desvio-padrão histórico da variação, em 12 meses, do acumulado de 12 meses do CDI e do IPCA (choque dos cenários de juros e inflação)
const CHOQUE = (() => {
  const sd = mp => { const ms = Object.keys(mp).map(Number).sort((a, b) => a - b).filter(m => m < HOJE_YM), r12 = {}, d = [], dm = {};
    ms.forEach(m => { let p = 1; for (let j = 0; j < 12; j++) { const f = mp[somaYM(m, -j)]; if (f == null) { p = null; break; } p *= f; } if (p != null) r12[m] = p - 1; });
    Object.keys(r12).forEach(m => { const a = r12[somaYM(+m, -12)]; if (a != null && +m >= somaYM(HOJE_YM, -120)) { d.push(r12[m] - a); dm[m] = r12[m] - a; } });
    return {sd: d.length >= 24 ? desvio(d) : 0.02, dm}; };  // últimos 10 anos
  const cdi = {}; CDI_MES.forEach((v, m) => { cdi[m] = v; });
  const ip = {}, y = +S.ipca.ini.slice(0, 4), mo = +S.ipca.ini.slice(5, 7);
  S.ipca.v.forEach((v, i) => { const t = y * 12 + mo - 1 + i; ip[Math.floor(t / 12) * 100 + t % 12 + 1] = 1 + v / 100; });
  const A1 = sd(cdi), B1 = sd(ip), ks = Object.keys(A1.dm).filter(m => B1.dm[m] != null);
  let corr = 0.3;  // correlação entre as variações de 12 meses do CDI e do IPCA
  if (ks.length >= 24) { const xa = ks.map(m => A1.dm[m]), xb = ks.map(m => B1.dm[m]), ma = xa.reduce((t, v) => t + v, 0) / xa.length, mb = xb.reduce((t, v) => t + v, 0) / xb.length;
    const cv = xa.reduce((t, v, i) => t + (v - ma) * (xb[i] - mb), 0), va = xa.reduce((t, v) => t + (v - ma) * (v - ma), 0), vb = xb.reduce((t, v) => t + (v - mb) * (v - mb), 0);
    if (va > 0 && vb > 0) corr = cv / Math.sqrt(va * vb); }
  return {cdi: A1.sd, ipca: B1.sd, corr: Math.max(-0.95, Math.min(0.95, corr))};
})();

// dólar: variação mensal (log) da PTAX de venda nos últimos 10 anos; o desvio anualizado é o choque dos cenários de Dólar +
const DOL = (() => { const r = {}, av = [];
  for (let m = somaYM(HOJE_YM, -120); m < HOJE_YM; m = somaYM(m, 1)) { const a = FIM_MES.get(somaYM(m, -1)), b = FIM_MES.get(m);
    if (a != null && b != null && b < N && S.ptax[a] > 0 && S.ptax[b] > 0) { const v = Math.log(S.ptax[b] / S.ptax[a]); r[m] = v; av.push(v); } }
  return {r, av, mu: av.length ? av.reduce((t, x) => t + x, 0) / av.length : 0, vol: av.length >= 12 ? desvio(av) * Math.sqrt(12) : 0.15}; })();

// ---------- IR ----------
// prazo em anos pelo calendário (aniversários): exatamente 1 ano entre 16/12/2026 e 16/12/2027, mesmo com feriados ou ano bissexto; os "ao ano" usam 252 dias úteis por ano sobre esse prazo
const anosEntre = (a, b) => { const d = x => new Date(Math.floor(x / 10000), Math.floor(x / 100) % 100 - 1, x % 100), A0 = d(a), B0 = d(b), an = n => new Date(A0.getFullYear() + n, A0.getMonth(), A0.getDate());
  let y = B0.getFullYear() - A0.getFullYear(); while (y > 0 && an(y) > B0) y--; const i0 = an(y), i1 = an(y + 1); return y + (B0 - i0) / (i1 - i0); };
const duEq = (iA, iB) => anosEntre(T[iA], T[iB]) * 252;
const irAliq = (ir, dc) => ir === 'reg' ? aliquota(dc) : ir === 'isento' ? 0 : +ir / 100;
const irDe = l => l.kind === 'rf' ? (l.isento || l.tipo === 'poup' ? 'isento' : 'reg') : l.ir;
const liquido = (v, v0, ir, dc) => v > v0 ? v0 + (v - v0) * (1 - irAliq(ir, dc)) : v;

// ---------- Monte Carlo: mil trajetórias mensais; cada uma sorteia juros, inflação e meses do histórico, o mesmo mês para todos os ativos ----------
function mulberry32(a) { return () => { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
const MC_N = 1000, MC_BLOCO = 3, MC_PHI = 0.85;
function monteCarlo(c) {
  const {ativos, gi, kH, K, dc, cdiR, rampa, expo, esc, ipcaPasso} = c, bmc = c.bm;
  const Ib = new Float64Array(MC_N).fill(1);  // IPCA acumulado de cada trajetória
  const NS = MC_N, T = K - 1 - kH, rnd = mulberry32(20261217);
  const nrm = () => { let u = 0; while (u === 0) u = rnd(); return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * rnd()); };
  const MESES = []; for (let m = somaYM(HOJE_YM, -120); m < HOJE_YM; m = somaYM(m, 1)) MESES.push(m);
  const NM = MESES.length, RHO = CHOQUE.corr, SQR = Math.sqrt(1 - RHO * RHO), SQP = Math.sqrt(1 - MC_PHI * MC_PHI);
  const du = [0], rb = [0], rk = [1], raiz = [0], rmp = [0];
  for (let k = 1; k < K; k++) { du.push(gi[k] - gi[k - 1]); raiz.push(Math.sqrt(du[k] / 21)); if (k > kH) { rk.push(cdiR(k)); rb.push(Math.pow(rk[k], 252 / du[k]) - 1); rmp.push(rampa(k)); } else { rk.push(1); rb.push(0); rmp.push(0); } }
  const mods = ativos.map(a => {
    const m = a.modelo, s = a.l.s, o = {m, a, al: gi.map((_, k) => irAliq(a.ir, dc[k])), gf: gi.map((_, k) => a.ir === 'isento' ? 1 / (1 - (a.l.kind === 'rf' ? aliquota(dc[k]) : 0.15)) : 1)};
    if (m.t === 'rf') { o.vc = a.l.cart ? a.l.vol / 100 / Math.sqrt(12) : 0; o.rr = gi.map((_, k) => k > 0 ? m.base[k] / m.base[k - 1] : 1); o.ix = a.l.tipo === 'ipca' || a.l.tipo === 'igpm' ? 'i' : a.l.tipo === 'dolar' ? 'd' : expo[a.l.tipo] ? 'c' : 'n'; o.ex = expo[a.l.tipo] ? expo[a.l.tipo](a.l) : 1;
      if (o.ix === 'd') { o.ys = new Float64Array(NM).fill(NaN); MESES.forEach((mm, i) => { if (DOL.r[mm] != null) o.ys[i] = DOL.r[mm]; }); o.av = DOL.av; o.mu = DOL.mu; o.param = DOL.av.length < 12; o.sig = DOL.vol / Math.sqrt(12); }
      return o; }
    const f = m.t === 'rv' ? (x, y, cc) => Math.log(y / x / cc) : m.t === 'fundo' ? (x, y) => Math.log(y / x) : (x, y, cc) => Math.log(y / x / (1 + m.rho * (cc - 1)));
    const ys = new Float64Array(NM).fill(NaN), av = [];
    MESES.forEach((mm, i) => { if (mm <= s.i || mm > ultimoYM(s)) return; const x = nivel(s, somaYM(mm, -1)), y = nivel(s, mm), cc = CDI_MES.get(mm);
      if (x > 0 && y > 0 && cc) { const v = f(x, y, cc); if (isFinite(v)) { ys[i] = v; av.push(v); } } });
    o.ys = ys; o.av = av; o.mu = av.length ? av.reduce((t, x) => t + x, 0) / av.length : 0;
    o.param = av.length < 12; o.sig = av.length >= 6 ? desvio(av) : m.t === 'rffund' ? 0 : volAnual(s) / Math.sqrt(12);
    const cr = m.t === 'rv' ? 1 + m.erp / 100 : 1 + (m.g || 0);
    o.pw = gi.map((_, k) => k > kH ? Math.pow(cr, du[k] / 252) : 1);
    return o;
  });
  const rvMod = (sr, erp) => {  // modelo de renda variável para um índice do benchmark (o mesmo dos ativos de bolsa)
    const ys = new Float64Array(NM).fill(NaN), av = [];
    MESES.forEach((mm, i) => { if (mm <= sr.i || mm > ultimoYM(sr)) return; const x = nivel(sr, somaYM(mm, -1)), y = nivel(sr, mm), cc = CDI_MES.get(mm);
      if (x > 0 && y > 0 && cc) { const v = Math.log(y / x / cc); if (isFinite(v)) { ys[i] = v; av.push(v); } } });
    const o = {ys, av, mu: av.length ? av.reduce((t, x) => t + x, 0) / av.length : 0, pw: gi.map((_, k) => k > kH ? Math.pow(1 + erp / 100, du[k] / 252) : 1)};
    o.param = av.length < 12; o.sig = av.length >= 6 ? desvio(av) : volAnual(sr) / Math.sqrt(12); return o;
  };
  const hid = !bmc ? [] : [[bmc.w.br, bmc.sBr], [bmc.w.mu, bmc.sMu]].filter(x => x[0] > 0 && x[1]).map(([w, sr]) => ({w, o: rvMod(sr, premioPadrao(sr))}));
  const BMt = new Float32Array(bmc ? NS * K : 0);
  const Bt = new Float32Array(NS * K), Nt = new Float32Array(NS * K), Ba = ativos.map(() => new Float32Array(NS * K));
  // carteira pronta: os três cenários vêm só de juros e inflação (sem a vol, que vira a faixa); risco e probabilidades usam as trajetórias com a vol
  const soJuros = mods.length === 1 && !!mods[0].a.l.cart, Sn = soJuros ? new Float32Array(NS * K) : Nt, Sb = soJuros ? Ba[0] : Bt;
  const Gt = new Float32Array(NS * K), Sg = soJuros ? new Float32Array(NS * K) : Gt;
  const dds = [], cum = new Float64Array(NS), vols = [], volsG = [], Ct = new Float32Array(NS * K), cdiP = new Float64Array(K), mC = new Float64Array(K), mI = new Float64Array(K), idx = new Int32Array(T), B0 = ativos.reduce((t, a) => t + a.V.base[0], 0), N0 = B0;  // a simulação parte do valor aplicado, não do resultado do backtest
  for (let j = 0; j < NS; j++) {
    const o0 = j * K;
    let xc = nrm(), xi = RHO * xc + SQR * nrm(), cu = 1;
    for (let k = kH + 1; k < K; k++) {
      const ec = nrm(), ei = RHO * ec + SQR * nrm(); xc = MC_PHI * xc + SQP * ec; xi = MC_PHI * xi + SQP * ei;
      cdiP[k] = Math.pow(1 + Math.max(0, rb[k] + CHOQUE.cdi * rmp[k] * xc), du[k] / 252); cu *= cdiP[k]; Ct[o0 + k] = cu; mC[k] = cdiP[k] / rk[k];
      mI[k] = Math.pow(Math.max(0.5, 1 + CHOQUE.ipca * rmp[k] * xi), du[k] / 252);
    }
    cum[j] = cu;
    for (let k = kH + 1; k < K; k++) Ib[j] *= ipcaPasso[k] * mI[k];
    for (let t = 0; t < T;) { const ini = Math.floor(rnd() * (NM - MC_BLOCO + 1)); for (let b = 0; b < MC_BLOCO && t < T; b++, t++) idx[t] = ini + b; }
    mods.forEach((o, ai) => {
      const V = o.a.V.base, arr = Ba[ai], m = o.m; let v = V[0], c = V[0];
      for (let k = kH + 1; k < K; k++) {
        if (m.t === 'rf') {
          let mul = o.ix === 'i' ? mI[k] : o.ix === 'c' ? Math.pow(mC[k], o.ex) : 1;
          if (o.ix === 'd') { let y = o.ys[idx[k - kH - 1]]; if (o.param) y = o.sig * nrm(); else { if (y !== y) y = o.av[Math.floor(rnd() * o.av.length)]; y -= o.mu; } mul = Math.exp(y * raiz[k]); }
          if (soJuros) c *= o.rr[k] * mul;
          if (o.vc) mul *= Math.exp(o.vc * raiz[k] * nrm());
          v *= o.rr[k] * mul;
        }
        else {
          let y = o.ys[idx[k - kH - 1]];
          if (o.param) y = o.sig * nrm(); else { if (y !== y) y = o.av[Math.floor(rnd() * o.av.length)]; y -= o.mu; }
          const sh = Math.exp(y * raiz[k]);
          v *= m.t === 'rv' ? cdiP[k] * o.pw[k] * sh : m.t === 'fundo' ? o.pw[k] * sh : (1 + m.rho * (cdiP[k] - 1)) * sh;
        }
        arr[o0 + k] = soJuros ? c : v;
        if (soJuros) { Sg[o0 + k] = c > V[0] ? V[0] + (c - V[0]) * o.gf[k] : c; Sn[o0 + k] = c > V[0] ? V[0] + (c - V[0]) * (1 - o.al[k]) : c; }
        Bt[o0 + k] += v; Gt[o0 + k] += v > V[0] ? V[0] + (v - V[0]) * o.gf[k] : v; Nt[o0 + k] += v > V[0] ? V[0] + (v - V[0]) * (1 - o.al[k]) : v;
      }
    });
    { let pkv = B0, dm = 0; for (let k = kH + 1; k < K; k++) { const v = Bt[o0 + k]; if (v > pkv) pkv = v; const d = 1 - v / pkv; if (d > dm) dm = d; } dds.push(dm); }
    if (bmc) {
      let bv = B0; BMt[o0 + kH] = B0;
      for (let k = kH + 1; k < K; k++) {
        let f = bmc.w.cdi * cdiP[k];
        hid.forEach(h => { const o = h.o; let y = o.ys[idx[k - kH - 1]]; if (o.param) y = o.sig * nrm(); else { if (y !== y) y = o.av[Math.floor(rnd() * o.av.length)]; y -= o.mu; }
          f += h.w * cdiP[k] * o.pw[k] * Math.exp(y * raiz[k]); });
        bv *= f; BMt[o0 + k] = bv;
      }
    }
    if (T >= 6) { const z = []; for (let k = kH + 1; k < K; k++) z.push((Bt[o0 + k] / (k === kH + 1 ? B0 : Bt[o0 + k - 1]) - 1) / raiz[k]); vols.push(desvio(z) * Math.sqrt(12)); const zg = []; for (let k = kH + 1; k < K; k++) zg.push((Gt[o0 + k] / (k === kH + 1 ? B0 : Gt[o0 + k - 1]) - 1) / raiz[k]); volsG.push(desvio(zg) * Math.sqrt(12)); }
  }
  const col = new Float64Array(NS);
  const pc = (arr, k, ps) => { for (let j = 0; j < NS; j++) col[j] = arr[j * K + k]; col.sort(); return ps.map(p => { const x = p * (NS - 1), i = Math.floor(x); return col[i] + (col[Math.min(i + 1, NS - 1)] - col[i]) * (x - i); }); };
  const preB = esc.base.B.slice(0, kH + 1), preN = esc.base.N.slice(0, kH + 1), nova = () => ({B: preB.slice(), N: preN.slice()});
  const out = {pess: nova(), base: nova(), otim: nova()}, f2 = {lo: preB.slice(), hi: preB.slice()}, IB = {pess: 0, base: 2, otim: 4}, IN = {pess: 0, base: 1, otim: 2};
  for (let k = kH + 1; k < K; k++) {
    const b = pc(Sb, k, [0.05, 0.25, 0.5, 0.75, 0.95]), n = pc(Sn, k, [0.05, 0.5, 0.95]);
    ESC.forEach(e => { out[e].B.push(b[IB[e]]); out[e].N.push(n[IN[e]]); }); f2.lo.push(b[1]); f2.hi.push(b[3]);
  }
  ESC.forEach(e => { esc[e] = out[e]; });
  mods.forEach((o, ai) => {
    const a = o.a, pre = a.V.base.slice(0, kH + 1), vs = {pess: pre.slice(), base: pre.slice(), otim: pre.slice()};
    for (let k = kH + 1; k < K; k++) { const q = pc(Ba[ai], k, [0.05, 0.5, 0.95]); vs.pess.push(q[0]); vs.base.push(q[1]); vs.otim.push(q[2]); }
    a.V = vs; a.N = {}; ESC.forEach(e => { a.N[e] = vs[e].map((v, k) => liquido(v, vs[e][0], a.ir, dc[k])); });
    a.p5 = liquido(pc(Ba[ai], K - 1, [0.05])[0], vs.base[0], a.ir, dc[K - 1]);
  });
  let bate = 0, perde = 0;
  for (let j = 0; j < NS; j++) { if (Bt[j * K + K - 1] / B0 > cum[j]) bate++; if (Nt[j * K + K - 1] < N0) perde++; }
  volsG.sort((x, y) => x - y); let volG = volsG.length ? volsG[volsG.length >> 1] : null; if (volG != null && volG < 0.005) volG = null;
  vols.sort((x, y) => x - y); let vol = vols.length ? vols[vols.length >> 1] : null; if (vol != null && vol < 0.005) vol = null;
  const prem = [TXT.mcJuros.replace('#1', fmtN(CHOQUE.cdi * 100, 1)).replace('#2', fmtN(CHOQUE.ipca * 100, 1)).replace('#3', fmtN(RHO, 2))];
  mods.forEach(o => {
    if (o.m.t === 'rf') { if (o.a.l.cart) prem.push(nomeLinha(o.a.l) + TXT.cartPrem.replace('#1', alvoTxt(o.a.l)).replace('#2', fmtN(o.a.l.vol, 2))); if (o.ix === 'd') prem.push(nomeLinha(o.a.l) + TXT.mcDolar.replace('#1', fmtN(S.ptax[HOJE], 4)).replace('#2', fmtN(DOL.vol * 100, 1))); return; }
    const n = nomeLinha(o.a.l), t = o.m.t === 'rv' ? TXT.mcRV.replace('#1', fmtN(o.m.erp, 1)) : o.m.t === 'rffund' ? TXT.mcRF.replace('#1', fmtN(o.m.rho * 100, 0)) : TXT.mcFundo.replace('#1', fmtN(o.m.g * 100, 1));
    prem.push(n + t + (o.param ? TXT.mcCurto.replace('#1', fmtN(o.sig * Math.sqrt(12) * 100, 1)) : '.'));
  });
  const cauda = k => {  // VaR e CVaR a 5% do valor líquido, em relação ao de hoje
    for (let j = 0; j < NS; j++) col[j] = Nt[j * K + k]; col.sort();
    const x = 0.05 * (NS - 1), i0 = Math.floor(x), p5 = col[i0] + (col[Math.min(i0 + 1, NS - 1)] - col[i0]) * (x - i0), nn = Math.ceil(0.05 * NS); let sm = 0; for (let i = 0; i < nn; i++) sm += col[i];
    return {v: N0 - p5, c: N0 - sm / nn, p: p5 / N0 - 1, m: sm / nn / N0 - 1};
  };
  let k1 = -1, bd = Infinity; for (let k = kH + 1; k < K; k++) { const d = Math.abs(gi[k] - gi[kH] - 252); if (d < bd) { bd = d; k1 = k; } }
  dds.sort((x, y) => x - y);
  const rowsR = [];
  if (K - 1 > kH + 1 && gi[kH + 1] - gi[kH] <= 25) rowsR.push(Object.assign({id: 'm'}, cauda(kH + 1)));
  if (k1 > kH + 1 && k1 < K - 1 && bd < 12) rowsR.push(Object.assign({id: 'a'}, cauda(k1)));
  rowsR.push(Object.assign({id: 'f'}, cauda(K - 1)));
  const risco = {rows: rowsR, ddMed: dds[dds.length >> 1], ddP95: dds[Math.floor(0.95 * (dds.length - 1))], N0};
  let bm = null;
  if (bmc) {
    const duT = gi[K - 1] - gi[kH], difs = [], irs = [], tes = [], md = a => a.length ? a.sort((x, y) => x - y)[a.length >> 1] : null; let bt = 0;
    for (let j = 0; j < NS; j++) {
      const o0 = j * K, bp = Bt[o0 + K - 1], bb = BMt[o0 + K - 1]; if (bp > bb) bt++;
      const rp = Math.pow(bp / B0, 252 / duT) - 1, rbm = Math.pow(bb / B0, 252 / duT) - 1; difs.push(rp - rbm);
      if (T >= 6) { const z = []; for (let k = kH + 1; k < K; k++) z.push(((Bt[o0 + k] / (k === kH + 1 ? B0 : Bt[o0 + k - 1])) - (BMt[o0 + k] / BMt[o0 + k - 1])) / raiz[k]);
        const te = desvio(z) * Math.sqrt(12); if (te >= 0.002) { irs.push((rp - rbm) / te); tes.push(te); } }
    }
    const med = new Array(K).fill(null); med[kH] = B0; for (let k = kH + 1; k < K; k++) med[k] = pc(BMt, k, [0.5])[0];
    bm = {pBate: bt / NS, dif: md(difs), ir: md(irs), te: md(tes), med};
  }
  const cs = Float64Array.from(cum).sort(), qc = p => cs[Math.min(NS - 1, Math.floor(p * (NS - 1)))], cdiPct = {pess: qc(0.05), base: qc(0.5), otim: qc(0.95)};  // CDI acumulado nas trajetórias: cada cenário se compara com o CDI do próprio percentil
  const cdiSer = {pess: [], base: [], otim: []}; for (let k = 0; k < K; k++) { if (k <= kH) { ESC.forEach(e => cdiSer[e].push(1)); continue; } const q = pc(Ct, k, [0.05, 0.5, 0.95]); cdiSer.pess.push(q[0]); cdiSer.base.push(q[1]); cdiSer.otim.push(q[2]); }
  const realQ = arr => { const x = new Float64Array(NS), du = gi[K - 1] - gi[kH]; for (let j = 0; j < NS; j++) x[j] = Math.pow(arr[j * K + K - 1] / B0 / Ib[j], 252 / du) - 1; x.sort();
    return [0.05, 0.5, 0.95].map(p => { const h = p * (NS - 1), i = Math.floor(h); return x[i] + (x[Math.min(i + 1, NS - 1)] - x[i]) * (h - i); }); };
  const rB = realQ(Sg), rL = realQ(Sn), real = {pess: {b: rB[0], l: rL[0]}, base: {b: rB[1], l: rL[1]}, otim: {b: rB[2], l: rL[2]}};
  return {real, prem, cdiPct, cdiSer, volG, faixa2: f2, n: NS, pBate: bate / NS, pPerde: perde / NS, p5: pc(Nt, K - 1, [0.05])[0], vol, bm, risco};
}

// ---------- simulação: três cenários por ativo (pessimista, base, otimista), somados pelo peso de cada um ----------
const ESC = ['pess', 'base', 'otim'], SINAL = {pess: -1, base: 0, otim: 1};
const IDX_RF = ['IRFM', 'IMAB5', 'IMAB5M', 'IMAB', 'IMAS', 'IDADI', 'IDAIPCA'];
const ETF_RF = ['FIXA11', 'IMAB11', 'IRFM11', 'B5P211'], ETF_MUNDO = ['IVVB11', 'SPXI11', 'NASD11', 'WRLD11', 'ACWI11', 'XINA11', 'GOLD11', 'HASH11'], IDX_MUNDO = ['SP500', 'OURO'];
const grupoBench = l => l.kind === 'rf' || (l.kind === 'indice' && IDX_RF.includes(l.indice)) || (l.kind === 'bolsa' && ETF_RF.includes(l.bolsa)) ? 'rf'
  : l.kind === 'fundo' || (l.kind === 'indice' && l.indice === 'IHFA') ? 'fundo'
  : (l.kind === 'indice' && IDX_MUNDO.includes(l.indice)) || (l.kind === 'bolsa' && ETF_MUNDO.includes(l.bolsa)) ? 'mu' : 'br';
const classeDe = l => l.kind === 'rf' || (l.kind === 'indice' && IDX_RF.includes(l.indice)) ? 'rf' : l.kind === 'fundo' || (l.kind === 'indice' && l.indice === 'IHFA') ? 'fundo' : 'rv';
function simular() {
  const prontos = (modoCart ? [cart] : linhas).filter(l => l.valor > 0 && (l.kind === 'rf' || l.s));
  const nbt = modoCart ? 0 : nbtM, met = modoCart ? 'mc' : metodo;  // carteira pronta: só simulação, por Monte Carlo
  const avisos = [], premissas = [];
  if (!prontos.length) return {vazio: true, avisos};
  const temProj = fimD > T[HOJE] && !!P();
  const iHoje = HOJE;
  let ymIni = nbt > 0 ? somaYM(HOJE_YM, -nbt) : HOJE_YM;
  prontos.forEach(l => { if (l.s && l.s.i > ymIni) { ymIni = l.s.i; avisos.push(TXT.inicioTarde.replace('#', mesTxt(ymIni)).replace('$', nomeLinha(l))); } });
  const comBt = nbt > 0 && ymIni < HOJE_YM;
  const i0 = comBt ? FIM_MES.get(ymIni) : iHoje;
  const iEnd = temProj ? Math.min(LIM, idx(fimD)) : iHoje;
  if (i0 >= iEnd && !comBt) return {vazio: true, avisos, semPeriodo: true};
  const gi = [];
  if (comBt) for (let m = ymIni; m < HOJE_YM; m = somaYM(m, 1)) gi.push(FIM_MES.get(m));
  gi.push(iHoje);
  if (iEnd > iHoje) { for (let m = HOJE_YM; ; m = somaYM(m, 1)) { const i = FIM_MES.get(m); if (i === undefined || i > iEnd) break; if (i > gi[gi.length - 1]) gi.push(i); }
    if (gi[gi.length - 1] < iEnd) gi.push(iEnd); }
  const kH = gi.indexOf(iHoje), K = gi.length;
  const dc = gi.map((i, k) => diasCorridos(T[k > kH ? iHoje : i0], T[i]));  // IR: no backtest conta do início; na projeção, de hoje (parte do valor aplicado)
  const cdiH = iEnd > iHoje ? calcular({tipo: 'pcdi', taxa: 100}, iHoje, iEnd, T[iHoje], T[iEnd]).f : [1];
  const cdiR = k => cdiH[gi[k] - iHoje] / cdiH[gi[k - 1] - iHoje];
  const anualU = (a, b, du) => du > 0 && a > 0 ? Math.pow(b / a, 252 / du) - 1 : 0;
  // passo do CDI e multiplicadores de cada cenário em relação ao base (juros: choque que cresce até 12 meses; inflação idem)
  const rampa = k => limita(((gi[k - 1] + gi[k]) / 2 - iHoje) / 252, 0, 1);
  const cdiPasso = {}, mCdi = {}, mIpca = {};
  ESC.forEach(e => { cdiPasso[e] = [null]; mCdi[e] = [1]; mIpca[e] = [1]; });
  for (let k = 1; k < K; k++) {
    if (gi[k] <= iHoje) { ESC.forEach(e => { cdiPasso[e].push(1); mCdi[e].push(1); mIpca[e].push(1); }); continue; }
    const du = gi[k] - gi[k - 1], rb = Math.pow(cdiR(k), 252 / du) - 1;
    ESC.forEach(e => { const r = Math.max(0, rb + SINAL[e] * CHOQUE.cdi * rampa(k));
      cdiPasso[e].push(Math.pow(1 + r, du / 252)); mCdi[e].push(cdiPasso[e][k] / cdiR(k));
      mIpca[e].push(Math.pow(Math.max(0.5, 1 + SINAL[e] * CHOQUE.ipca * rampa(k)), du / 252)); });
  }
  const expo = {pcdi: l => l.taxa / 100, cdimais: () => 1, selic: () => 1, poup: () => 0.7};
  const ativos = prontos.map(l => {
    const a = {l, V: {}, ir: irDe(l)}, base = [];
    if (l.kind === 'rf') {
      const r = calcular({tipo: l.tipo, taxa: l.taxa}, i0, iEnd, T[i0], T[iEnd]), ult = r.f.length - 1;
      const ext = l.tipo === 'dolar' ? Math.pow(1 + l.taxa / 100, 1 / 252) : 1;  // Dólar +: sem projeção do câmbio, o dólar fica na última PTAX e a taxa contratada segue rendendo
      gi.forEach(i => base.push(l.valor * r.f[Math.min(i - i0, ult)] * Math.pow(ext, Math.max(0, i - i0 - ult))));
      if (l.tipo === 'dolar') premissas.push(nomeLinha(l) + TXT.pDolar.replace('#1', fmtN(S.ptax[HOJE], 4)).replace('#2', fmtN(DOL.vol * 100, 1)));
      if (r.fim < iEnd && l.tipo !== 'dolar') avisos.push(nomeLinha(l) + TXT.parou + mesTxt(ymDe(T[Math.max(r.fim - 1, i0)])) + '.');
      ESC.forEach(e => { const v = base.slice(); for (let k = kH + 1; k < K; k++) {
        const ex = l.tipo === 'ipca' || l.tipo === 'igpm' ? mIpca[e][k] : l.tipo === 'dolar' ? Math.exp(SINAL[e] * DOL.vol * (Math.sqrt(Math.max(0, (gi[k] - iHoje) / 252)) - Math.sqrt(Math.max(0, (gi[k - 1] - iHoje) / 252)))) : expo[l.tipo] ? Math.pow(mCdi[e][k], expo[l.tipo](l)) : 1;
        v[k] = (k === kH + 1 ? v[0] : v[k - 1]) * (base[k] / base[k - 1]) * ex; } a.V[e] = v; });
      a.modelo = {t: 'rf', base};
      return a;
    }
    const s = l.s, ref = comBt ? ymIni : HOJE_YM, b0 = nivel(s, ref), fim = fimDados(s), nMes = difYM(s.i, fim);
    for (let k = 0; k < K; k++) base.push(gi[k] <= iHoje ? l.valor * nivel(s, gi[k] === iHoje ? HOJE_YM : ymDe(T[gi[k]])) / b0 : null);
    if (l.kind === 'fundo' && s.v.length > 12 && s.v.every(x => x === 1)) avisos.push(nomeLinha(l) + TXT.fundoZero);
    if (l.kind === 'fundo' && ultimoYM(s) < somaYM(HOJE_YM, -1)) avisos.push(nomeLinha(l) + TXT.fundoAte + mesTxt(ultimoYM(s)) + TXT.fundoMensal);
    const rho = ehRF(l) ? rhoCdi(s) : null, w = janelas12(s), rhos = w.filter(x => x.rho != null).map(x => x.rho), vol = volAnual(s), n = nomeLinha(l);
    if (rho != null) {  // fundo de renda fixa e FIDC: % do CDI do fundo (base: 12 meses; pior e melhor: janelas de 12 meses) sobre o CDI de cada cenário
      const longo = rhos.length >= 12, r = {pess: longo ? limita(Math.min.apply(null, rhos), 0, 2.5) : rho * 0.6, base: rho, otim: longo ? limita(Math.max.apply(null, rhos), 0, 2.5) : rho * 1.4};
      r.pess = Math.min(r.pess, rho); r.otim = Math.max(r.otim, rho);
      a.modelo = {t: 'rffund', rho};
      premissas.push(n + TXT.pFundoRF.replace('#1', fmtN(r.base * 100, 0)).replace('#2', fmtN(r.pess * 100, 0)).replace('#3', fmtN(r.otim * 100, 0)) + (longo ? '.' : TXT.pCurto));
      ESC.forEach(e => { const v = base.slice(); for (let k = kH + 1; k < K; k++) v[k] = (k === kH + 1 ? v[0] : v[k - 1]) * (1 + r[e] * (cdiPasso[e][k] - 1)); a.V[e] = v; });
    } else if (l.kind === 'fundo' && nMes >= 12) {  // demais fundos: retorno anualizado do fundo; pior e melhor retorno de 12 meses
      const nm = Math.min(36, nMes), g = limita(Math.pow(nivel(s, fim) / nivel(s, somaYM(fim, -nm)), 12 / nm) - 1, -0.3, 0.4), longo = w.length >= 12;
      const rets = w.map(x => x.ret), pior = longo ? limita(Math.min.apply(null, rets), -0.3, 0.4) : g - vol, melhor = longo ? limita(Math.max.apply(null, rets), -0.3, 0.4) : g + vol;
      const gg = {pess: Math.min(pior, g), base: g, otim: Math.max(melhor, g)};
      a.modelo = {t: 'fundo', g};
      premissas.push(n + TXT.pFundo.replace('#1', fmtN(g * 100, 1)).replace('#2', fmtN(gg.pess * 100, 1)).replace('#3', fmtN(gg.otim * 100, 1)) + (longo ? '.' : TXT.pCurtoVol));
      ESC.forEach(e => { const v = base.slice(); for (let k = kH + 1; k < K; k++) v[k] = (k === kH + 1 ? v[0] : v[k - 1]) * Math.pow(1 + gg[e], (gi[k] - gi[k - 1]) / 252); a.V[e] = v; });
    } else {  // ações, FIIs, ETFs, índices: CDI + prêmio histórico; pessimista e otimista a 1 desvio-padrão da volatilidade histórica
      const erp = l.premio || 0, v = base.slice(); a.modelo = {t: 'rv', erp};
      for (let k = kH + 1; k < K; k++) v[k] = (k === kH + 1 ? v[0] : v[k - 1]) * cdiR(k) * Math.pow(1 + erp / 100, (gi[k] - gi[k - 1]) / 252);
      premissas.push(n + TXT.pBolsa.replace('#1', fmtN(erp, 1)).replace('#2', fmtN(vol * 100, 1)) + (difYM(s.i, fim) >= 36 ? '.' : TXT.pCurtoPremio));
      ESC.forEach(e => { a.V[e] = v.map((x, k) => k > kH ? x * Math.exp(SINAL[e] * vol * Math.sqrt((gi[k] - iHoje) / 252)) : x); });
    }
    return a;
  });
  ativos.forEach(a => { a.N = {}; ESC.forEach(e => { a.N[e] = a.V[e].map((v, k) => liquido(v, a.V[e][0], a.ir, dc[k])); }); });
  const soma = (campo, e) => gi.map((_, k) => ativos.reduce((t, a) => t + (campo === 'N' ? a.N[e][k] : a.V[e][k]), 0));
  const esc = {}; ESC.forEach(e => { esc[e] = {N: soma('N', e), B: soma('V', e)}; });
  const total = ativos.reduce((t, a) => t + a.V.base[0], 0);
  // referência: 100% do CDI do mesmo valor total, bruto (comparações sempre em bruto; o líquido só informa a rentabilidade e o valor da carteira)
  const cdiTodo = calcular({tipo: 'pcdi', taxa: 100}, i0, iEnd, T[i0], T[iEnd]).f, ultC = cdiTodo.length - 1;
  const ref = gi.map(i => total * cdiTodo[Math.min(i - i0, ultC)]);  // 100% do CDI, bruto: referência de comparação
  const refHoje = cdiTodo[Math.min(iHoje - i0, ultC)], refSim = gi.map((i, k) => k >= kH ? total * cdiTodo[Math.min(i - i0, ultC)] / refHoje : null);  // na simulação, o CDI recomeça do valor aplicado
  const temIsento = ativos.some(a => a.ir === 'isento'), G = {};
  const ipcaF = calcular({tipo: 'ipca', taxa: 0}, i0, iEnd, T[i0], T[iEnd]).f, ipcaEm = i => ipcaF[Math.min(i - i0, ipcaF.length - 1)];
  const ipcaPasso = gi.map((i, k) => k > 0 ? ipcaEm(i) / ipcaEm(gi[k - 1]) : 1);
  // gross-up: o ativo isento entra, nas comparações com o CDI bruto, pelo retorno tributável equivalente (ganho / (1 - IR); renda fixa pela tabela regressiva e os demais a 15%)
  const montaG = () => {
  ativos.forEach(a => { a.G = {}; ESC.forEach(e => { a.G[e] = a.V[e].map((v, k) => a.ir === 'isento' && v > a.V[e][0] ? a.V[e][0] + (v - a.V[e][0]) / (1 - (a.l.kind === 'rf' ? aliquota(dc[k]) : 0.15)) : v); }); });
  ESC.forEach(e => { G[e] = gi.map((_, k) => ativos.reduce((t, a) => t + a.G[e][k], 0)); });
  };
  montaG();
  // volatilidade da carteira no backtest: retornos do valor bruto, passo a passo, escalonados para o mês e anualizados
  let volBt = null, volGBt = null;
  if (comBt && kH >= 6) { const z = []; for (let k = 1; k <= kH; k++) z.push((esc.base.B[k] / esc.base.B[k - 1] - 1) * Math.sqrt(21 / (gi[k] - gi[k - 1]))); volBt = desvio(z) * Math.sqrt(12); if (volBt < 0.005) volBt = null;
    const zg = []; for (let k = 1; k <= kH; k++) zg.push((G.base[k] / G.base[k - 1] - 1) * Math.sqrt(21 / (gi[k] - gi[k - 1]))); volGBt = desvio(zg) * Math.sqrt(12); if (volGBt < 0.005) volGBt = null; }
  const cdiEsc = {}; if (iEnd > iHoje) ESC.forEach(e => { let c = 1; for (let k = kH + 1; k < K; k++) c *= cdiPasso[e][k]; cdiEsc[e] = anualU(1, c, duEq(iHoje, iEnd)); });
  const refE = {}; ESC.forEach(e => { refE[e] = []; let c = 1; for (let k = 0; k < K; k++) { if (k > kH) c *= cdiPasso[e][k]; refE[e].push(k >= kH ? total * c : null); } });
  const cdiBt = comBt ? anualU(1, cdiTodo[iHoje - i0], duEq(i0, iHoje)) : null, cdiProj = iEnd > iHoje ? anualU(1, cdiH[iEnd - iHoje], duEq(iHoje, iEnd)) : null;
  // benchmark da carteira (backtest): pesos da carteira, CDI para renda fixa e fundos, Ibovespa (BOVA11 ajustado) e S&P 500 em reais para renda variável
  let bench = null;
  if (comBt && kH >= 1 && BEN.pronto && BEN.br.i <= ymIni && BEN.mu.i <= ymIni) {
    const lv = (sr, k) => nivel(sr, k === kH ? HOJE_YM : ymDe(T[gi[k]]));
    const gr = {rf: [], fundo: [], br: [], mu: []}; ativos.forEach(a => gr[grupoBench(a.l)].push(a));
    const v0g = id => gr[id].reduce((t, a) => t + a.V.base[0], 0), vHg = id => gr[id].reduce((t, a) => t + a.V.base[kH], 0);
    const w = {cdi: (v0g('rf') + v0g('fundo')) / total, br: v0g('br') / total, mu: v0g('mu') / total};
    const lc = k => cdiTodo[Math.min(gi[k] - i0, ultC)], duB = duEq(gi[0], gi[kH]), an = (x, y) => x > 0 && y > 0 ? Math.pow(y / x, 252 / duB) - 1 : 0;
    const bv = [total], ex = [];
    for (let k = 1; k <= kH; k++) {
      const rb = w.cdi * (lc(k) / lc(k - 1) - 1) + w.br * (lv(BEN.br, k) / lv(BEN.br, k - 1) - 1) + w.mu * (lv(BEN.mu, k) / lv(BEN.mu, k - 1) - 1);
      bv.push(bv[k - 1] * (1 + rb)); ex.push((esc.base.B[k] / esc.base.B[k - 1] - 1 - rb) * Math.sqrt(21 / (gi[k] - gi[k - 1])));
    }
    const retP = an(total, esc.base.B[kH]), retB = an(total, bv[kH]); let te = kH >= 6 ? desvio(ex) * Math.sqrt(12) : null; if (te != null && te < 0.002) te = null;
    const bi = {rf: an(lc(0), lc(kH)), fundo: an(lc(0), lc(kH)), br: an(lv(BEN.br, 0), lv(BEN.br, kH)), mu: an(lv(BEN.mu, 0), lv(BEN.mu, kH))};
    bench = {v: bv, w, retP, retB, alpha: retP - retB, te, ir: te ? (retP - retB) / te : null,
      grupos: ['rf', 'fundo', 'br', 'mu'].filter(id => gr[id].length).map(id => ({id, w: v0g(id) / total, ret: an(v0g(id), vHg(id)), idx: bi[id]}))};
  }
  let riscoBt = null;
  if (comBt && kH >= 12) {
    const B = esc.base.B; let cur = 0, ddM = 0, pk = 0, tr = 0;
    for (let k = 0; k <= kH; k++) { if (B[k] > B[cur]) cur = k; const d = 1 - B[k] / B[cur]; if (d > ddM) { ddM = d; pk = cur; tr = k; } }
    let rec = null; if (ddM > 0) for (let k = tr + 1; k <= kH; k++) if (B[k] >= B[pk]) { rec = k; break; }
    const rs = []; for (let k = 1; k <= kH; k++) rs.push(B[k] / B[k - 1] - 1);
    let varM = null, cvarM = null;
    if (rs.length >= 24) { const o = rs.slice().sort((x, y) => x - y), x = 0.05 * (o.length - 1), i = Math.floor(x), nn = Math.max(1, Math.ceil(0.05 * o.length));
      varM = -(o[i] + (o[Math.min(i + 1, o.length - 1)] - o[i]) * (x - i)); cvarM = -(o.slice(0, nn).reduce((t, v) => t + v, 0) / nn); }
    riscoBt = {dd: ddM, pk, tr, rec, varM, cvarM};
  }
  let desemp = null;
  if (comBt && kH >= 12) {
    const B = esc.base.B, rs = [], cs = [], duB = duEq(gi[0], gi[kH]), ann = (x, y) => Math.pow(y / x, 252 / duB) - 1;
    const rsG = []; for (let k = 1; k <= kH; k++) { rs.push(B[k] / B[k - 1] - 1); rsG.push(G.base[k] / G.base[k - 1] - 1); cs.push(ref[k] / ref[k - 1] - 1); }
    const media = a => a.reduce((t, x) => t + x, 0) / a.length, cov = (a, b) => { const ma = media(a), mb = media(b); return a.reduce((t, x, i) => t + (x - ma) * (b[i] - mb), 0) / (a.length - 1); };
    const retP = ann(total, B[kH]), retPG = ann(total, G.base[kH]), retC = ann(ref[0], ref[kH]), n = rs.length;
    const dd = Math.sqrt(rsG.reduce((t, r, i) => t + Math.pow(Math.min(0, r - cs[i]), 2), 0) / n) * Math.sqrt(12);
    let ib = 0, ip = 0; rs.forEach((r, i) => { if (r > rs[ib]) ib = i; if (r < rs[ip]) ip = i; });
    let i12b = null, i12p = null, v12b = -Infinity, v12p = Infinity;
    for (let k = 12; k <= kH; k++) { const v = B[k] / B[k - 12] - 1; if (v > v12b) { v12b = v; i12b = k; } if (v < v12p) { v12p = v; i12p = k; } }
    let beta = null, corr = null;
    if (BEN.pronto && BEN.br.i <= ymIni) { const lvB = k => nivel(BEN.br, k === kH ? HOJE_YM : ymDe(T[gi[k]])), mk = []; for (let k = 1; k <= kH; k++) mk.push(lvB(k) / lvB(k - 1) - 1);
      const vm = cov(mk, mk), vp = cov(rs, rs); if (vm > 0 && vp > 0) { beta = cov(rs, mk) / vm; corr = cov(rs, mk) / Math.sqrt(vm * vp); } }
    const vr = cov(rs, rs);
    if (vr > 0) ativos.forEach(a => { const V = a.V.base, x = []; for (let k = 1; k <= kH; k++) x.push((V[k] - V[k - 1]) / B[k - 1]); a.rc = cov(x, rs) / vr; });
    desemp = {sortino: dd > 0.001 ? (retPG - retC) / dd : null, calmar: riscoBt && riscoBt.dd > 0.001 ? retP / riscoBt.dd : null, pAcima: rsG.filter((r, i) => r > cs[i]).length / n,
      melhor: {v: rs[ib], k: ib + 1}, pior: {v: rs[ip], k: ip + 1}, melhor12: i12b ? {v: v12b, k: i12b} : null, pior12: i12p ? {v: v12p, k: i12p} : null, beta, corr};
  }
  const real = (v, inf, du) => du > 0 && v > 0 && inf > 0 ? Math.pow(v / inf, 252 / du) - 1 : null;
  let mc = null;
  if (met === 'mc' && temProj && K - 1 > kH) { let bmIn = null;
    if (BEN.pronto && !modoCart) { const gv = {rf: 0, fundo: 0, br: 0, mu: 0}; ativos.forEach(a => { gv[grupoBench(a.l)] += a.V.base[0]; }); const tv = gv.rf + gv.fundo + gv.br + gv.mu;
      if (tv > 0) bmIn = {w: {cdi: (gv.rf + gv.fundo) / tv, br: gv.br / tv, mu: gv.mu / tv}, sBr: BEN.br, sMu: BEN.mu}; }
    mc = monteCarlo({ativos, gi, kH, K, dc, cdiR, rampa, expo, esc, bm: bmIn, ipcaPasso}); if (mc.bm) mc.bmPesos = bmIn.w; premissas.length = 0; mc.prem.forEach(x => premissas.push(x)); ESC.forEach(e => { cdiEsc[e] = anualU(1, mc.cdiPct[e], duEq(iHoje, iEnd)); refE[e] = mc.cdiSer[e].map((f, k) => k >= kH ? total * f : null); }); }
  else if (temProj) premissas.unshift(TXT.pJuros.replace('#1', fmtN(CHOQUE.cdi * 100, 1)).replace('#2', fmtN(CHOQUE.ipca * 100, 1)));
  montaG();
  let realBt = null, realProj = mc ? mc.real : null;
  if (comBt) { const du = duEq(i0, iHoje), inf = ipcaEm(iHoje) / ipcaEm(i0); realBt = {b: real(G.base[kH] / total, inf, du), l: real(esc.base.N[kH] / total, inf, du)}; }
  if (!mc && temProj && K - 1 > kH) { realProj = {}; const du = duEq(iHoje, iEnd);
    ESC.forEach(e => { let inf = 1; for (let k = kH + 1; k < K; k++) inf *= ipcaPasso[k] * mIpca[e][k]; realProj[e] = {b: real(G[e][K - 1] / total, inf, du), l: real(esc[e].N[K - 1] / total, inf, du)}; }); }
  let banda = null;  // carteira pronta: em cada cenário, o retorno ao ano menos e mais 1,65 vezes a volatilidade informada
  if (modoCart && mc) { const d = 1.65 * cart.vol / 100, desloca = (v, k, sinal) => { if (k <= kH) return v; const n = duEq(iHoje, gi[k]); return total * Math.pow(Math.max(0.01, Math.pow(v / total, 252 / n) + sinal * d), n / 252); };
    banda = {}; ESC.forEach(e => { banda[e] = {}; [['lo', -1], ['hi', 1]].forEach(([lado, sinal]) => { const B = esc[e].B.map((v, k) => desloca(v, k, sinal));
      banda[e][lado] = {B, G: G[e].map((v, k) => desloca(v, k, sinal)), N: B.map((v, k) => liquido(v, total, ativos[0].ir, dc[k]))}; }); }); }
  return {banda, realBt, realProj, gi, kH, K, dc, ativos, esc, G, temIsento, central: esc.base.B, bruto: esc.base.B, total, faixa: {lo: esc.pess.B, hi: esc.otim.B}, faixa2: mc ? mc.faixa2 : null, mc, bench, risco: riscoBt, desemp, volProj: mc ? mc.vol : volBt, volGBt, volGProj: mc ? mc.volG : volGBt, refE, ref, refSim, avisos, premissas, comBt, temProj, i0, iEnd, volBt, cdiBt, cdiProj, cdiEsc};
}

// ---------- testes de estresse históricos: a carteira de hoje nos retornos de episódios do passado ----------
const EPISODIOS = [
  {n: 'Pandemia (fev e mar/2020)', a: 202001, b: 202003},
  {n: 'Crise fiscal e recessão (mai/2015 a jan/2016)', a: 201504, b: 201601},
  {n: 'Joesley Day (mai/2017)', a: 201704, b: 201705},
  {n: 'Alta de juros (jun a dez/2021)', a: 202105, b: 202112},
  {n: 'Estresse fiscal (out a dez/2024)', a: 202409, b: 202412},
  {n: 'Eleição de 2026 (out/2026)', a: 202609, b: 202610}];
function retEpisodio(a, ep) {  // retorno bruto do ativo na janela; null se não há histórico
  const l = a.l;
  if (l.kind === 'rf') { const iA = FIM_MES.get(ep.a), iB = FIM_MES.get(ep.b); if (iA == null || iB == null) return null;
    const r = calcular({tipo: l.tipo, taxa: l.taxa}, iA, iB, T[iA], T[iB]); return r.f.length > iB - iA && r.f[iB - iA] > 0 ? r.f[iB - iA] - 1 : null; }
  const s = l.s; if (!s || s.i > ep.a || ultimoYM(s) < ep.b) return null;
  return nivel(s, ep.b) / nivel(s, ep.a) - 1;
}
function estresseHist(g) {
  const exp0 = g.ativos.map(a => a.V.base[g.kH]), tot = exp0.reduce((t, x) => t + x, 0);
  return EPISODIOS.map(ep => {
    const iA = FIM_MES.get(ep.a), iB = FIM_MES.get(ep.b); if (iA == null || iB == null || !(tot > 0)) return null;
    const rc = calcular({tipo: 'pcdi', taxa: 100}, iA, iB, T[iA], T[iB]); if (rc.f.length <= iB - iA) return null;
    const cdi = rc.f[iB - iA] - 1; let soma = 0, pior = null; const sem = [];
    g.ativos.forEach((a, i) => { let r = retEpisodio(a, ep);
      if (r == null) { r = cdi; sem.push(nomeLinha(a.l)); } else if (pior == null || r < pior.r) pior = {r, n: nomeLinha(a.l)};
      soma += exp0[i] * r; });
    return {ep, ret: soma / tot, brl: soma, cdi, pior, sem};
  }).filter(Boolean);
}
function piorMes(a) {  // pior retorno mensal do ativo nos últimos 10 anos
  const l = a.l; if (l.kind === 'rf' || !l.s) return null; const s = l.s; let pior = null;
  for (let m = somaYM(HOJE_YM, -120); m < HOJE_YM; m = somaYM(m, 1)) { if (m <= s.i || m > ultimoYM(s)) continue; const r = nivel(s, m) / nivel(s, somaYM(m, -1)) - 1; if (pior == null || r < pior.r) pior = {r, m}; }
  return pior;
}

// ---------- tela ----------
const curto = (n, max) => { n = String(n || '').replace(/\s+/g, ' ').trim(); if (n.length <= max) return n; const c = n.slice(0, max), i = c.lastIndexOf(' '); return (i > max * 0.6 ? c.slice(0, i) : c).replace(/[\s,.\-/]+$/, '') + '…'; };
const duracao = (a, b) => { const anos = diasCorridos(T[a], T[b]) / 365.25; if (anos < 0.9) { const m = Math.max(1, Math.round(anos * 12)); return m + (m === 1 ? TXT.mes : TXT.meses); } const r = Math.round(anos * 10) / 10; return fmtN(r, r % 1 ? 1 : 0) + (r === 1 ? TXT.ano : TXT.anos); };
const nomeLinha = l => {
  if (l.cart) return (l.nome && l.nome.trim() ? l.nome.trim() : TXT.cartNome) + ' · ' + alvoTxt(l);
  if (l.kind === 'rf') { const t = A.TIPOS[l.tipo]; if (l.nome && l.nome.trim()) return l.nome.trim(); return l.tipo === 'pcdi' ? fmtN(l.taxa, l.taxa % 1 ? 2 : 0) + t.rot : l.tipo === 'selic' || l.tipo === 'poup' ? t.rot : t.rot + ' ' + fmtN(l.taxa, 2) + '%'; }
  if (l.kind === 'fundo') return l.fundo ? curto(l.fundo.nome, 38) : TXT.kFundo;
  if (l.kind === 'bolsa') return l.bolsa && l.s ? l.bolsa + ' · ' + l.s.n : l.bolsa || TXT.kBolsa;
  return l.s ? l.s.n : TXT.kIndice;
};
const corDe = l => 'var(--s' + l.cor + ')';
function corLivre() { const u = new Set(linhas.map(l => l.cor)); for (let k = 1; k <= 8; k++) if (!u.has(k)) return k; return 1 + linhas.length % 8; }
function novaLinha(kind, extra) {
  if (linhas.length >= MAX_LINHAS) return;
  const l = Object.assign({id: prox++, kind, valor: Math.max(0, Math.round((totalPct - linhas.reduce((t, x) => t + (x.valor || 0), 0)) * 100) / 100), cor: corLivre(), tipo: 'pcdi', taxa: 100, isento: false, ir: '15', premio: null, s: null}, extra || {});
  if (modoPct) { l.pct = Math.max(0, Math.round((100 - linhas.reduce((t, x) => t + (x.pct || 0), 0)) * 1e4) / 1e4); l.valor = totalPct * l.pct / 100; }
  linhas.push(l); carregarSerie(l); return l;
}

function busca(l, tipo) {
  const wrap = el('div', {className: 'busca'});
  const inp = el('input', {type: 'text', autocomplete: 'off', placeholder: tipo === 'fundo' ? TXT.buscaFundo : TXT.buscaBolsa,
    value: tipo === 'fundo' ? (l.fundo ? curto(l.fundo.nome, 38) : '') : (l.bolsa ? l.bolsa : ''), title: tipo === 'fundo' && l.fundo ? l.fundo.nome : '', ariaLabel: tipo === 'fundo' ? TXT.buscaFundo : TXT.buscaBolsa});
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
      if (tipo === 'fundo') { for (let n = 0; n < j.f.length && lista.length < 12; n++) if (dig.length >= 8 || (dig.length >= 4 && dig.length === q.replace(/[.\/-]/g, '').length) ? j.f[n][0].split(/[#|]/)[0].includes(dig) : tk.every(t => j._n[n].includes(t))) lista.push(j.f[n]); }
      else { Object.keys(j.a).forEach(c => { if (lista.length < 12 && (norm(c).startsWith(q) || tk.every(t => norm(c + ' ' + j.a[c].n).includes(t)))) lista.push(c); }); }
      res.textContent = '';
      if (!lista.length) { res.append(el('div', {className: 'vazio', textContent: TXT.semResultado})); return; }
      lista.forEach(f => {
        const nome = tipo === 'fundo' ? f[1] : f, sub = tipo === 'fundo' ? f[0].split(/[#|]/)[0].replace(/(\d{2})(\d{3})(\d{3})(\d{4})(\d{2})/, '$1.$2.$3/$4-$5') + ' · ' + f[2] + (f[3] ? ' · ' + f[3] : '') : j.a[f].k + ' · ' + j.a[f].n;
        const b = el('button', {type: 'button', title: nome}, [el('span', {textContent: tipo === 'fundo' ? curto(nome, 38) : nome}), el('small', {textContent: sub})]);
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
  const s = el('select', {ariaLabel: 'IR', className: 'ap-ir'}); opcoes.forEach(o => s.append(el('option', {value: o, textContent: rot[o], selected: l.ir === o})));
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
    const li = el('li', {className: 'sim-li'}, [el('div', {className: 'ap-cab'}, [cor, sel])]);
    const linha = el('div', {className: 'ap-linha' + (l.kind === 'rf' ? ' ap-rf' : '')});
    const valor = el('input', {type: 'text', inputMode: 'numeric', className: 'ap-valor', value: fmtR(l.valor), ariaLabel: TXT.aplicado});
    valor.addEventListener('input', () => { l.valor = lerValor(valor.value); agendar(); });
    valor.addEventListener('blur', () => { valor.value = fmtR(l.valor); });
    let valorW = valor;
    if (modoPct) {
      const eq = el('span', {textContent: fmtR(l.valor)});
      const pi = el('input', {type: 'number', step: 'any', min: 0, className: 'ap-pct', value: l.pct != null ? l.pct : 0, ariaLabel: TXT.pctCarteira, title: TXT.pctCarteira});
      pi.addEventListener('input', () => { const v = parseFloat(pi.value); l.pct = isNaN(v) ? 0 : Math.max(0, v); l.valor = totalPct * l.pct / 100; eq.textContent = '% · ' + fmtR(l.valor); agendar(); });
      eq.textContent = '% · ' + fmtR(l.valor); valorW = el('span', {className: 'ap-valorw'}, [pi, eq]);
    }
    if (l.kind === 'rf') {
      const nm = el('input', {type: 'text', className: 'ap-nome', value: l.nome || '', placeholder: TXT.nomeProduto, ariaLabel: TXT.nomeProduto, maxLength: 60}); nm.style.flex = '1 1 200px';
      nm.addEventListener('input', () => { l.nome = nm.value; agendar(); }); linha.append(nm);
      const tp = el('select', {ariaLabel: TXT.ativo, className: 'ap-tipo'}); TIPOS_RF.forEach(k => tp.append(el('option', {value: k, textContent: A.TIPOS[k].rot, selected: k === l.tipo})));
      tp.addEventListener('change', () => { l.tipo = tp.value; l.taxa = A.TIPOS[l.tipo].padrao; desenharLista(); recalcular(); });
      linha.append(tp);
      if (A.TIPOS[l.tipo].taxa) { const inp = el('input', {type: 'number', step: 'any', className: 'ap-taxa', value: l.taxa, ariaLabel: A.TIPOS[l.tipo].taxa, title: A.TIPOS[l.tipo].taxa});
        inp.addEventListener('input', () => { const v = parseFloat(inp.value); if (!isNaN(v)) { l.taxa = v; agendar(); } }); linha.append(inp); }
      linha.append(valorW);
      if (l.tipo !== 'poup') { const cb = el('input', {type: 'checkbox', checked: l.isento}); cb.addEventListener('change', () => { l.isento = cb.checked; recalcular(); }); linha.append(el('label', {className: 'isento'}, [cb, TXT.isento])); }
    } else if (l.kind === 'indice') {
      const ix = el('select', {ariaLabel: TXT.indice, className: 'ap-idx'}); const meta = cache.get('/simulador/indices.json');
      if (!meta) carregar('/simulador/indices.json').then(() => desenharLista()).catch(() => {});
      else meta.then(j => { Object.keys(j.x).forEach(k => ix.append(el('option', {value: k, textContent: j.x[k].n, selected: k === l.indice}))); }).catch(() => {});
      ix.addEventListener('change', () => { l.indice = ix.value; l.premio = null; carregarSerie(l); recalcular(); });
      linha.append(ix, valorW, selectIR(l, ['15', 'isento']));
    } else {
      linha.append(busca(l, l.kind), valorW, selectIR(l, l.kind === 'fundo' ? ['reg', '15', 'isento'] : ['15', '20', 'isento']));
    }
    li.append(linha, rm);
    if (l.erro) li.append(el('p', {className: 'sim-sel', textContent: TXT.falhaDados}));
    ul.append(li);
  });
  document.getElementById('s-add').disabled = linhas.length >= MAX_LINHAS;
}

const nomesCart = () => cart.tipo === 'ipca' ? [TXT.infBaixa, TXT.base, TXT.infAlta] : [TXT.jurosBaixa, TXT.base, TXT.jurosAlta];
function desenharGraficoSim(g) {
  const box = document.getElementById('s-grafico'), leg = document.getElementById('s-legenda'); box.textContent = ''; leg.textContent = '';
  if (!g) return;
  const W = Math.max(300, Math.round(box.clientWidth || 960)), estreito = W < 600, H = estreito ? 260 : 380, m = estreito ? {t: 12, r: 8, b: 26, l: 52} : {t: 14, r: 12, b: 28, l: 74}, iw = W - m.l - m.r, ih = H - m.t - m.b;
  const nP = g.banda ? nomesCart()[0] : g.mc ? TXT.pessMc : TXT.pess, nO = g.banda ? nomesCart()[2] : g.mc ? TXT.otimMc : TXT.otim;
  const ini = (v, v0) => v.map((x, k) => k === g.kH ? v0 : x), fx = g.faixa && {lo: ini(g.faixa.lo, g.total), hi: ini(g.faixa.hi, g.total)}, fx2 = g.faixa2 && {lo: ini(g.faixa2.lo, g.total), hi: ini(g.faixa2.hi, g.total)};
  const linhasG = [{nome: g.mc ? TXT.legMed : TXT.legTotal, v: g.central, vp: ini(g.central, g.total), cls: 'total', cor: 'var(--ink)'}, {nome: TXT.legCdi, v: g.ref, vp: g.mc && g.refE ? g.refE.base : g.refSim, cls: 'ref', cor: 'var(--ink-3)'}];
  const bmM = g.mc && g.mc.bm ? g.mc.bm : null;
  if (g.bench || bmM) linhasG.push({nome: TXT.legBench, v: g.bench ? g.bench.v : [bmM.med[g.kH]], vp: bmM ? bmM.med : null, cls: 'fina', cor: '#d9a441', soBt: !bmM});
  if (mostrarAtivos) g.ativos.forEach(a => linhasG.push({nome: nomeLinha(a.l), v: a.V.base, vp: ini(a.V.base, a.V.base[0]), cls: 'fina', cor: corDe(a.l)}));
  const cdiCen = fx && g.refE ? [[TXT.legCdi + ' · ' + nP, g.refE.pess, '#e0675a'], [TXT.legCdi + ' · ' + nO, g.refE.otim, '#4cb782']] : [];
  let lo = Infinity, hi = -Infinity;
  linhasG.forEach(s => s.v.forEach(x => { lo = Math.min(lo, x); hi = Math.max(hi, x); }));
  cdiCen.forEach(([, v]) => { for (let k = g.kH; k < g.K; k++) { lo = Math.min(lo, v[k]); hi = Math.max(hi, v[k]); } });
  if (fx) for (let k = g.kH; k < g.K; k++) { lo = Math.min(lo, fx.lo[k]); hi = Math.max(hi, fx.hi[k]); }
  if (g.banda) for (let k = g.kH; k < g.K; k++) { lo = Math.min(lo, g.banda.pess.lo.B[k]); hi = Math.max(hi, g.banda.otim.hi.B[k]); }
  const pad = (hi - lo) * 0.06 || hi * 0.05; lo = Math.max(0, lo - pad); hi += pad;
  const x0 = g.gi[0], x1 = g.gi[g.K - 1] || x0 + 1, X = i => m.l + (x1 > x0 ? (i - x0) / (x1 - x0) : 0.5) * iw, Y = v => m.t + (1 - (v - lo) / (hi - lo)) * ih;
  const passo = (() => { const bruto = (hi - lo) / 5, p = Math.pow(10, Math.floor(Math.log10(bruto))), r = bruto / p; return (r < 1.5 ? 1 : r < 3.5 ? 2 : r < 7.5 ? 5 : 10) * p; })();
  const ns = 'http://www.w3.org/2000/svg', mk = (t, at) => { const e = document.createElementNS(ns, t); Object.keys(at || {}).forEach(k => e.setAttribute(k, at[k])); return e; };
  const svg = mk('svg', {viewBox: '0 0 ' + W + ' ' + H, role: 'img'}); svg.append(mk('title')); svg.firstChild.textContent = g.mc ? TXT.legMed : TXT.legTotal;
  const eixo = mk('g', {class: 'eixo'});
  for (let v = Math.ceil(lo / passo) * passo; v <= hi; v += passo) {
    svg.append(mk('line', {class: 'grade', x1: m.l, x2: W - m.r, y1: Y(v), y2: Y(v)}));
    const t = mk('text', {x: m.l - 8, y: Y(v) + 4, 'text-anchor': 'end'}); t.textContent = v >= 1e6 ? fmtN(v / 1e6, 1) + ' mi' : passo < 1000 ? fmtN(v, 0) : fmtN(v / 1e3, 0) + ' mil'; eixo.append(t);
  }
  let anoAnt = null; const nAnos = (T[g.gi[g.K - 1]] - T[g.gi[0]]) / 10000, cada = nAnos > 12 ? 2 : 1;
  g.gi.forEach((i, k) => { const a = Math.floor(T[i] / 10000); if (a !== anoAnt && k > 0 && (a - Math.floor(T[g.gi[0]] / 10000)) % cada === 0) { const t = mk('text', {x: X(i), y: H - 8, 'text-anchor': 'middle'}); t.textContent = a; eixo.append(t); } anoAnt = a; });
  svg.append(eixo);
  if (g.banda) [['pess', '#e0675a'], ['base', 'var(--accent)'], ['otim', '#4cb782']].forEach(([e, cor]) => { const ks = []; for (let k = g.kH; k < g.K; k++) ks.push(k);
    const b = g.banda[e]; svg.append(mk('path', {d: 'M' + ks.map(k => X(g.gi[k]) + ' ' + Y(b.hi.B[k])).join('L') + 'L' + ks.slice().reverse().map(k => X(g.gi[k]) + ' ' + Y(b.lo.B[k])).join('L') + 'Z', style: 'stroke:none;fill:' + cor + ';fill-opacity:.17'})); });
  if (fx2 && !g.banda) { const ks2 = []; for (let k = g.kH; k < g.K; k++) ks2.push(k);
    svg.append(mk('path', {class: 'faixa-sim2', d: 'M' + ks2.map(k => X(g.gi[k]) + ' ' + Y(fx2.hi[k])).join('L') + 'L' + ks2.slice().reverse().map(k => X(g.gi[k]) + ' ' + Y(fx2.lo[k])).join('L') + 'Z'})); }
  if (fx && !g.banda) { const ks = []; for (let k = g.kH; k < g.K; k++) ks.push(k);
    svg.append(mk('path', {class: 'faixa-sim', d: 'M' + ks.map(k => X(g.gi[k]) + ' ' + Y(fx.hi[k])).join('L') + 'L' + ks.slice().reverse().map(k => X(g.gi[k]) + ' ' + Y(fx.lo[k])).join('L') + 'Z'})); }
  linhasG.forEach(s => {
    const caminho = (a, b, v) => { v = v || s.v; let d = ''; for (let k = a; k <= b; k++) d += (k === a ? 'M' : 'L') + X(g.gi[k]).toFixed(1) + ' ' + Y(v[k]).toFixed(1); return d; };
    const cls = 'linha ' + (s.cls || '');
    if (g.kH > 0) svg.append(mk('path', {class: cls, d: caminho(0, g.kH), style: 'stroke:' + s.cor}));
    if (g.kH < g.K - 1 && !s.soBt) svg.append(mk('path', {class: cls + ' proj', d: caminho(g.kH, g.K - 1, s.vp), style: 'stroke:' + s.cor}));
    const sp = el('span'); const dot = el('span', {className: 'cor'}); dot.style.background = s.cor; sp.append(dot, s.nome); leg.append(sp);
  });
  if (fx) {
    [[nP, fx.lo, '#e0675a'], [nO, fx.hi, '#4cb782']].forEach(([nome, v, cor]) => {
      let d = ''; for (let k = g.kH; k < g.K; k++) d += (k === g.kH ? 'M' : 'L') + X(g.gi[k]).toFixed(1) + ' ' + Y(v[k]).toFixed(1);
      svg.append(mk('path', {class: 'linha fina proj', d, style: 'stroke:' + cor}));
      const sp = el('span'), dot = el('span', {className: 'cor'}); dot.style.background = cor; sp.append(dot, nome); leg.append(sp);
    });
  }
  cdiCen.forEach(([nome, v, cor]) => {
    let d = ''; for (let k = g.kH; k < g.K; k++) d += (k === g.kH ? 'M' : 'L') + X(g.gi[k]).toFixed(1) + ' ' + Y(v[k]).toFixed(1);
    svg.append(mk('path', {class: 'linha ref proj', d, style: 'stroke:' + cor + ';stroke-dasharray:1.5 3.5;stroke-width:1.6'}));
    const sp = el('span'), dot = el('span', {className: 'cor'}); dot.style.background = cor; sp.append(dot, nome); leg.append(sp);
  });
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
    linhasG.forEach(s => { const val = k > g.kH && s.vp ? s.vp[k] : s.v[k]; if (val != null) lin(s.cor, s.nome, fmtR(val)); });
    if (g.banda && k > g.kH) ['pess', 'base', 'otim'].forEach((e, i) => lin(['#e0675a', 'var(--accent)', '#4cb782'][i], nomesCart()[i] + TXT.faixaCurta, fmtR(g.banda[e].lo.B[k]) + TXT.faixaA + fmtR(g.banda[e].hi.B[k])));
    if (fx && k >= g.kH) { lin('#e0675a', nP, fmtR(fx.lo[k])); lin('#4cb782', nO, fmtR(fx.hi[k])); cdiCen.forEach(([nome, v, cor]) => lin(cor, nome, fmtR(v[k]))); }
    const lx = X(g.gi[k]) / W * r.width; dica.style.left = Math.min(Math.max(lx + 12, 0), r.width - 215) + 'px'; dica.style.top = '8px';
  });
  svg.addEventListener('pointerleave', () => { mira.setAttribute('visibility', 'hidden'); dica.hidden = true; });
  box.append(svg, dica);
}

// ---------- risco diário: VaR e CVaR de 1 dia, em dados diários (índices e ações) com o resto distribuído dentro do mês ----------
const DIA_BLOCO = 20, DIA_N = 1000, DIA_MAXH = 756;
function riscoDia(g) {
  const lin = g.ativos.filter(a => a.V && a.V.base && a.V.base[g.kH] > 0);
  const ps = [carregar('/simulador/diario/cal.json'), carregar('/simulador/diario/idx.json')];
  lin.forEach(a => { if (a.l.kind === 'bolsa' && a.l.bolsa) ps.push(carregar('/simulador/diario/acoes/' + a.l.bolsa + '.json').catch(() => null)); });
  return Promise.all(ps).then(res => {
    const cal = res[0].d, ix = res[1].x, N = cal.length - 1, W = Math.min(N, Math.max(252, Math.round(21 * nbtM))), j0 = N - W;
    const ymJ = j => Math.floor(cal[j + 1] / 100), nm = {};
    for (let j = j0; j < N; j++) nm[ymJ(j)] = (nm[ymJ(j)] || 0) + 1;
    const pesos = lin.map(a => a.V.base[g.kH]), tot = pesos.reduce((t, v) => t + v, 0);
    const p = new Float64Array(W); let semDia = 0, bi = 0;
    lin.forEach((a, ai) => {
      const w = pesos[ai] / tot, V = a.V.base, mm = {};
      for (let k = 1; k <= g.kH; k++) mm[ymDe(T[g.gi[k]])] = V[k] / V[k - 1] - 1;
      let sr = a.l.kind === 'indice' ? ix[a.l.indice] : a.l.kind === 'bolsa' ? (res[2 + bi++] || {}).r : null;
      if (a.l.kind === 'bolsa' && !a.l.bolsa) bi++;
      let f = 0; if (sr) { while (f < sr.length && sr[f] === 0) f++; if (f > 120) sr = null; }
      if (!sr) semDia += w;
      for (let j = j0; j < N; j++) {
        let r;
        if (sr && j >= f) r = sr[j] / 10000;
        else { const m = ymJ(j), x = mm[m]; r = x != null && nm[m] ? Math.pow(1 + x, 1 / nm[m]) - 1 : ix.CDI[j] / 1e8; }
        p[j - j0] += w * r;
      }
    });
    const med = v => v.reduce((t, x) => t + x, 0) / v.length;
    const cauda = arr => { const o = Float64Array.from(arr).sort(), n = o.length, kk = Math.floor(0.05 * n); let sm = 0; for (let i = 0; i <= kk; i++) sm += o[i]; return {v: o[kk], c: sm / (kk + 1), min: o[0], n}; };
    const bt = cauda(p); let jp = 0; for (let j = 1; j < W; j++) if (p[j] < p[jp]) jp = j;
    bt.dia = cal[j0 + jp + 1];
    let sim = null; const H = g.gi[g.K - 1] - g.gi[g.kH];
    if (g.temProj && H > 0 && g.total > 0) {
      const mh = med(p), ms = Math.pow(g.bruto[g.K - 1] / g.total, 1 / H) - 1, He = Math.min(H, DIA_MAXH), rnd = mulberry32(20261217);
      const pool = new Float32Array(DIA_N * He), piores = new Float64Array(DIA_N), nb = Math.max(1, W - DIA_BLOCO + 1);
      for (let t = 0; t < DIA_N; t++) {
        let pior = 1, d = 0;
        while (d < He) { const st = Math.floor(rnd() * nb); for (let q = 0; q < DIA_BLOCO && d < He; q++, d++) { const r = p[Math.min(W - 1, st + q)] - mh + ms; pool[t * He + d] = r; if (r < pior) pior = r; } }
        piores[t] = pior;
      }
      const o = pool.sort(), n = o.length, kk = Math.floor(0.05 * n); let sm = 0; for (let i = 0; i <= kk; i++) sm += o[i];
      const ps2 = Float64Array.from(piores).sort();
      sim = {v: o[kk], c: sm / (kk + 1), pior: ps2[ps2.length >> 1], n, ms, pool};
    }
    return {bt, sim, tot, totSim: g.total, semDia, W, limite: Math.max(252, Math.round(21 * nbtM)) > N, p, dts: cal.slice(j0 + 1, N + 1)};
  });
}

// cor por sinal: valores que começam com + ou − (retornos, diferenças, perdas) ficam verdes ou vermelhos
const COR_SINAL = /^([+−-])\s?(R\$\s?)?\d/;
function colorirSinais() {
  document.querySelectorAll('#p-sim .tl-v, #p-sim .tile-valor, #p-sim .tabela-wrap td:not(:first-child), #p-sim .tile-classes td:not(:first-child)').forEach(e => {
    const m = COR_SINAL.exec(e.textContent.trim()); e.classList.toggle('pos', !!m && m[1] === '+'); e.classList.toggle('neg', !!m && m[1] !== '+');
  });
}
let tmrCor = 0; const obsCor = new MutationObserver(() => { clearTimeout(tmrCor); tmrCor = setTimeout(colorirSinais, 30); });
['s-resumo', 's-resumo2', 's-tab', 's-est'].forEach(i => { const n = document.getElementById(i); if (n) obsCor.observe(i === 's-resumo' || i === 's-resumo2' ? n : n.tBodies[0], {childList: true, subtree: true, characterData: true}); });

// gráficos do risco diário: distribuição dos retornos diários (com o VaR e o CVaR) e retorno de cada dia contra o VaR
function graficoDia(d) {
  const ns = 'http://www.w3.org/2000/svg', mk = (t, at) => { const e = document.createElementNS(ns, t); Object.keys(at || {}).forEach(k => e.setAttribute(k, at[k])); return e; };
  const W = 560, H = 240, m = {l: 46, r: 12, t: 22, b: 26}, iw = W - m.l - m.r, ih = H - m.t - m.b;
  const p = d.p, n = p.length, ord = Float64Array.from(p).sort(), q = f => ord[Math.min(n - 1, Math.max(0, Math.round(f * (n - 1))))];
  let lo = Math.min(q(0.0025), d.bt.c * 1.1), hi = q(0.9975); if (hi - lo < 1e-5) { lo -= 0.001; hi += 0.001; }
  const nice = (a, b) => { const bruto = (b - a) / 5, e = Math.pow(10, Math.floor(Math.log10(bruto))), r = bruto / e; return (r < 1.5 ? 1 : r < 3.5 ? 2 : r < 7.5 ? 5 : 10) * e; };
  const pf = v => fmtN(v * 100, Math.abs(v) < 0.01 ? 2 : 1) + '%';
  const eixoX = (svg, X, a, b, passo) => { for (let v = Math.ceil(a / passo) * passo; v <= b; v += passo) { const t = mk('text', {x: X(v), y: H - 8, 'text-anchor': 'middle', class: 'rot'}); t.textContent = pf(v); svg.append(t); } };
  const rotulo = (svg, x, txt, cls, ancora) => { const t = mk('text', {x, y: m.t - 8, 'text-anchor': ancora || 'middle', class: 'rot ' + cls}); t.textContent = txt; svg.append(t); };
  const caixa = (tit, svg, leg) => { const f = el('figure', {className: 'sim-dia-painel'}); f.append(el('figcaption', {textContent: tit}), svg, leg); return f; };
  const legenda = itens => { const l = el('div', {className: 'legenda'}); itens.forEach(([cor, tx]) => { const sp = el('span'), dot = el('span', {className: 'cor'}); dot.style.background = cor; sp.append(dot, tx); l.append(sp); }); return l; };
  // 1) distribuição
  const NB = 41, bw = (hi - lo) / NB, bin = v => Math.min(NB - 1, Math.max(0, Math.floor((v - lo) / bw)));
  const hb = new Float64Array(NB), hs = d.sim ? new Float64Array(NB) : null;
  for (let i = 0; i < n; i++) hb[bin(p[i])]++;
  if (hs) { const pl = d.sim.pool; for (let i = 0; i < pl.length; i++) hs[bin(pl[i])]++; }
  for (let i = 0; i < NB; i++) { hb[i] /= n; if (hs) hs[i] /= d.sim.pool.length; }
  const ymax = Math.max(...hb, ...(hs || [0])) * 1.08 || 1, X1 = v => m.l + (Math.min(hi, Math.max(lo, v)) - lo) / (hi - lo) * iw, Y1 = f => m.t + (1 - f / ymax) * ih;
  const s1 = mk('svg', {viewBox: '0 0 ' + W + ' ' + H, role: 'img'}); s1.append(mk('title')); s1.firstChild.textContent = TXT.dGrafHist;
  s1.append(mk('line', {class: 'grade', x1: m.l, x2: W - m.r, y1: H - m.b, y2: H - m.b}));
  for (let i = 0; i < NB; i++) s1.append(mk('rect', {class: 'barra', x: m.l + i * iw / NB + 0.5, y: Y1(hb[i]), width: Math.max(1, iw / NB - 1), height: H - m.b - Y1(hb[i])}));
  if (hs) { let dd = ''; for (let i = 0; i < NB; i++) dd += (i ? 'L' : 'M') + (m.l + (i + 0.5) * iw / NB).toFixed(1) + ' ' + Y1(hs[i]).toFixed(1); s1.append(mk('path', {class: 'bsim', d: dd})); }
  s1.append(mk('line', {class: 'lvar', x1: X1(d.bt.v), x2: X1(d.bt.v), y1: m.t, y2: H - m.b}), mk('line', {class: 'lcvar', x1: X1(d.bt.c), x2: X1(d.bt.c), y1: m.t, y2: H - m.b}));
  const cv = X1(d.bt.c), vr = X1(d.bt.v); rotulo(s1, Math.min(cv, vr) - 2, cv < vr ? 'CVaR' : 'VaR', 'neg', 'end'); rotulo(s1, Math.max(cv, vr) + 2, cv < vr ? 'VaR' : 'CVaR', 'neg', 'start');
  eixoX(s1, X1, lo, hi, nice(lo, hi));
  const leg1 = [['var(--accent)', TXT.dLegBt], ['var(--ouro)', TXT.dLegSim]].filter((x, i) => i === 0 || hs);
  // 2) cada dia contra o VaR
  const a2 = Math.min(ord[0], d.bt.v) * 1.05, b2 = Math.max(ord[n - 1], 0.001) * 1.05, Y2 = v => m.t + (1 - (v - a2) / (b2 - a2)) * ih, X2 = i => m.l + i / Math.max(1, n - 1) * iw;
  const s2 = mk('svg', {viewBox: '0 0 ' + W + ' ' + H, role: 'img'}); s2.append(mk('title')); s2.firstChild.textContent = TXT.dGrafTempo;
  for (let v = Math.ceil(a2 / nice(a2, b2)) * nice(a2, b2); v <= b2; v += nice(a2, b2)) { s2.append(mk('line', {class: 'grade', x1: m.l, x2: W - m.r, y1: Y2(v), y2: Y2(v)})); const t = mk('text', {x: m.l - 4, y: Y2(v) + 3, 'text-anchor': 'end', class: 'rot'}); t.textContent = pf(v); s2.append(t); }
  let exc = 0; const y0 = Y2(0);
  for (let i = 0; i < n; i++) { const e = p[i] < d.bt.v; if (e) exc++; s2.append(mk('line', {class: 'pt' + (e ? ' exc' : ''), x1: X2(i), x2: X2(i), y1: y0, y2: Y2(p[i])})); }
  s2.append(mk('line', {class: 'lvar', x1: m.l, x2: W - m.r, y1: Y2(d.bt.v), y2: Y2(d.bt.v)}));
  let anoAnt = null; d.dts.forEach((dt, i) => { const a = Math.floor(dt / 10000); if (a !== anoAnt && i > 0) { const t = mk('text', {x: X2(i), y: H - 8, 'text-anchor': 'middle', class: 'rot'}); t.textContent = a; s2.append(t); } anoAnt = a; });
  const leg2 = [['var(--queda)', TXT.dLegVar + ' · ' + exc + TXT.dLegExc]];
  const fig = el('div', {className: 'sim-dia-fig'});
  fig.append(el('div', {className: 'sim-dia-tit', textContent: TXT.dGrafTit}), el('div', {className: 'sim-dia-sub', textContent: TXT.dGrafSub}));
  const par = el('div', {className: 'sim-dia-par'}); par.append(caixa(TXT.dGrafHist, s1, legenda(leg1)), caixa(TXT.dGrafTempo, s2, legenda(leg2)));
  fig.append(par); return fig;
}

function recalcular() {
  if (window.agendaMemSim) window.agendaMemSim();
  const resumo = document.getElementById('s-resumo'), resumo2 = document.getElementById('s-resumo2'), av = document.getElementById('s-avisos'), tb = document.getElementById('s-tab').tBodies[0];
  resumo.textContent = ''; resumo2.textContent = ''; av.textContent = ''; tb.textContent = '';
  const nA = modoCart ? 0 : linhas.length, pSoma = linhas.reduce((t, l) => t + (l.pct || 0), 0), dif = Math.round((100 - pSoma) * 100) / 100;
  if (!modoCart && modoPct && pSoma > 0 && Math.abs(dif) < 0.005) linhas.forEach(l => { l.valor = totalPct * (l.pct || 0) / pSoma; });  // fecha a conta em reais
  const tot = linhas.reduce((t, l) => t + (l.valor || 0), 0), difR = Math.round((totalPct - tot) * 100) / 100;
  const bate = !nA || (modoPct ? Math.abs(dif) < 0.005 : Math.abs(difR) < 0.005);
  const stt = document.getElementById('s-total'); stt.textContent = ''; stt.hidden = !nA;
  if (nA) {
    const v = el('span', {className: 'st-v', textContent: modoPct ? fmtN(pSoma, 2) + '% · ' + fmtR(tot) : fmtR(tot)}), q = modoPct ? dif : difR, f = modoPct ? x => fmtN(x, 2) + '%' : fmtR;
    v.append(el('span', {className: 'st-dica ' + (bate ? 'st-ok' : 'st-alerta'), textContent: bate ? (modoPct ? TXT.pctOk : TXT.brlOk) : q > 0 ? TXT.pctFalta + f(q) : TXT.pctExcede + f(-q)}));
    if (!bate) { const b = el('button', {type: 'button', className: 'st-btn', textContent: modoPct ? TXT.btnNorm : TXT.btnIgualar});
      b.addEventListener('click', () => {
        if (modoPct) { if (!(pSoma > 0)) return; let acc = 0; linhas.forEach((l, k) => { l.pct = k < nA - 1 ? Math.round(l.pct / pSoma * 1e6) / 1e4 : Math.round((100 - acc) * 1e4) / 1e4; acc += l.pct; }); }
        else { totalPct = Math.round(tot * 100) / 100; document.getElementById('s-tot-pct').value = fmtR(totalPct); }
        desenharLista(); recalcular(); });
      v.append(b); }
    stt.append(el('span', {textContent: (modoPct ? TXT.totAloc : TXT.totSoma) + ' · ' + nA + (nA === 1 ? TXT.ativoUm : TXT.ativosN)}), v);
  }
  const sg = document.getElementById('s-sec-graf'), st = document.getElementById('s-sec-tab'), se = document.getElementById('s-sec-est');
  const g = bate ? simular() : {vazio: true, soma: true, avisos: []};
  if (!g || g.vazio) {
    sg.hidden = st.hidden = se.hidden = true; document.getElementById('s-acoes').hidden = true; resumo.append(el('p', {className: 'sim-vazio', textContent: g && g.soma ? TXT.somaErro : g && g.semPeriodo ? TXT.semPeriodo : modoCart ? TXT.semCart : TXT.semAtivos}));
    (g && g.avisos || []).forEach(a => av.append(el('p', {className: 'aviso', textContent: a}))); return;
  }
  sg.hidden = st.hidden = se.hidden = false; document.getElementById('s-acoes').hidden = false;
  se.hidden = modoCart; st.querySelector('h2').hidden = st.querySelector('.tabela-wrap').hidden = modoCart; document.getElementById('s-por-ativo').parentElement.hidden = modoCart;
  const kH = g.kH, K = g.K, anual = (a, b, du) => du > 0 && a > 0 ? Math.pow(b / a, 252 / du) - 1 : 0, anualU = anual;
  const duBt = duEq(g.gi[0], g.gi[kH]), duSim = duEq(g.gi[kH], g.gi[K - 1]);
  const cards = el('div', {className: 'resumo-cards'});
  const tile = (tit, v, sub, linhasT) => el('article', {className: 'tile'}, [el('div', {className: 'tile-nome', textContent: tit}), el('div', {className: 'tile-valor', textContent: v})].concat(
    sub ? [el('div', {className: 'tile-ir', textContent: sub})] : [], [el('div', {className: 'tile-linhas'}, linhasT.map(([r, x]) => el('div', {}, [el('span', {className: 'tl-rot', textContent: r}), el('span', {className: 'tl-v', textContent: x})])))]));
  const irMed = (B, N) => B > g.total ? (B - N) / (B - g.total) : 0, mes = a => Math.pow(1 + a, 1 / 12) - 1, sh = (a, c, vol) => vol ? fmtN((a - c) / vol, 2) : TXT.nd, pc = v => fmtP(v);
  const pcdi = (a, c) => c != null && c > 0.005 ? fmtN(a / c * 100, 0) + '%' : TXT.nd;
  const proj = g.temProj && K - 1 > kH;
  const CL = [['rf', TXT.clRF], ['fundo', TXT.clFundo], ['rv', TXT.clRV]].map(([c, nome]) => {
    const as = g.ativos.filter(a => classeDe(a.l) === c); if (!as.length) return null;
    const som = (e, campo, k) => as.reduce((t, a) => t + a[campo][e][k], 0);
    return {nome, v0: som('base', 'V', 0), nH: g.comBt ? som('base', 'N', kH) : null, bH: g.comBt ? som('base', 'G', kH) : null, nF: proj ? som('base', 'N', K - 1) : null, nH2: som('base', 'V', 0), bH2: som('base', 'V', 0), bF: proj ? som('base', 'G', K - 1) : null};
  }).filter(Boolean);
  const totalCl = {nome: TXT.clTotal, v0: g.total, nH: g.comBt ? g.esc.base.N[kH] : null, bH: g.comBt ? g.G.base[kH] : null, nF: proj ? g.esc.base.N[K - 1] : null, nH2: g.total, bH2: g.total, bF: proj ? g.G.base[K - 1] : null};
  const tbl = el('table'), cab = el('tr'), cols = CL.length > 1 ? CL.concat([totalCl]) : CL, corpo = el('tbody');
  cab.append(el('th', {textContent: TXT.classe})); cols.forEach(c => cab.append(el('th', {textContent: c.nome})));
  tbl.append(el('thead', {}, [cab]));
  const linhaT = (rot, f, total) => { const tr = el('tr', {className: total ? 'cl-total' : ''}, [el('td', {textContent: rot})]); cols.forEach(c => tr.append(el('td', {textContent: f(c)}))); corpo.append(tr); };
  linhaT(TXT.aplic, c => fmtR(c.v0)); linhaT(TXT.peso, c => fmtN(c.v0 / g.total * 100, 1) + '%');
  if (g.comBt) { linhaT(TXT.btAno, c => pc(anual(c.v0, c.nH, duBt))); linhaT(TXT.pctCdiB, c => pcdi(anual(c.v0, c.bH, duBt), g.cdiBt)); }
  if (proj) { linhaT(TXT.simAno, c => pc(anual(c.nH2, c.nF, duSim))); linhaT(TXT.pctCdiB, c => pcdi(anual(c.bH2, c.bF, duSim), g.cdiEsc.base)); }
  tbl.append(corpo);
  const tileTotal = tile(TXT.titAplicado, fmtR(g.total), '', modoCart ? [[TXT.pdfAlvo, alvoTxt(cart)], [TXT.pdfVol, fmtN(cart.vol, 2) + '%']] : []);  if (!modoCart) tileTotal.append(el('div', {className: 'tile-classes'}, [tbl])); if (g.temIsento) tileTotal.append(el('p', {className: 'sim-sel', textContent: TXT.grossNota}));
  cards.append(tileTotal);
  const cards2 = el('div', {className: 'resumo-cards sim-tres'});
  if (g.comBt) { const N = g.esc.base.N, B = g.esc.base.B, anG = anualU(g.total, g.G.base[kH], duBt);
    cards.append(tile(TXT.titHoje, fmtR(N[kH]), TXT.backtest + ' · ' + dataTxt(T[g.gi[0]]) + ' – ' + dataTxt(T[g.gi[kH]]) + ' · ' + duracao(g.gi[0], g.gi[kH]),
      [[TXT.bruto, fmtR(B[kH])], [TXT.rentBrutaPeriodo, pc(g.G.base[kH] / g.total - 1)], [TXT.rentBrutaAno, pc(anG)], [TXT.rentBrutaMes, pc(mes(anG))], [TXT.irMedio, fmtN(irMed(B[kH], N[kH]) * 100, 2) + '%'], [TXT.cdiNoPeriodo, pc(Math.pow(1 + g.cdiBt, duBt / 252) - 1)], [TXT.cdiAoAno, pc(g.cdiBt)], [TXT.pctCdi, pcdi(anG, g.cdiBt)], [TXT.realB, g.realBt && g.realBt.b != null ? ipcaTxt(g.realBt.b) : TXT.nd], [TXT.realL, g.realBt && g.realBt.l != null ? ipcaTxt(g.realBt.l) : TXT.nd], [TXT.volat, g.volBt ? fmtN(g.volBt * 100, 2) + '%' : TXT.nd], [TXT.sharpe, sh(anG, g.cdiBt, g.volGBt)]])); }
  if (g.temProj && K - 1 > kH) (g.banda ? ['pess', 'base', 'otim'].map((e, i) => [e, nomesCart()[i]]) : g.mc ? [['pess', TXT.pessMc], ['base', TXT.baseMc], ['otim', TXT.otimMc]] : [['pess', TXT.pess], ['base', TXT.base], ['otim', TXT.otim]]).forEach(([e, nomeE]) => {
    const N = g.esc[e].N, B = g.esc[e].B, anG = anualU(g.total, g.G[e][K - 1], duSim);
    cards2.append(tile(TXT.titProj + ' · ' + nomeE, fmtR(N[K - 1]), TXT.simulacao + ' · ' + dataTxt(T[g.gi[kH]]) + ' – ' + dataTxt(T[g.gi[K - 1]]) + ' · ' + duracao(g.gi[kH], g.gi[K - 1]),
      [[TXT.bruto, fmtR(B[K - 1])], [TXT.rentBrutaPeriodo, pc(g.G[e][K - 1] / g.total - 1)], [TXT.rentBrutaAno, pc(anG)], [TXT.rentBrutaMes, pc(mes(anG))], [TXT.irMedio, fmtN(irMed(B[K - 1], N[K - 1]) * 100, 2) + '%'], [TXT.cdiNoPeriodo, pc(Math.pow(1 + g.cdiEsc[e], duSim / 252) - 1)], [TXT.cdiAoAno, pc(g.cdiEsc[e])], [TXT.pctCdi, pcdi(anG, g.cdiEsc[e])], [TXT.realB, g.realProj && g.realProj[e].b != null ? ipcaTxt(g.realProj[e].b) : TXT.nd], [TXT.realL, g.realProj && g.realProj[e].l != null ? ipcaTxt(g.realProj[e].l) : TXT.nd], [TXT.sharpe, sh(anG, g.cdiEsc[e], g.volGProj)]]));
    if (g.banda) { const b = g.banda[e], an = (campo, x) => anualU(g.total, x[campo][K - 1], duSim), aG = [an('G', b.lo), an('G', b.hi)], aN = [an('N', b.lo), an('N', b.hi)], cN = anualU(g.total, N[K - 1], duSim);
      const faixaT = (a, b2) => a + TXT.faixaA + b2, realF = (r, c, x) => r != null ? faixaT(ipcaTxt((1 + r) * (1 + x[0]) / (1 + c) - 1), ipcaTxt((1 + r) * (1 + x[1]) / (1 + c) - 1).replace(/^IPCA (\+ )?/, '')) : TXT.nd, rp = g.realProj[e];
      const bloco = el('div', {className: 'tile-faixa'}, [el('div', {className: 'tf-tit', textContent: TXT.faixaTit.replace('#', fmtN(1.65 * cart.vol, 2))})].concat(
        [[TXT.liquido, faixaT(fmtR(b.lo.N[K - 1]), fmtR(b.hi.N[K - 1]))], [TXT.rentBrutaAno, faixaT(pc(aG[0]), pc(aG[1]))], [TXT.pctCdi, faixaT(pcdi(aG[0], g.cdiEsc[e]), pcdi(aG[1], g.cdiEsc[e]))], [TXT.faixaRB, realF(rp.b, anG, aG)], [TXT.faixaRL, realF(rp.l, cN, aN)]]
          .map(([r, x]) => el('div', {}, [el('span', {className: 'tl-rot', textContent: r}), el('span', {className: 'tf-v', textContent: x})]))));
      const card = cards2.lastChild; card.insertBefore(bloco, card.querySelector('.tile-linhas')); } });
  const cards4 = el('div', {className: 'resumo-cards sim-bm'}), pp = v => (v > 0 ? '+' : '') + fmtN(v * 100, 2) + ' p.p.';
  if (g.bench) { const b = g.bench, nomesG = {rf: TXT.gRF, fundo: TXT.gFundo, br: TXT.gBR, mu: TXT.gMU};
    const t = tile(TXT.bmTit, b.ir != null ? fmtN(b.ir, 2) : TXT.nd, TXT.bmIR + ' · ' + TXT.bmPesos.replace('#1', fmtN(b.w.cdi * 100, 0)).replace('#2', fmtN(b.w.br * 100, 0)).replace('#3', fmtN(b.w.mu * 100, 0)),
      [[TXT.bmValor, fmtR(b.v[kH])], [TXT.bmRet, pc(b.retB)], [TXT.bmCart, pc(b.retP)], [TXT.bmAlpha, pp(b.alpha)], [TXT.bmTE, b.te != null ? fmtN(b.te * 100, 2) + '%' : TXT.nd]]);
    const tg = el('table'), cg = el('tr'); [TXT.bmGrupo, TXT.peso, TXT.bmCartA, TXT.bmIdxA, TXT.bmDif].forEach(x => cg.append(el('th', {textContent: x}))); tg.append(el('thead', {}, [cg]));
    const bg = el('tbody'); b.grupos.forEach(r => bg.append(el('tr', {}, [nomesG[r.id], fmtN(r.w * 100, 1) + '%', pc(r.ret), pc(r.idx), pp(r.ret - r.idx)].map(x => el('td', {textContent: x}))))); tg.append(bg);
    t.append(el('div', {className: 'tile-classes'}, [tg])); cards4.append(t); }
  if (g.mc && g.mc.bm && proj) { const m = g.mc.bm, w = g.mc.bmPesos;
    cards4.append(tile(TXT.bmSimTit, m.ir != null ? fmtN(m.ir, 2) : TXT.nd, TXT.bmIR + ' · ' + TXT.bmSimSub.replace('#1', fmtN(w.cdi * 100, 0)).replace('#2', fmtN(w.br * 100, 0)).replace('#3', fmtN(w.mu * 100, 0)),
      [[TXT.bmPBate, fmtN(m.pBate * 100, 0) + '%'], [TXT.bmDifMed, m.dif != null ? pp(m.dif) : TXT.nd], [TXT.bmTEMed, m.te != null ? fmtN(m.te * 100, 2) + '%' : TXT.nd]])); }
  const cards5 = el('div', {className: 'resumo-cards sim-risco'});
  if (g.risco) { const r = g.risco, nomeM = k => mesTxt(ymDe(T[g.gi[k]])), totApl = g.ativos.reduce((t, x) => t + (x.V.base[g.kH] || 0), 0), perM = v => v == null ? TXT.nd : v > 0 ? fmtR(v * totApl) + ' · ' + fmtP(-v) : 'R$ 0,00 · 0,00% (' + TXT.pctil5 + fmtP(-v) + ')';
    const linhasR = r.dd > 0 ? [[TXT.ddPico, nomeM(r.pk)], [TXT.ddFundo, nomeM(r.tr)], [TXT.ddRecup, r.rec != null ? (r.rec - r.tr) + (r.rec - r.tr === 1 ? TXT.mes : TXT.meses) : TXT.ddNaoRec]] : [];
    cards5.append(tile(TXT.riscoBt, r.dd > 0 ? fmtP(-r.dd) : TXT.semQueda, TXT.ddMax + ' · ' + TXT.riscoBtSub, linhasR.concat([[TXT.varMes, perM(r.varM)], [TXT.cvarMes, perM(r.cvarM)]]))); }
  if (g.desemp) { const d = g.desemp, nm = k => mesTxt(ymDe(T[g.gi[k]])), mm = x => fmtP(x.v) + ' (' + nm(x.k) + ')', nd = v => v == null ? TXT.nd : fmtN(v, 2);
    cards5.append(tile(TXT.desTit, nd(d.sortino), TXT.sortino + ' · ' + TXT.desSub, [[TXT.calmar, nd(d.calmar)], [TXT.pAcima, fmtN(d.pAcima * 100, 0) + '%'], [TXT.melhorMes, mm(d.melhor)], [TXT.piorMes, mm(d.pior)],
      [TXT.melhor12, d.melhor12 ? mm(d.melhor12) : TXT.nd], [TXT.pior12, d.pior12 ? mm(d.pior12) : TXT.nd], [TXT.beta, nd(d.beta)], [TXT.correl, nd(d.corr)]])); }
  if (g.mc && g.mc.risco && proj) { const r = g.mc.risco, perc = x => fmtR(Math.max(0, x)) + ' · ' + (x > 0 ? '−' : '') + fmtN(Math.max(0, x) / r.N0 * 100, 2) + '%', nomeH = {m: TXT.horM, a: TXT.horA, f: TXT.horF};
    const dest = r.rows.find(x => x.id === 'a') || r.rows[r.rows.length - 1];
    const tt = el('table'), cab = el('tr'); [TXT.cabHor, TXT.cabVar, TXT.cabCvar, TXT.cabP5].forEach(x => cab.append(el('th', {textContent: x}))); tt.append(el('thead', {}, [cab]));
    const cb = el('tbody'); r.rows.forEach(x => cb.append(el('tr', {}, [nomeH[x.id], perc(x.v), perc(x.c), fmtP(x.p)].map(v => el('td', {textContent: v}))))); tt.append(cb);
    const t5 = tile(TXT.riscoSim, fmtR(Math.max(0, dest.v)), TXT.varDest + nomeH[dest.id] + ' · ' + TXT.riscoSimSub,
      [[TXT.cvarDest, perc(dest.c)], [TXT.ddMed, fmtP(-r.ddMed)], [TXT.ddP95, fmtP(-r.ddP95)]]);
    t5.append(el('div', {className: 'tile-classes'}, [tt])); t5.classList.add('largo'); cards5.append(t5); }
  let figDia = null;
  if (g.comBt) { figDia = el('div', {className: 'sim-dia-slot'}); const ph = tile(TXT.dTit, TXT.dCarregando, TXT.dSub, []); if (cards5.firstElementChild) cards5.firstElementChild.after(ph); else cards5.append(ph);
    riscoDia(g).then(d => {
      const pr = (x, tot) => x < 0 ? fmtR(-x * tot) + ' · ' + fmtP(x) : 'R$ 0,00 · 0,00% (' + TXT.pctil5 + fmtP(x) + ')';
      const l = [[TXT.dCvarBt, pr(d.bt.c, d.tot)], [TXT.dPior + ' (' + dataTxt(d.bt.dia) + ')', fmtR(-d.bt.min * d.tot) + ' · ' + fmtP(d.bt.min)], [TXT.dDias, fmtN(d.bt.n, 0)]];
      if (d.sim) l.push([TXT.dVarSim, pr(d.sim.v, d.totSim)], [TXT.dCvarSim, pr(d.sim.c, d.totSim)], [TXT.dPiorSim, pr(d.sim.pior, d.totSim)]);
      if (d.semDia > 0.005) l.push([TXT.dFlat, fmtN(d.semDia * 100, 0) + '%']);
      const novo = tile(TXT.dTit, d.bt.v < 0 ? fmtR(-d.bt.v * d.tot) : 'R$ 0,00', TXT.dVarBt + ' · ' + TXT.dSub + (d.limite ? ' ' + TXT.dLimite : ''), l);
      if (ph.isConnected) ph.replaceWith(novo);
      if (figDia.isConnected) figDia.replaceWith(graficoDia(d));
    }).catch(() => { if (ph.isConnected) ph.replaceWith(tile(TXT.dTit, TXT.nd, TXT.dIndisp, [])); }); }
  const cards3 = el('div', {className: 'resumo-cards sim-mc'});
  if (g.mc && proj) cards3.append(tile(TXT.mcProb, fmtN(g.mc.pBate * 100, 0) + '%', TXT.pBater, [[TXT.pPerda, fmtN(g.mc.pPerde * 100, 0) + '%'], [TXT.pior5, fmtR(g.mc.p5)], [TXT.nTraj, fmtN(g.mc.n, 0)]]));
  cards.classList.add('sim-topo'); resumo.append(cards); if (cards2.children.length) resumo.append(cards2); if (cards3.children.length) resumo2.append(cards3); if (cards4.children.length) resumo2.append(cards4); if (cards5.children.length) resumo2.append(cards5); if (figDia) resumo2.append(figDia);
  g.ativos.forEach(a => {
    const cor = el('span', {className: 'cor'}); cor.style.background = corDe(a.l);
    const Nb = a.N.base, v0 = a.V.base[0];
    const cel = [el('td', {}, [cor, nomeLinha(a.l)]), fmtR(v0), fmtN(v0 / g.total * 100, 1) + '%', fmtR(Nb[kH]), g.comBt ? fmtP(anual(v0, Nb[kH], duBt)) : '–',
      proj ? fmtR(Nb[K - 1]) : '–', proj ? fmtP(anual(v0, Nb[K - 1], duSim)) : '–', proj ? fmtR(a.N.pess[K - 1]) : '–', proj ? fmtR(a.N.otim[K - 1]) : '–', (() => { const pm = piorMes(a); return pm ? pc(pm.r) + ' (' + mesTxt(pm.m) + ')' : TXT.nd; })(), a.p5 != null ? fmtR(a.p5) : TXT.nd, a.rc != null ? fmtN(a.rc * 100, 0) + '%' : TXT.nd];
    tb.append(el('tr', {}, cel.map(v => v instanceof Node ? v : el('td', {textContent: v}))));
  });
  const tbE = document.getElementById('s-est').tBodies[0], nE = document.getElementById('s-est-notas'); tbE.textContent = ''; nE.textContent = '';
  estresseHist(g).forEach(r => {
    tbE.append(el('tr', {}, [r.ep.n, mesTxt(somaYM(r.ep.a, 1)) + TXT.estAte + mesTxt(r.ep.b), pc(r.ret), (r.brl > 0 ? '+' : '') + fmtR(r.brl), pc(r.cdi), r.pior ? r.pior.n + ' (' + pc(r.pior.r) + ')' : TXT.nd].map(v => el('td', {textContent: v}))));
    if (r.sem.length) nE.append(el('p', {className: 'sim-sel', textContent: r.ep.n + TXT.estSem + TXT.estSemTxt + ': ' + r.sem.join(', ') + '.'}));
  });
  g.premissas.forEach(a => av.append(el('p', {className: 'sim-sel', textContent: a})));
  g.avisos.forEach(a => av.append(el('p', {className: 'aviso', textContent: a})));
  document.getElementById('s-nota-graf').textContent = g.temProj ? (g.banda ? TXT.notaCart : g.mc ? TXT.notaMC : TXT.nota) + ' ' + TXT.notaCdi : '';
  document.getElementById('s-disc').hidden = !(g.temProj && K - 1 > kH);
  desenharGraficoSim(g);
}

// ---------- PDF: monta um relatório só para impressão e abre o diálogo "Salvar como PDF" ----------
function gerarPDF() {
  const raiz = document.getElementById('s-pdf') || document.body.appendChild(el('div', {id: 's-pdf'})); raiz.textContent = '';
  const copia = (id, extra) => { const n = document.getElementById(id).cloneNode(true); n.removeAttribute('id'); n.querySelectorAll('[id]').forEach(x => x.removeAttribute('id')); n.hidden = false; (extra || (() => {}))(n); return n; };
  const sec = (tit, ...filhos) => { raiz.append(el('h2', {textContent: tit})); filhos.forEach(f => raiz.append(f)); };
  const hoje = new Date(), cen = A.getCen && P() ? ' · ' + (A.getCen() === 'focus' ? TXT.focus : TXT.curva) : '';
  raiz.append(el('h1', {textContent: TXT.pdfTit}), el('p', {className: 'pdf-sub', textContent: TXT.pdfGerado + hoje.toLocaleDateString(document.documentElement.lang === 'en' ? 'en-US' : 'pt-BR') + ' · ' + (nbtM > 0 && !modoCart ? TXT.pdfPeriodo + A.durTxt({m: nbtM, d: 0}, '') : '') + (fimD > T[HOJE] && P() ? (nbtM > 0 && !modoCart ? ' · ' : '') + TXT.pdfSim + A.durTxt(A.mesesEntre(T[HOJE], fimD), '') + cen + ' · ' + (modoCart || metodo === 'mc' ? TXT.mMC : TXT.mEst) : '')}));
  const lst = el('table'); lst.append(el('thead', {}, [el('tr', {}, (modoCart ? [TXT.cartNome, TXT.aplicado, TXT.pdfAlvo, TXT.pdfVol] : [TXT.ativo, TXT.aplicado]).map(t => el('th', {textContent: t})))]));
  const tb = el('tbody'); (modoCart ? [cart] : linhas).filter(l => l.valor > 0).forEach(l => tb.append(el('tr', {}, (modoCart ? [nomeLinha(l), fmtR(l.valor), alvoTxt(l), fmtN(l.vol, 2) + '%'] : [nomeLinha(l), fmtR(l.valor)]).map(t => el('td', {textContent: t}))))); lst.append(tb);
  sec(TXT.pdfCarteira, lst);
  sec(TXT.pdfResumo, copia('s-resumo'), copia('s-resumo2'));
  const graf = el('div'); graf.append(copia('s-legenda'), copia('s-grafico'), copia('s-nota-graf')); sec(TXT.pdfGraf, graf);
  if (!modoCart) { sec(TXT.pdfAtivos, copia('s-tab')); sec(TXT.pdfEst, copia('s-est'), copia('s-est-notas')); }
  sec(TXT.pdfPremissas, copia('s-avisos'));
  const disc = document.getElementById('s-disc'); if (disc && !disc.hidden) { const d = copia('s-disc'); d.open = true; raiz.append(d); }
  raiz.append(el('p', {className: 'pdf-rodape', textContent: TXT.pdfRodape}));
  const fim = () => { document.body.classList.remove('imprimindo-sim'); raiz.textContent = ''; window.removeEventListener('afterprint', fim); };
  window.addEventListener('afterprint', fim); document.body.classList.add('imprimindo-sim'); window.print();
}

// ---------- controles ----------
const iso = d => A.isoDe(d);
const limFim = () => T[LIM];
const iniEfetivo = () => nbtM > 0 ? T[FIM_MES.get(somaYM(HOJE_YM, -nbtM)) !== undefined ? FIM_MES.get(somaYM(HOJE_YM, -nbtM)) : HOJE] : T[HOJE];
function marcar() {
  passoBt(); passoSim();
  document.getElementById('s-ativos').hidden = modoCart; document.getElementById('s-cart').hidden = !modoCart;
  document.getElementById('s-lp-bt').hidden = modoCart; document.getElementById('s-metodo').hidden = modoCart || !P();
  document.querySelectorAll('#s-montar .chip').forEach(b => b.setAttribute('aria-pressed', String((b.dataset.montar === 'cart') === modoCart)));
  const di = document.getElementById('s-ini'), df = document.getElementById('s-fim');
  di.value = iso(iniEfetivo()); df.value = iso(fimD > T[HOJE] ? fimD : T[HOJE]);
  document.querySelectorAll('#s-cenarios .chip').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.cen === A.getCen())));
  document.querySelectorAll('#s-modos .chip').forEach(b => b.setAttribute('aria-pressed', String((b.dataset.modo === 'pct') === modoPct)));
  document.querySelectorAll('#s-metodos .chip').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.met === metodo)));
}
const passoBt = A.criarPasso(document.getElementById('s-passo-bt'), () => A.durTxt(nbtM > 0 ? {m: nbtM, d: 0} : null, TXT.semBt),
  d => { nbtM = Math.min(Math.max(nbtM + d, 0), MAX_BT); marcar(); recalcular(); }, d => d > 0 ? nbtM < MAX_BT : nbtM > 0);
const passoSim = A.criarPasso(document.getElementById('s-passo-sim'), () => fimD > T[HOJE] ? A.durTxt(A.mesesEntre(T[HOJE], fimD), TXT.semSim) : TXT.semSim,
  d => { const n = Math.min(Math.max(A.deslocaMes(fimD > T[HOJE] ? fimD : T[HOJE], d), T[HOJE]), limFim()); fimD = n > T[HOJE] ? n : 0; marcar(); recalcular(); },
  d => d > 0 ? fimD < limFim() : fimD > T[HOJE]);
const dIni = document.getElementById('s-ini'), dFim = document.getElementById('s-fim');
dIni.max = iso(T[HOJE]); dFim.min = iso(T[HOJE]); dFim.max = iso(limFim());
dIni.addEventListener('change', () => { const d = A.intDe(dIni.value); if (!d) { marcar(); return; } nbtM = d >= T[HOJE] ? 0 : Math.min(Math.max(difYM(Math.floor(d / 100), HOJE_YM), 0), MAX_BT); marcar(); recalcular(); });
dFim.addEventListener('change', () => { const d = A.intDe(dFim.value); if (!d) { marcar(); return; } fimD = d <= T[HOJE] ? 0 : Math.min(d, limFim()); marcar(); recalcular(); });
if (P()) {
  ['curva', 'focus'].filter(k => A.PROJ[k]).forEach(k => { const b = el('button', {type: 'button', className: 'chip', textContent: TXT[k]}); b.dataset.cen = k;
    b.addEventListener('click', () => { A.setCen(k); marcar(); recalcular(); A.atualizar(); }); document.getElementById('s-cenarios').append(b); });
  document.getElementById('s-cenario').hidden = false;
  [['mc', TXT.mMC], ['est', TXT.mEst]].forEach(([k, r]) => { const b = el('button', {type: 'button', className: 'chip', textContent: r}); b.dataset.met = k;
    b.addEventListener('click', () => { metodo = k; marcar(); recalcular(); }); document.getElementById('s-metodos').append(b); });
  document.getElementById('s-metodo').hidden = false;
} else { document.getElementById('s-grupo-futuro').hidden = true; fimD = 0; }
[['brl', TXT.modoBRL], ['pct', TXT.modoPct]].forEach(([k, r]) => { const b = el('button', {type: 'button', className: 'chip', textContent: r}); b.dataset.modo = k;
  b.addEventListener('click', () => { const novo = k === 'pct'; if (novo === modoPct) return;
    if (novo) { if (!(totalPct > 0)) totalPct = Math.round(linhas.reduce((t, l) => t + (l.valor || 0), 0) * 100) / 100 || 350000; linhas.forEach(l => { l.pct = Math.round((l.valor || 0) / totalPct * 1e6) / 1e4; }); document.getElementById('s-tot-pct').value = fmtR(totalPct); }
    modoPct = novo; marcar(); desenharLista(); recalcular(); });
  document.getElementById('s-modos').append(b); });
const totPct = document.getElementById('s-tot-pct');
totPct.addEventListener('input', () => { totalPct = lerValor(totPct.value); if (modoPct) linhas.forEach(l => { l.valor = totalPct * (l.pct || 0) / 100; }); desenharLista(); agendar(); });
totPct.addEventListener('blur', () => { totPct.value = fmtR(totalPct); });
[['ativos', TXT.modoAtivos], ['cart', TXT.modoCart]].forEach(([k, r]) => { const b = el('button', {type: 'button', className: 'chip', textContent: r}); b.dataset.montar = k;
  b.addEventListener('click', () => { modoCart = k === 'cart'; marcar(); recalcular(); });
  document.getElementById('s-montar').append(b); });
const campoC = id => document.getElementById('s-c-' + id);
function mostrarCart() {
  campoC('nome').value = cart.nome; campoC('valor').value = fmtR(cart.valor); campoC('tipo').value = cart.tipo; campoC('taxa').value = cart.taxa; campoC('vol').value = cart.vol; campoC('isento').checked = cart.isento;
  document.getElementById('s-c-taxa-rot').textContent = cart.tipo === 'pcdi' ? TXT.taxaPcdi : TXT.taxaMais;
}
campoC('nome').addEventListener('input', () => { cart.nome = campoC('nome').value; agendar(); });
campoC('valor').addEventListener('input', () => { cart.valor = lerValor(campoC('valor').value); agendar(); });
campoC('valor').addEventListener('blur', () => { campoC('valor').value = fmtR(cart.valor); });
campoC('tipo').addEventListener('change', () => { cart.tipo = campoC('tipo').value; cart.taxa = ALVO_PADRAO[cart.tipo]; mostrarCart(); recalcular(); });
campoC('taxa').addEventListener('input', () => { const v = parseFloat(campoC('taxa').value); if (!isNaN(v)) { cart.taxa = v; agendar(); } });
campoC('vol').addEventListener('input', () => { const v = parseFloat(campoC('vol').value); if (!isNaN(v)) { cart.vol = Math.min(Math.max(v, 0), 60); agendar(); } });
campoC('isento').addEventListener('change', () => { cart.isento = campoC('isento').checked; recalcular(); });
mostrarCart();
document.getElementById('s-add').addEventListener('click', () => { novaLinha('rf'); desenharLista(); recalcular(); });
document.getElementById('s-tot-pct').value = fmtR(totalPct);
document.getElementById('s-por-ativo').addEventListener('change', e => { mostrarAtivos = e.target.checked; recalcular(); });
document.getElementById('s-pdf-btn').addEventListener('click', gerarPDF);
window.simAtualizar = () => { marcar(); recalcular(); };

carregarBench();
const estadoSim = () => ({v: 2, nbtM, fimM: fimD > T[HOJE] ? (m => A.deslocaMes(T[HOJE], m) === fimD ? m : undefined)(A.mesesEntre(T[HOJE], fimD).m) : 0, fimD: fimD > T[HOJE] ? fimD : 0, metodo, modoPct, totalPct, cen: A.getCen(), modoCart, cart: {nome: cart.nome, tipo: cart.tipo, taxa: cart.taxa, vol: cart.vol, valor: cart.valor, isento: cart.isento},
  linhas: linhas.map(l => ({kind: l.kind, valor: l.valor, pct: l.pct, tipo: l.tipo, taxa: l.taxa, isento: l.isento, ir: l.ir, nome: l.nome, fundo: l.fundo, bolsa: l.bolsa, indice: l.indice}))});
function aplicarSim(e) {
  if (!e || !Array.isArray(e.linhas) || !e.linhas.length) return false;
  const ok = x => x && ['rf', 'fundo', 'bolsa', 'indice'].includes(x.kind) && (x.kind !== 'rf' || TIPOS_RF.includes(x.tipo)) && (x.kind !== 'fundo' || (x.fundo && x.fundo.key)) && (x.kind !== 'bolsa' || typeof x.bolsa === 'string');
  const lst = e.linhas.filter(ok).slice(0, MAX_LINHAS); if (!lst.length) return false;
  linhas = []; prox = 1;
  if (Number.isInteger(e.nbtM) && e.nbtM >= 0) nbtM = Math.min(e.nbtM, MAX_BT); else if (typeof e.nbt === 'number' && e.nbt >= 0) nbtM = Math.min(Math.round(e.nbt * 12), MAX_BT);
  if (!document.getElementById('s-grupo-futuro').hidden) {
    const c = d => d > T[HOJE] ? Math.min(d, limFim()) : 0;
    if (Number.isInteger(e.fimM) && e.fimM >= 0) fimD = e.fimM ? c(A.deslocaMes(T[HOJE], e.fimM)) : 0; else if (Number.isInteger(e.fimD) && e.fimD > 0) fimD = c(e.fimD);
    else if (typeof e.nsim === 'number' && e.nsim >= 0) fimD = e.nsim ? c(A.deslocaMes(T[HOJE], Math.round(e.nsim * 12))) : 0; }
  if (e.metodo === 'mc' || e.metodo === 'est') metodo = e.metodo;
  if (e.cen && A.PROJ[e.cen]) A.setCen(e.cen);
  const mp = !!e.modoPct; modoPct = false; totalPct = +e.totalPct > 0 ? +e.totalPct : 500000; document.getElementById('s-tot-pct').value = fmtR(totalPct);
  lst.forEach(x => { const extra = {valor: +x.valor > 0 ? +x.valor : 0, ir: x.ir || '15', isento: !!x.isento, nome: typeof x.nome === 'string' ? x.nome.slice(0, 60) : '', pct: +x.pct || 0};
    if (x.kind === 'rf') { extra.tipo = x.tipo; extra.taxa = isFinite(x.taxa) && x.taxa !== null ? +x.taxa : A.TIPOS[x.tipo].padrao; }
    if (x.kind === 'fundo') extra.fundo = x.fundo; if (x.kind === 'bolsa') extra.bolsa = x.bolsa; if (x.kind === 'indice') extra.indice = typeof x.indice === 'string' ? x.indice : 'IBOV';
    novaLinha(x.kind, extra); });
  modoPct = mp; if (mp) linhas.forEach(l => { l.valor = totalPct * (l.pct || 0) / 100; }); else if (!(e.v >= 2)) { totalPct = Math.round(linhas.reduce((t, l) => t + (l.valor || 0), 0) * 100) / 100; document.getElementById('s-tot-pct').value = fmtR(totalPct); }
  modoCart = !!e.modoCart;
  const c = e.cart;
  if (c && ALVO_PADRAO[c.tipo] !== undefined) Object.assign(cart, {nome: typeof c.nome === 'string' ? c.nome.slice(0, 60) : '', tipo: c.tipo, taxa: isFinite(c.taxa) ? +c.taxa : ALVO_PADRAO[c.tipo], vol: Math.min(Math.max(+c.vol || 0, 0), 60), valor: Math.max(+c.valor || 0, 0), isento: !!c.isento});
  mostrarCart(); marcar(); desenharLista(); recalcular(); A.atualizar(); return true;
}
const memSim = criarMemoria('ap-sim-v1', e => e.modoCart && e.cart ? TXT.cartMem + fmtR(+e.cart.valor || 0) : e.linhas.length + (e.linhas.length === 1 ? TXT.memAtivo1 : TXT.memAtivoN) + fmtR(e.linhas.reduce((t, x) => t + (+x.valor || 0), 0)), 's', aplicarSim);
// carteira de exemplo
function exemplo() {
novaLinha('rf', {tipo: 'pcdi', taxa: 100, valor: 100000});
novaLinha('rf', {tipo: 'pcdi', taxa: 94, valor: 100000, isento: true});
novaLinha('rf', {tipo: 'ipca', taxa: 7, valor: 50000, isento: true});
novaLinha('indice', {indice: 'IBOV', valor: 50000, ir: '15'});
novaLinha('indice', {indice: 'SP500', valor: 50000, ir: '15'});
}
const salvoSim = memSim.ultimo();
if (!(salvoSim && aplicarSim(salvoSim))) { linhas = []; prox = 1; exemplo(); marcar(); desenharLista(); recalcular(); }
const estadoIniSim = JSON.stringify(estadoSim()); let tmrMemSim = 0;
window.agendaMemSim = () => { clearTimeout(tmrMemSim); tmrMemSim = setTimeout(() => { const e = estadoSim(); if (JSON.stringify(e) !== estadoIniSim) memSim.salvar(e); }, 1500); };
memSim.desenhar();
let esperaSim; window.addEventListener('resize', () => { clearTimeout(esperaSim); esperaSim = setTimeout(recalcular, 150); });
}
"""
