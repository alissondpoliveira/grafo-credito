"""Calculadora de retornos históricos (www.alissonprata.io/calculadora), pedido do Alisson em 02/12/2026.

Simula uma aplicação entre duas datas com dados realizados do BCB (coletor/bcb_series.py), sem taxa projetada:
prefixado, % do CDI, CDI +, IPCA +, IGP-M +, dólar + (PTAX), Selic e poupança, com valor bruto e líquido de IR.
O cálculo roda no navegador a partir de calculadora/series.json, montado aqui a partir dos CSVs de dados/bcb/.

Convenções (decisões do Alisson em 02/12/2026):
- Dias úteis são os dias com CDI publicado; o CDI do dia d rende de d até o dia útil seguinte.
- IPCA e IGP-M: mês parcial entra pro rata pelos dias úteis do mês; sem índice publicado, o cálculo para no fim do
  último mês com índice e a página avisa.
- IR: tabela regressiva atual pelos dias corridos, sobre o ganho; isenção marcável; poupança sempre isenta; sem IOF.

Projeção (pedido do Alisson em 02/12/2026; linha contínua, realizado até hoje e cenário depois): dois cenários,
curva de juros da ANBIMA (ETTJ, coletor/anbima_ettj.py) e Focus (coletor/bcb_focus.py). IGP-M e dólar não têm
projeção; poupança pela regra oficial sobre a Selic projetada, com TR constante.
"""

import csv
import json
from datetime import date, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
BCB = RAIZ / "dados" / "bcb"
ETTJ = RAIZ / "dados" / "anbima" / "ettj" / "normalizado"
ANOS_PROJECAO = 11


def _pascoa(a: int) -> date:
    g, c = a % 19, a // 100
    h = (c - c // 4 - (8 * c + 13) // 25 + 19 * g + 15) % 30
    i = h - (h // 28) * (1 - (h // 28) * (29 // (h + 1)) * ((21 - g) // 11))
    j = (a + a // 4 + i + 2 - c + c // 4) % 7
    m = 3 + (i - j + 40) // 44
    return date(a, m, i - j + 28 - 31 * (m // 4))


def _feriados(a: int) -> set:
    """Feriados nacionais (calendário de dias úteis da B3/ANBIMA). Conferido contra os dias com CDI de 2023 a 2026."""
    p = _pascoa(a)
    fixos = [(1, 1), (4, 21), (5, 1), (9, 7), (10, 12), (11, 2), (11, 15), (12, 25)] + ([(11, 20)] if a >= 2024 else [])
    return {date(a, m, d) for m, d in fixos} | {p - timedelta(48), p - timedelta(47), p - timedelta(2), p + timedelta(60)}


def dias_futuros(depois_de: date) -> list[int]:
    """Dias úteis depois da última data realizada até o fim do ano de +ANOS_PROJECAO (anos inteiros, para o Focus)."""
    fim, d, saida = date(depois_de.year + ANOS_PROJECAO, 12, 31), depois_de + timedelta(1), []
    while d <= fim:
        if d.weekday() < 5 and d not in _feriados(d.year):
            saida.append(int(d.strftime("%Y%m%d")))
        d += timedelta(1)
    return saida


def _ettj() -> dict | None:
    arqs = sorted(ETTJ.glob("*/*_vertices.csv"))
    if not arqs:
        return None
    with arqs[-1].open(encoding="utf-8") as f:
        linhas = [r for r in csv.DictReader(f) if r["ettj_pre"] and r["inflacao_implicita"]]
    if not linhas:
        return None
    return {"data": _int(linhas[0]["data_referencia"]), "du": [int(r["du"]) for r in linhas],
            "pre": [float(r["ettj_pre"]) for r in linhas], "impl": [float(r["inflacao_implicita"]) for r in linhas]}


def _focus() -> dict | None:
    try:
        with (BCB / "focus_anual.csv").open(encoding="utf-8") as f:
            linhas = list(csv.DictReader(f))
    except FileNotFoundError:
        return None
    if not linhas:
        return None
    por = lambda ind: {r["ano"]: float(r["mediana"]) for r in linhas if r["indicador"] == ind}
    return {"data": _int(linhas[0]["data_pesquisa"]), "selic": por("Selic"), "ipca": por("IPCA")}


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
    ultimo = date.fromisoformat(cdi[-1][0])
    return {"dias": dias, "cdi": v_cdi, "selic": v_selic, "ptax": v_ptax, "ipca": mensal(ipca), "igpm": mensal(igpm),
            "poup_antiga": poup(antiga), "poup_nova": poup(nova),
            "futuro": dias_futuros(ultimo), "ettj": _ettj(), "focus": _focus()}


CSS = """
.calc{max-width:1200px}
:root{--s1:#257de0;--s2:#f47230;--s3:#00b894;--s4:#f2a600;--s5:#ee7fac;--s6:#008a17;--s7:#6a4ce2;--s8:#ec4647;--sombra:0 1px 2px rgba(16,16,15,.04),0 4px 16px rgba(16,16,15,.05)}
@media (prefers-color-scheme:dark){:root:where(:not([data-theme="light"])){--s1:#338ced;--s2:#e76624;--s3:#00a888;--s4:#d28e05;--s5:#e24d8b;--s6:#0aac23;--s7:#9887ef;--s8:#eb6263;--sombra:0 1px 2px rgba(0,0,0,.3)}}
:root[data-theme="dark"]{--s1:#338ced;--s2:#e76624;--s3:#00a888;--s4:#d28e05;--s5:#e24d8b;--s6:#0aac23;--s7:#9887ef;--s8:#eb6263;--sombra:0 1px 2px rgba(0,0,0,.3)}
.calc-grid section,.calc-grid details{margin:0}
.calc-topo{margin-bottom:22px}.calc-topo h1{margin-bottom:.4rem}
.calc-grid{display:grid;grid-template-columns:minmax(0,1fr);gap:20px;align-items:start}
.calc-lado{display:flex;flex-direction:column;gap:16px}
.calc-lado .painel.param{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:14px 28px;align-items:start}
.calc-lado .painel.param>h2,.calc-lado .painel.param>.aviso,.calc-lado .painel.param>.intervalo{grid-column:1/-1}
.calc-lado .painel.param .campo,.calc-lado .painel.param .datas{margin:0}
.calc-lado .painel.param{grid-auto-flow:dense}
.param .campo:has(.grupo-chips),.param>.grupo-chips{grid-column:1/-1}
.param .campo:has(.grupo-chips){display:flex;flex-direction:column;gap:8px}
.param .grupo-chips{display:flex;flex-direction:row;align-items:center;flex-wrap:wrap;gap:8px 14px;margin:0}
.param .grupo-chips .sub{flex:0 0 190px;margin:0}
.param .grupo-chips .chips{flex:1 1 0;min-width:0}
@media (max-width:700px){.param .grupo-chips .sub{flex:1 1 100%}}
.linhas-param{grid-column:1/-1;display:flex;flex-direction:column;gap:14px}
.lp{display:flex;flex-wrap:wrap;align-items:center;gap:8px 16px}.lp[hidden]{display:none}
.lp>.rotulo{flex:0 0 150px;margin:0;font-size:.8rem;font-weight:500;color:var(--ink-3)}
.lp>.passo,.lp>.chips{flex:0 0 300px;max-width:100%;min-width:0}
.lp>.lp-extra{flex:1 1 220px;min-width:0;margin:0}.lp>.campo.lp-extra input{max-width:220px}
.lp>.desc-txt{font-size:.78rem;line-height:1.45;color:var(--ink-3)}.desc-txt p{margin:0 0 6px}.desc-txt p:last-child{margin:0}.desc-txt b{color:var(--ink-2);font-weight:600}
.passo{display:flex;align-items:center;gap:6px}.passo[hidden]{display:none}
.passo button{font:inherit;font-weight:600;flex:0 0 38px;height:36px;border-radius:10px;border:1px solid var(--line-2);background:var(--bg);color:var(--ink);cursor:pointer;line-height:1;padding:0}
.passo button:hover:not(:disabled){border-color:var(--accent);color:var(--accent)}.passo button:disabled{opacity:.35;cursor:default}
.passo output{flex:1 1 0;min-width:0;text-align:center;font-size:.84rem;line-height:1.25;font-variant-numeric:tabular-nums;color:var(--ink)}
@media (max-width:700px){.lp>.rotulo{flex:1 1 100%}.lp>.passo,.lp>.chips{flex:1 1 100%}}
.calc-resultados{display:flex;flex-direction:column;gap:16px;min-width:0}
.calc-tabelas{display:flex;flex-direction:column;gap:16px;margin-top:16px}
.calc-tabelas section,.calc-tabelas details{margin:0}
.painel{background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:20px;box-shadow:var(--sombra)}
.painel h2{font-size:1.05rem;margin:0 0 .9rem;font-family:Inter,system-ui,sans-serif;font-weight:600;letter-spacing:0}
.campo{display:flex;flex-direction:column;gap:6px;font-size:.78rem;font-weight:500;color:var(--ink-3);margin-bottom:14px}
.campo .rotulo{display:block}
.grupo-chips{display:flex;flex-direction:column;gap:6px;margin-bottom:12px}.grupo-chips .sub{font-size:.72rem;color:var(--ink-3)}
#c-cenario[hidden]{display:none}
.intervalo{background:var(--surface-2);border-radius:10px;padding:8px 12px;margin:0 0 14px;display:flex;flex-direction:column;gap:4px;font-size:.82rem}
.intervalo[hidden]{display:none}.intervalo div{display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap}
.intervalo b{font-weight:600;color:var(--ink)}.intervalo span{color:var(--ink-2);font-variant-numeric:tabular-nums}
.datas{display:grid;grid-template-columns:1fr 1fr;gap:10px}.datas .campo{margin-bottom:0}
.calc input,.calc select{font:inherit;font-size:.95rem;color:var(--ink);background:var(--bg);border:1px solid var(--line-2);border-radius:10px;padding:8px 10px;min-height:40px;width:100%;transition:border-color .15s,box-shadow .15s}
.calc input:focus,.calc select:focus{outline:none;border-color:var(--accent);box-shadow:0 0 0 3px color-mix(in srgb,var(--accent) 20%,transparent)}
.calc input[type=checkbox]{width:16px;height:16px;min-height:0;accent-color:var(--accent);padding:0}
.chips{display:flex;flex-wrap:wrap;gap:6px}
.chip{font:inherit;font-size:.82rem;font-weight:500;color:var(--ink-2);background:var(--bg);border:1px solid var(--line-2);border-radius:999px;padding:5px 12px;cursor:pointer;min-height:32px}
.chip:hover{border-color:var(--accent);color:var(--accent)}
.chip[aria-pressed="true"]{background:var(--accent);border-color:var(--accent);color:var(--surface)}
.aplicacoes{list-style:none;padding:0;margin:0 0 12px;display:flex;flex-direction:column;gap:10px}
.aplicacoes li{border:1px solid var(--line);border-radius:12px;padding:10px 12px;background:var(--bg);display:flex;flex-wrap:wrap;align-items:center;gap:8px 14px}
.ap-cab{display:flex;align-items:center;gap:8px;flex:0 0 240px;max-width:100%}.ap-cab select{flex:1}
.ap-linha{display:flex;align-items:center;gap:10px;flex:1 1 420px;min-width:0}
.aplicacoes li>.remover{margin-left:auto}
.aplicacoes li>.sim-sel{flex:1 1 100%;margin:0}.ap-linha input[type=number]{width:96px;flex:none}
.ap-linha .unid{font-size:.8rem;color:var(--ink-3);flex:1}
.cor{width:10px;height:10px;border-radius:50%;flex:none;display:inline-block}
.isento{display:flex;align-items:center;gap:6px;font-size:.82rem;color:var(--ink-2);white-space:nowrap;cursor:pointer}
.remover{font:inherit;font-size:1.1rem;line-height:1;width:32px;height:32px;flex:none;border:1px solid transparent;background:transparent;color:var(--ink-3);border-radius:8px;cursor:pointer}
.remover:hover{color:var(--ink);border-color:var(--line-2)}
.hist{display:flex;flex-wrap:wrap;align-items:center;gap:8px 10px;margin:0 0 14px;padding:10px 12px;border:1px dashed var(--line-2);border-radius:12px}
.hist[hidden]{display:none}
.hist .rotulo{font-size:.78rem;color:var(--ink-3);flex:1 1 100%}.hist .rotulo small{font-weight:400}
.hist .chip{font-size:.76rem;min-height:30px}
.hist-limpar{font:inherit;font-size:.76rem;color:var(--ink-3);background:none;border:0;text-decoration:underline;cursor:pointer;padding:4px}
.adicionar{font:inherit;font-size:.9rem;font-weight:500;width:100%;min-height:40px;border:1px dashed var(--line-2);background:transparent;color:var(--ink-2);border-radius:12px;cursor:pointer}
.adicionar::before{content:"+ "}
.adicionar:hover:not(:disabled){border-color:var(--accent);color:var(--accent)}.adicionar:disabled{opacity:.5;cursor:default}
.aviso{font-size:.82rem;color:var(--ink-3);margin:.2rem 0 0}
#c-avisos .aviso{background:var(--surface-2);border-radius:10px;padding:8px 12px;color:var(--ink-2);margin:0 0 6px}
.resumo{display:flex;flex-direction:column;gap:20px}
.resumo-tit{font-size:1.05rem;margin:0 0 10px;font-family:Inter,system-ui,sans-serif;font-weight:600;letter-spacing:0}
.resumo-cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(290px,100%),1fr));gap:16px}
.tile{position:relative;background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:20px;box-shadow:var(--sombra);display:flex;flex-direction:column;gap:2px}
.tile.melhor{border-color:var(--accent)}
.tile-nome{display:flex;align-items:center;gap:8px;font-size:.85rem;font-weight:600;color:var(--ink)}
.tile-rot{font-size:.66rem;font-weight:600;letter-spacing:.04em;text-transform:uppercase;color:var(--ink-3);margin-top:14px}
.tile-valor{font-size:1.6rem;font-weight:600;letter-spacing:-.01em;font-variant-numeric:tabular-nums;line-height:1.2;margin-top:2px}
.tile-datas{font-size:.72rem;color:var(--ink-3);margin:6px 0 0;font-variant-numeric:tabular-nums}
.tile-ir{font-size:.72rem;color:var(--ink-2);margin-top:2px}
.tile-linhas{display:flex;flex-direction:column;gap:6px;margin-top:14px;padding-top:12px;border-top:1px solid var(--line);font-size:.85rem}
.tile-linhas div{display:flex;justify-content:space-between;align-items:baseline;gap:12px}.tile-linhas .tl-rot{color:var(--ink-3);flex:1 1 auto;min-width:0}
.tile-linhas .tl-v{font-weight:500;color:var(--ink);font-variant-numeric:tabular-nums;flex:none;white-space:nowrap;text-align:right}
.tab-per{font-size:.82rem;font-weight:400;color:var(--ink-3);margin-left:8px}
.tile-dados{display:grid;grid-template-columns:minmax(52px,auto) repeat(3,1fr);gap:8px 6px;align-items:center;margin:14px 0 0;padding-top:12px;border-top:1px solid var(--line);font-variant-numeric:tabular-nums}
.tile-dados .td-cab{font-size:.68rem;color:var(--ink-3);text-align:center}.tile-dados .td-lin{font-size:.72rem;font-weight:600;color:var(--ink-3)}
.tile-dados .td-v{font-size:.85rem;font-weight:500;text-align:center;white-space:nowrap}
.selo{align-self:flex-start;font-size:.68rem;font-weight:600;color:var(--accent);background:color-mix(in srgb,var(--accent) 12%,transparent);border-radius:999px;padding:2px 8px;margin-top:10px}
.tabela-wrap{overflow-x:auto;scroll-snap-type:x mandatory}
.tabela-wrap th:not(:first-child),.tabela-wrap td:not(:first-child){scroll-snap-align:start}
.tabela-wrap th:first-child,.tabela-wrap td:first-child{position:sticky;left:0;z-index:1;background:var(--surface);box-shadow:1px 0 0 var(--line)}
.calc table{border-collapse:collapse;width:100%;font-size:.85rem;font-variant-numeric:tabular-nums}
.calc th{font-size:.68rem;letter-spacing:.03em;text-transform:uppercase;color:var(--ink-3);font-weight:600;text-align:right;padding:8px 6px;border-bottom:1px solid var(--line-2);vertical-align:bottom;line-height:1.3}
.calc td{text-align:right;padding:10px 6px;border-bottom:1px solid var(--line);white-space:nowrap}
.calc tbody tr:last-child td{border-bottom:0}
.calc th{background:var(--surface);position:static;cursor:default}
.calc th,.calc td{padding-left:10px;padding-right:10px}.calc th:first-child,.calc td:first-child{padding-left:6px}
.calc tbody tr:hover td{background:color-mix(in srgb,var(--accent) 7%,transparent)}
.calc tbody tr:hover td:first-child{background:color-mix(in srgb,var(--accent) 9%,var(--surface))}
#p-sim .pos{color:var(--alta)}#p-sim .neg{color:var(--queda)}
.resumo-cards>.tile{min-width:0}@media(max-width:600px){.tile-linhas .tl-v{white-space:normal}}
.calc th:first-child,.calc td:first-child{text-align:left}
.calc td .cor{margin-right:8px}
.legenda{display:flex;flex-wrap:wrap;gap:6px 16px;font-size:.82rem;color:var(--ink-2);margin:0 0 10px}
.legenda span{display:inline-flex;align-items:center;gap:6px}
.grafico{position:relative}
.grafico svg{width:100%;height:auto;display:block;overflow:visible}
.grafico .eixo text{fill:var(--ink-3);font-size:11px;font-family:Inter,system-ui,sans-serif}
.grafico .grade{stroke:var(--line);stroke-width:1}
.grafico .linha{fill:none;stroke-width:2;stroke-linejoin:round;stroke-linecap:round}
.grafico .rotulo{font-size:11px;fill:var(--ink-2);font-family:Inter,system-ui,sans-serif}
.grafico .linha.proj{stroke-dasharray:5 4}
.grafico .hoje{stroke:var(--ink-2);stroke-width:1}
.grafico .hoje-rot{font-size:11px;fill:var(--ink-2);font-family:Inter,system-ui,sans-serif;font-weight:600}
.grafico .mira{stroke:var(--ink-3);stroke-width:1;stroke-dasharray:3 3}
.dica{position:absolute;pointer-events:none;background:var(--surface);border:1px solid var(--line-2);border-radius:10px;padding:8px 10px;font-size:.8rem;box-shadow:0 4px 16px rgba(0,0,0,.12);min-width:190px;z-index:5}
.dica b{display:block;margin-bottom:4px;font-weight:600}
.dica div{display:flex;align-items:center;gap:10px;justify-content:space-between}.dica div span{display:inline-flex;align-items:center;gap:6px}
.metodo summary{cursor:pointer;font-weight:600;font-size:1.05rem;list-style-position:outside}
.metodo ul{font-size:.88rem;color:var(--ink-2);margin:.8rem 0 0;padding-left:1.1rem}.metodo li{margin:.35rem 0}
.calc .nota{font-size:.8rem;color:var(--ink-3);margin:.7rem 0 0}
.calc .intro-sec{font-size:.88rem;color:var(--ink-2);margin:0 0 12px}
.jan-tam{margin:0 0 12px}
.grafico .janela{fill:color-mix(in srgb,var(--accent) 12%,transparent);stroke:var(--accent);stroke-width:1.5;cursor:grab}
.grafico .janela:active{cursor:grabbing}
.grafico .zero{stroke:var(--ink-3);stroke-width:1}
.grafico .ponto{stroke:var(--surface);stroke-width:1.5}
#c-jan-graf svg{touch-action:pan-y;user-select:none}
#c-jan-pos{min-height:0;margin:8px 0 2px;box-shadow:none}
#c-jan-pos::-webkit-slider-runnable-track{background:var(--line-2)}#c-jan-pos::-moz-range-track{background:var(--line-2)}
.jan-per{font-size:.85rem;color:var(--ink-2);margin:2px 0 12px;font-variant-numeric:tabular-nums}
.jr-cab,.jr-linha{display:grid;grid-template-columns:28px minmax(200px,1.6fr) 1.4fr 84px 84px;gap:10px;align-items:center}
.jr-cab{font-size:.68rem;color:var(--ink-3);padding:0 11px 6px}.jr-cab span:nth-child(n+4){text-align:right}
.jr-lista{list-style:none;margin:0;padding:0;position:relative}
.jr-linha{position:absolute;left:0;right:0;top:0;height:46px;padding:0 10px;border:1px solid var(--line);border-radius:10px;background:var(--bg);transition:transform .35s ease,border-color .2s}
.jr-linha.lider{border-color:var(--accent)}
.jr-pos{font-weight:700;font-variant-numeric:tabular-nums;color:var(--ink-2);text-align:center}
.jr-nome{display:flex;flex-direction:column;min-width:0}.jr-nome .tile-nome{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.jr-hist{font-size:.66rem;color:var(--ink-3);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font-variant-numeric:tabular-nums}
.jr-trilho{position:relative;height:14px;background:var(--surface-2);border-radius:4px}
.jr-zero{position:absolute;top:-3px;bottom:-3px;width:1px;background:var(--ink-3)}
.jr-barra{position:absolute;top:0;bottom:0;border-radius:4px;transition:left .25s ease,width .25s ease}
.jr-v{text-align:right;font-variant-numeric:tabular-nums;font-size:.88rem;font-weight:500;white-space:nowrap}.jr-aa{font-weight:700}
@media (max-width:600px){.jr-cab,.jr-linha{grid-template-columns:24px 1fr 66px 66px;column-gap:8px}.jr-cab span:nth-child(3){display:none}
.jr-linha{grid-template-areas:"pos nome nome nome" "pos trilho ac aa";height:58px;row-gap:4px;align-content:center}
.jr-pos{grid-area:pos}.jr-nome{grid-area:nome}.jr-trilho{grid-area:trilho;height:8px}.jr-ac{grid-area:ac}.jr-aa{grid-area:aa}
.jr-hist{display:none}.jr-v{font-size:.8rem}}
@media (prefers-reduced-motion:reduce){.jr-linha,.jr-barra{transition:none}}
@media (max-width:900px){.ap-cab{flex:1 1 100%}}
/* partes da página (11/12/2026): índice no topo e cada parte com número, título e uma linha de descrição */
.calc-indice{display:flex;flex-wrap:wrap;gap:6px;margin:0 0 32px}
.calc-indice a{font-size:.82rem;font-weight:500;color:var(--ink-2);background:var(--surface);border:1px solid var(--line-2);border-radius:999px;padding:5px 12px;text-decoration:none}
.calc-indice a:hover{border-color:var(--accent);color:var(--accent)}
.parte{margin:0 0 48px;scroll-margin-top:16px}
.parte-cab{margin:0 0 18px;padding:0 0 12px;border-bottom:1px solid var(--line)}
.parte-tit{display:flex;align-items:center;gap:10px;font-size:1.35rem;margin:0}
.parte-num{display:inline-flex;align-items:center;justify-content:center;width:28px;height:28px;border-radius:50%;background:var(--accent);color:var(--surface);font:600 .85rem Inter,system-ui,sans-serif;flex:none}
.parte-desc{font-size:.92rem;color:var(--ink-2);margin:.5rem 0 0;max-width:820px}
.parte>.painel+.painel{margin-top:16px}
.parte>section.painel,.parte>details.painel{margin:0}
/* dólar no funil */
.usd-topo{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:10px;margin:0 0 18px}
@media (max-width:600px){.usd-topo{grid-template-columns:1fr 1fr;gap:8px}.usd-num.destaque{grid-column:1/-1}.usd-num .v{font-size:1.05rem}}
.usd-num{border:1px solid var(--line);border-radius:12px;padding:10px 12px;background:var(--bg)}
.usd-num .rot{font-size:.66rem;font-weight:600;letter-spacing:.04em;text-transform:uppercase;color:var(--ink-3)}
.usd-num .v{font-size:1.2rem;font-weight:600;font-variant-numeric:tabular-nums;margin-top:2px}
.usd-num .sub{font-size:.72rem;color:var(--ink-3);margin-top:2px}
.usd-num.destaque{border-color:var(--accent)}.usd-num.destaque .v{font-size:1.5rem}
.usd-regua{position:relative;display:flex;height:14px;border-radius:7px;overflow:visible;margin:6px 0 0}
.usd-regua span{height:100%}
.usd-regua .z-fora-b{background:color-mix(in srgb,var(--s3) 40%,transparent);border-radius:7px 0 0 7px}
.usd-regua .z-baixo{background:color-mix(in srgb,var(--s3) 22%,transparent)}
.usd-regua .z-meio{background:var(--line)}
.usd-regua .z-cima{background:color-mix(in srgb,var(--s8) 22%,transparent)}
.usd-regua .z-fora-c{background:color-mix(in srgb,var(--s8) 40%,transparent);border-radius:0 7px 7px 0}
.usd-marca{position:absolute;top:-5px;width:4px;height:24px;margin-left:-2px;border-radius:2px;background:var(--ink);transition:left .3s ease}
.usd-regua-rot{position:relative;height:16px;font-size:.7rem;color:var(--ink-3);margin-top:4px}
.usd-regua-rot span{position:absolute;transform:translateX(-50%);white-space:nowrap}
.usd-leitura{font-size:1rem;font-weight:600;margin:16px 0 4px}
.grafico .faixa{fill:color-mix(in srgb,var(--s1) 10%,transparent);stroke:none}
.grafico .banda{fill:none;stroke:var(--ink-3);stroke-width:1}
.grafico .media{fill:none;stroke:var(--ink-3);stroke-width:1.2;stroke-dasharray:4 4}
@media (prefers-reduced-motion:reduce){.usd-marca{transition:none}}
"""

CORPO = """<header class="calc-topo">
<div class="kicker">Ferramenta</div>
<h1>Calculadora de retornos</h1>
<p class="dek">Quanto teria rendido uma aplicação entre duas datas, com os índices que de fato aconteceram: CDI, Selic, IPCA, IGP-M, dólar e poupança, a partir das séries do Banco Central. Compare até oito aplicações lado a lado, em valor bruto e líquido de IR: o backtest mostra como cada uma se comportou até hoje, e a simulação, como se comporta daqui para frente com o que a curva de juros precifica ou o que os economistas do Focus esperam.</p>
</header>
<!--AVISO_CALC-->
<p class="calc-indice"><a href="#p-calc">Calculadora</a><a href="#p-sim">Simulador de carteiras</a><a href="#p-janelas">Janelas móveis</a><a href="#p-anos">Ano a ano</a><a href="#p-dolar">Dólar no funil</a><a href="#p-metodo">Como é calculado</a></p>
<section class="parte" id="p-calc">
<div class="parte-cab"><h2 class="parte-tit"><span class="parte-num">1</span>Calculadora</h2>
<p class="parte-desc">Escolha o valor, o período e as aplicações. Os cartões, o gráfico e as tabelas mostram o backtest, até hoje, e a simulação, daqui para frente.</p></div>
<div class="calc-grid">
<aside class="calc-lado">
<section class="painel">
<h2>Aplicações</h2>
<div class="hist" id="c-hist" hidden><span class="rotulo">Seus últimos preenchimentos <small>(salvos só neste navegador, nada é enviado)</small></span><span class="chips" id="c-hist-lista"></span><button type="button" class="hist-limpar" id="c-hist-limpar">Limpar histórico</button></div>
<ul class="aplicacoes" id="c-lista"></ul>
<button type="button" class="adicionar" id="c-add">Adicionar aplicação</button>
</section>
<section class="painel param">
<h2>Simulação</h2>
<label class="campo">Valor aplicado<input id="c-valor" type="text" inputmode="numeric" autocomplete="off" value="R$ 10.000,00"></label>
<div class="linhas-param">
<div class="lp"><span class="rotulo">Backtest</span><div class="passo" id="c-passo-bt"></div><label class="campo lp-extra">Data inicial<input id="c-ini" type="date"></label></div>
<div class="lp"><span class="rotulo" id="c-rot-fim">Simulação</span><div class="passo" id="c-passo-sim"></div><label class="campo lp-extra">Data final<input id="c-fim" type="date"></label></div>
<div class="lp" id="c-cenario" hidden><span class="rotulo">Cenário da simulação</span><div class="chips" id="c-cenarios"></div>
<div class="desc-txt lp-extra"><p><b>Curva de mercado:</b> juros e inflação pelas taxas a termo da curva da ANBIMA. Já embute prêmios, então tende a ficar acima do que o mercado espera.</p>
<p><b>Focus:</b> juros e inflação pelas medianas do boletim Focus, do Banco Central (Selic de fim de ano e IPCA); o CDI fica 0,10 ponto abaixo da Selic.</p></div></div>
</div>
<div class="intervalo" id="c-intervalo" aria-live="polite" hidden></div>
<p class="aviso" id="c-base"></p>
</section>
</aside>
<div class="calc-resultados">
<section class="resumo" id="c-resumo" aria-live="polite"></section>
<div id="c-avisos"></div>
<section class="painel">
<h2>Evolução do valor bruto: backtest e simulação</h2>
<div class="legenda" id="c-legenda"></div>
<div class="grafico" id="c-grafico"></div>
<p class="aviso" id="c-gu-nota" hidden></p>
</section>
</div>
</div>
<div class="calc-tabelas">
<section class="painel" id="c-sec-bt">
<h2>Backtest<span class="tab-per" id="c-per-bt"></span></h2>
<div class="tabela-wrap"><table id="c-tab-bt"><thead><tr><th>Aplicação</th><th>Valor aplicado</th><th>Valor bruto</th><th>Rentabilidade bruta</th><th>Ao mês (bruto)</th><th>Ao ano (bruto)</th><th>% do CDI</th><th>IR</th><th>Valor líquido</th><th>Rentabilidade líquida</th></tr></thead><tbody></tbody></table></div>
<div id="c-av-bt"></div>
</section>
<section class="painel" id="c-sec-sim">
<h2>Simulação<span class="tab-per" id="c-per-sim"></span></h2>
<div class="tabela-wrap"><table id="c-tab-sim"><thead><tr><th>Aplicação</th><th>Valor aplicado</th><th>Valor bruto</th><th>Rentabilidade bruta</th><th>Ao mês (bruto)</th><th>Ao ano (bruto)</th><th>% do CDI</th><th>IR</th><th>Valor líquido</th><th>Rentabilidade líquida</th></tr></thead><tbody></tbody></table></div>
<div id="c-av-sim"></div>
</section>
</div>
</section>
<!--SIMULADOR-->
<section class="parte" id="p-janelas">
<div class="parte-cab"><h2 class="parte-tit"><span class="parte-num">3</span>Janelas móveis</h2>
<p class="parte-desc">Como as aplicações escolhidas na calculadora se comportaram em janelas de tamanho fixo ao longo de toda a história, e no futuro pelo cenário da simulação.</p></div>
<section class="painel" id="c-sec-jan">
<h2>Retorno bruto ao ano em janelas móveis</h2>
<p class="intro-sec">Escolha o tamanho da janela e arraste o destaque no gráfico, ou use a barra abaixo dele. Cada ponto da linha é o retorno bruto ao ano de uma janela e fica dentro dela, onde está a bolinha no destaque; depois de hoje, pelo cenário da simulação. Embaixo, o ranking das aplicações na janela, que se reordena enquanto ela se move. Nos isentos, o retorno é o bruto equivalente a um tributado (gross up), com o IR pela tabela regressiva no prazo da janela.</p>
<div class="chips jan-tam" id="c-jan-tam"></div>
<div class="legenda" id="c-jan-leg"></div>
<div class="grafico" id="c-jan-graf"></div>
<input type="range" id="c-jan-pos" aria-label="Fim da janela">
<p class="jan-per" id="c-jan-per" aria-live="polite"></p>
<div class="jan-rank" id="c-jan-rank"></div>
</section>
</section>
<!--TABELA_ANOS-->
<section class="parte" id="p-dolar">
<div class="parte-cab"><h2 class="parte-tit"><span class="parte-num">5</span>Dólar no funil</h2>
<p class="parte-desc">Onde o dólar de hoje está em relação ao próprio momento recente, pelas bandas de Bollinger sobre a PTAX de venda do Banco Central. O funil acompanha o preço todo dia, então a leitura é sempre em volta do patamar atual, e não de números antigos.</p></div>
<section class="painel" id="c-sec-usd">
<h2>PTAX de venda e bandas de Bollinger</h2>
<div class="chips jan-tam" id="c-usd-tam"></div>
<div class="usd-topo" id="c-usd-num"></div>
<div class="usd-regua" id="c-usd-regua"><span class="z-fora-b"></span><span class="z-baixo"></span><span class="z-meio"></span><span class="z-cima"></span><span class="z-fora-c"></span><i class="usd-marca" id="c-usd-marca"></i></div>
<div class="usd-regua-rot"><span id="c-usd-rot-b">Banda de baixo</span><span id="c-usd-rot-m">Média</span><span id="c-usd-rot-c">Banda de cima</span></div>
<p class="usd-leitura" id="c-usd-leitura" aria-live="polite"></p>
<p class="nota" id="c-usd-alerta"></p>
<div class="legenda" id="c-usd-leg"></div>
<div class="grafico" id="c-usd-graf"></div>
<p class="nota">Leitura estatística do momento, não recomendação de compra ou venda. Em tendência forte, o dólar pode andar colado numa banda por semanas: estar perto da banda de baixo não garante que ele não caia mais, nem perto da de cima, que ele não suba mais.</p>
</section>
</section>
<details class="painel metodo parte" id="p-metodo">
<summary>Como é calculado</summary>
<ul>
<li>Fonte: séries do Banco Central (SGS), as mesmas da Calculadora do Cidadão: CDI (12), Selic (11), dólar PTAX de venda (1), IPCA (433), IGP-M (189) e poupança (25 e 195). Atualizadas todo dia útil à noite.</li>
<li>Dias úteis são os dias com CDI publicado. A aplicação começa no primeiro dia útil a partir da data inicial; o CDI de cada dia rende até o dia útil seguinte.</li>
<li>Prefixado: (1 + taxa) elevado a dias úteis ÷ 252. % do CDI e CDI +: CDI acumulado dia a dia, multiplicado pelo percentual ou somado ao spread em composição. Selic: Selic diária acumulada.</li>
<li>IPCA + e IGP-M +: índice mensal acumulado, com o mês parcial pro rata pelos dias úteis, mais a taxa real em composição. Sem índice publicado para o fim do período, o cálculo para no fim do último mês com índice.</li>
<li>Dólar +: variação da PTAX de venda entre o início e o fim, mais a taxa ao ano. Sem IOF de câmbio nem custo de conversão.</li>
<li>Poupança: rende na data de aniversário, mês a mês, pela regra da data do depósito (antiga até 03/05/2012, nova a partir de 04/05/2012). Depósitos nos dias 29, 30 e 31 fazem aniversário no dia 1. O que não completa o mês não rende.</li>
<li>IR: tabela regressiva atual sobre o ganho, pelos dias corridos (22,5% até 180 dias, 20% até 360, 17,5% até 720 e 15% acima), aplicada a qualquer período para os resultados serem comparáveis, embora a tabela só exista desde 2005. Aplicações marcadas como isentas e a poupança não pagam IR. IOF de resgates com menos de 30 dias fica de fora.</li>
<li>Ao ano: rentabilidade anualizada pela base de 252 dias úteis. Ao mês: a taxa mensal equivalente à anual, (1 + ao ano) elevado a 1/12, menos 1. % do CDI: ganho bruto da aplicação dividido pelo ganho do CDI no mesmo período.</li>
<li>Backtest e simulação: o backtest vai da data inicial até hoje, com dados realizados; a simulação vai de hoje até a data final, com o cenário escolhido. Cada tabela trata a sua janela como uma aplicação própria, com o IR pelo prazo dela; o gráfico emenda as duas, tracejado depois de hoje. Com zero anos de backtest ou de simulação, a página mostra só a outra janela.</li>
<li>Cenários da simulação. Curva de mercado: CDI e Selic pelas taxas a termo da curva prefixada da ANBIMA (ETTJ), interpolada a termo constante entre os vértices; IPCA pela inflação implícita a termo da mesma curva. As duas embutem prêmios (de prazo e de risco de inflação), então tendem a ficar acima do que o mercado de fato espera. Focus: medianas anuais das expectativas de Selic (fim de ano) e IPCA coletadas pelo Banco Central; a Selic varia em linha reta entre os fins de ano e fica constante depois do último ano da pesquisa, e o CDI fica 0,10 ponto abaixo dela. Horizonte de até 10 anos, o limite da curva prefixada.</li>
<li>Na simulação, o prefixado segue a taxa contratada; a poupança segue a regra oficial sobre a Selic projetada (0,5% ao mês acima de 8,5% de Selic, 70% da Selic abaixo disso), com a TR constante no último valor. IGP-M e dólar não têm projeção: o cálculo para no último dado e a página avisa. Meses de IPCA ainda não publicados entram pelo cenário escolhido.</li>
<li>Janelas móveis: para cada data, o retorno bruto da janela de tamanho fixo (em dias úteis: 126 para 6 meses, 252 por ano), desenhado dentro da própria janela (no início dela na primeira janela, no fim dela a partir da que termina hoje e proporcional entre as duas), anualizado pela base de 252 dias úteis. Depois de hoje, as janelas usam o cenário da simulação. A pior e a melhor janela consideram só janelas inteiras no histórico. Na poupança, a janela que começa antes de 04/05/2012 segue a regra antiga e a que começa depois, a nova; os créditos seguem o aniversário do primeiro dia da série, uma aproximação que pode deslocar um crédito mensal em janelas curtas.</li>
<li>Ano a ano: a mesma tabela da página de Regimes, com índices de mercado (ANBIMA, B3 e Yahoo Finance) que não entram como aplicação na calculadora.</li>
<li>Dólar no funil: bandas de Bollinger sobre a PTAX de venda. A linha do meio é a média móvel simples dos últimos 20, 50 ou 100 dias úteis, e as bandas ficam a 2 desvios padrão (populacional) acima e abaixo dela, recalculadas todo dia. A posição no funil é (PTAX − banda de baixo) ÷ (banda de cima − banda de baixo): 0% na banda de baixo e 100% na de cima; abaixo de 20% conta como perto da banda de baixo e acima de 80%, perto da de cima. A largura do funil é a distância entre as bandas dividida pela média, comparada com a dos últimos 12 meses (terço de baixo: estreito; terço de cima: largo). A PTAX sai uma vez por dia útil, por volta das 13h; a página usa a última publicada.</li>
<li>Rentabilidade passada não garante rentabilidade futura. Conteúdo educacional, sem recomendação de investimento.</li>
</ul>
</details>
"""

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
const TXT = {pAno: ' ano', pAnos: ' anos', pMes: ' mês', pMeses: ' meses', pDia: ' dia', pDias: ' dias', zeroBt: 'sem backtest', zeroSim: 'sem simulação', dataFinal: 'Data final',
  maisMes: 'Mais 1 mês', menosMes: 'Menos 1 mês', maisAno: 'Mais 1 ano', menosAno: 'Menos 1 ano', memAplic1: ' aplicação · ', memAplicN: ' aplicações · ', remover: 'Remover', isento: 'Isento de IR', tipo: 'Tipo',
  base: 'Dados do Banco Central de ', ate: ' até ', ultimoIpca: 'Último IPCA publicado: ', ultimoIgpm: 'último IGP-M: ',
  parouEm: ': calculado até o fim de ', semIndice: ' (último índice publicado). O período escolhido vai além.',
  semPeriodo: 'Escolha um período de backtest, de simulação ou os dois.', semAniversario: ': o período não completa um mês desde o depósito; a poupança não rende.',
  isentoSim: 'Isento', poupIsenta: 'Isenta', melhor: 'Maior valor líquido', liquido: 'Valor líquido',
  noPeriodo: 'No período', aoAno: 'Ao ano', aoMes: 'Ao mês', ir: 'IR', backtest: 'Backtest', simulacao: 'Simulação', du: ' dias úteis', ano1: '1 ano', anosN: '# anos', mes1: '1 mês', mesesN: '# meses', diasN: '# dias', semSim: 'Sem simulação para este indexador.', irIsento: 'Isento de IR', comGu: ' (gross up de #%)', guNota: 'Nos isentos, o gráfico mostra o valor bruto equivalente (gross up): quanto um ativo tributado precisaria render para chegar ao mesmo valor líquido, com IR de #% pelo prazo do período. As tabelas e os cartões mostram o valor efetivo.', irLiq: 'Líquido de IR, alíquota ',
  irSemGanho: 'Sem IR: não houve ganho', liquidoAte: 'valor líquido até ', hoje: 'Hoje', janela: 'Janela: ', janelaSim: ' · parte em simulação, cenário ', janelaSimToda: ' · em simulação, cenário ', janelaAria: 'Janela móvel: arraste ou use as setas',
  acumulado: 'Acumulado', historico: 'Histórico de janelas de ', pior: 'pior ', melhorJ: 'melhor ', aoAnoSuf: ' ao ano',
  bruto: 'Bruto', liquidoCurto: 'Líquido', valorBruto: 'Valor bruto', valorAplicado: 'Valor aplicado',
  curva: 'Curva de mercado', focus: 'Focus', semProj: ': sem projeção; calculado até ',
  projCurva: 'Cenário da curva de juros da ANBIMA de ', projFocus: 'Cenário Focus de ',
  projCurvaFim: ' (CDI pelas taxas a termo, IPCA pela inflação implícita). Não é previsão: é o que o mercado precifica, com prêmios.',
  projFocusFim: ' (medianas das expectativas de Selic e IPCA dos economistas consultados pelo Banco Central).',
  ipcaProj: 'IPCA de ', ipcaProjFim: ' em diante, ainda não publicado, pelo cenário escolhido.',
  baseProj: ' Simulação: curva ANBIMA de ', baseFocus: '; Focus de '};
const S = window.SERIES, DIAS = S.dias, N = DIAS.length;
const T = DIAS.concat(S.futuro || []), NT = T.length, HOJE = N - 1;
const fmtN = (v, c) => Number(v).toLocaleString(LOC, {minimumFractionDigits: c, maximumFractionDigits: c});
const fmtR = v => Number(v).toLocaleString(LOC, {style: 'currency', currency: 'BRL'});
const fmtP = v => (v > 0 ? '+' : '') + fmtN(v * 100, 2).replace('-', '−') + '%';
const isoDe = n => String(n).replace(/(\d{4})(\d{2})(\d{2})/, '$1-$2-$3');
const intDe = s => parseInt(String(s).replace(/-/g, ''), 10);
const dataTxt = n => new Date(isoDe(n) + 'T12:00:00').toLocaleDateString(LOC);
const mesTxt = m => new Date(Math.floor(m / 100) + '-' + String(m % 100).padStart(2, '0') + '-15T12:00:00').toLocaleDateString(LOC, {month: 'long', year: 'numeric'});
const idx = d => { let a = 0, b = NT; while (a < b) { const m = (a + b) >> 1; if (T[m] < d) a = m + 1; else b = m; } return a; };
const diasCorridos = (a, b) => Math.round((new Date(isoDe(b) + 'T12:00:00') - new Date(isoDe(a) + 'T12:00:00')) / 864e5);

// séries mensais: índice por yyyymm; dias úteis de cada mês
const mensal = s => { const y = +s.ini.slice(0, 4), m = +s.ini.slice(5, 7), mp = {};
  s.v.forEach((v, i) => { const t = (y * 12 + m - 1) + i; mp[Math.floor(t / 12) * 100 + t % 12 + 1] = v; }); return mp; };
const IPCA = mensal(S.ipca), IGPM = mensal(S.igpm);
const ultimoMes = mp => Math.max.apply(null, Object.keys(mp).map(Number));
const DU_MES = {}; DIAS.forEach(d => { const m = Math.floor(d / 100); DU_MES[m] = (DU_MES[m] || 0) + 1; });
const POUP = {antiga: new Map(S.poup_antiga.d.map((d, i) => [d, S.poup_antiga.v[i]])), nova: new Map(S.poup_nova.d.map((d, i) => [d, S.poup_nova.v[i]]))};

// ---------- projeção: curva ANBIMA (ETTJ) e Focus; cada uma devolve cdi(i) em % ao dia, inf(i) e meta(i) ----------
const metaHoje = (Math.pow(1 + S.selic[HOJE] / 100, 252) - 1) * 100 + 0.10;
const VPN = S.poup_nova.v, ULT_POUP = S.poup_nova.d[S.poup_nova.d.length - 1];
const TR = (1 + VPN[VPN.length - 1] / 100) / 1.005 - 1;
function montarCurva(e) {
  const iRef = idx(e.data);
  const acum = tx => [[0, 0]].concat(e.du.map((d, k) => [d, d / 252 * Math.log(1 + tx[k] / 100)]));
  const G = (pts, t) => { let k = 1; while (k < pts.length - 1 && pts[k][0] < t) k++;
    const a = pts[k - 1], b = pts[k]; return a[1] + (b[1] - a[1]) * (t - a[0]) / (b[0] - a[0]); };
  const pre = acum(e.pre), inf = acum(e.impl);
  const diaria = (pts, i) => { const t = Math.max(0, i - iRef); return Math.exp(G(pts, t + 1) - G(pts, t)) - 1; };
  const cdi = i => diaria(pre, i) * 100;
  return {data: e.data, cdi, inf: i => diaria(inf, i), meta: i => i <= HOJE ? metaHoje : (Math.pow(1 + cdi(i) / 100, 252) - 1) * 100 + 0.10};
}
function montarFocus(f) {
  const anos = Object.keys(f.selic).map(Number).sort((a, b) => a - b), anosI = Object.keys(f.ipca).map(Number).sort((a, b) => a - b);
  const fimDoAno = a => idx(a * 10000 + 1232) - 1;
  const pts = [[HOJE, metaHoje]].concat(anos.filter(a => fimDoAno(a) > HOJE).map(a => [fimDoAno(a), f.selic[a]]));
  const meta = i => { if (i <= pts[0][0]) return pts[0][1]; for (let k = 1; k < pts.length; k++) if (i <= pts[k][0])
    return pts[k - 1][1] + (pts[k][1] - pts[k - 1][1]) * (i - pts[k - 1][0]) / (pts[k][0] - pts[k - 1][0]); return pts[pts.length - 1][1]; };
  const porAno = {};
  const taxaAno = a => {
    if (porAno[a] !== undefined) return porAno[a];
    const A = f.ipca[a] !== undefined ? f.ipca[a] : f.ipca[a > anosI[anosI.length - 1] ? anosI[anosI.length - 1] : anosI[0]];
    let ytd = 1, du = 0;
    for (let m = 1; m <= 12; m++) { const mm = a * 100 + m; if (IPCA[mm] !== undefined) ytd *= 1 + IPCA[mm] / 100; }
    for (let i = fimDoAno(a - 1) + 1; i <= fimDoAno(a); i++) if (IPCA[Math.floor(T[i] / 100)] === undefined) du++;
    return (porAno[a] = du > 0 ? Math.pow((1 + A / 100) / ytd, 1 / du) - 1 : 0);
  };
  return {data: f.data, cdi: i => (Math.pow(1 + (meta(i) - 0.10) / 100, 1 / 252) - 1) * 100, inf: i => taxaAno(Math.floor(T[i] / 10000)), meta};
}
const PROJ = {curva: S.ettj ? montarCurva(S.ettj) : null, focus: S.focus ? montarFocus(S.focus) : null};
let CEN = PROJ.curva ? 'curva' : PROJ.focus ? 'focus' : null;
const LIM = CEN ? Math.min(NT - 1, HOJE + 2520) : HOJE;
const P = () => CEN ? PROJ[CEN] : null;
const cdiDia = i => i < N ? S.cdi[i] : P().cdi(i);
const selicDia = i => i < N ? S.selic[i] : P().cdi(i);

const somaMes = (d, k) => { let y = Math.floor(d / 10000), m = Math.floor(d / 100) % 100 + k; y += Math.floor((m - 1) / 12); m = (m - 1) % 12 + 1; return y * 10000 + m * 100 + d % 100; };

// fatores acumulados por dia útil, do início (i0) ao fim (i1, exclusivo no rendimento). Devolve {f, fim}.
function calcular(c, i0, i1, d0, d1) {
  const t = c.taxa / 100, f = [1];
  let fim = i1, motivo = '';
  if (c.tipo === 'pre') { for (let k = 1; k <= i1 - i0; k++) f.push(Math.pow(1 + t, k / 252)); }
  else if (c.tipo === 'pcdi') { for (let i = i0; i < i1; i++) f.push(f[f.length - 1] * (1 + t * cdiDia(i) / 100)); }
  else if (c.tipo === 'cdimais') { const s = Math.pow(1 + t, 1 / 252); for (let i = i0; i < i1; i++) f.push(f[f.length - 1] * (1 + cdiDia(i) / 100) * s); }
  else if (c.tipo === 'selic') { for (let i = i0; i < i1; i++) f.push(f[f.length - 1] * (1 + selicDia(i) / 100)); }
  else if (c.tipo === 'dolar') { const ate = Math.min(i1, HOJE); if (ate < i1) { fim = ate; motivo = 'semProj'; }
    for (let k = 1; k <= ate - i0; k++) f.push(S.ptax[i0 + k] / S.ptax[i0] * Math.pow(1 + t, k / 252)); }
  else if (c.tipo === 'ipca' || c.tipo === 'igpm') {
    const mp = c.tipo === 'ipca' ? IPCA : IGPM, s = Math.pow(1 + t, 1 / 252);
    for (let i = i0; i < i1; i++) {
      const m = Math.floor(T[i] / 100);
      let fat;
      if (mp[m] !== undefined) fat = Math.pow(1 + mp[m] / 100, 1 / DU_MES[m]);
      else if (c.tipo === 'ipca' && P()) fat = 1 + P().inf(i);
      else { fim = i; motivo = 'indice'; break; }
      f.push(f[f.length - 1] * fat * s);
    }
  } else if (c.tipo === 'poup') {
    const serie = d0 < 20120504 ? POUP.antiga : POUP.nova;
    let a = d0 % 100 > 28 ? somaMes(d0 - d0 % 100 + 1, 1) : d0, fator = 1, prox = somaMes(a, 1);
    for (let i = i0 + 1; i <= i1; i++) {
      const hoje = i < i1 ? T[i] : d1;
      while (prox <= hoje) {
        let r;
        if (serie.has(a)) r = serie.get(a) / 100;
        else if (P() && a > ULT_POUP) { const meta = P().meta(Math.min(idx(a), NT - 1));
          r = serie === POUP.antiga || meta > 8.5 ? 1.005 * (1 + TR) - 1 : Math.pow(1 + 0.7 * meta / 100, 1 / 12) * (1 + TR) - 1; }
        else break;
        fator *= 1 + r; a = prox; prox = somaMes(a, 1);
      }
      f.push(fator);
    }
  }
  return {f, fim, motivo};
}

const aliquota = dc => dc <= 180 ? 0.225 : dc <= 360 ? 0.2 : dc <= 720 ? 0.175 : 0.15;

// memória do navegador (localStorage): último preenchimento e os 5 mais recentes; nada sai do navegador
function criarMemoria(chave, resumoFn, ids, aplicar) {
  const ler = () => { try { return JSON.parse(localStorage.getItem(chave)) || {}; } catch (e) { return {}; } };
  const gravar = o => { try { localStorage.setItem(chave, JSON.stringify(o)); } catch (e) {} };
  const quando = t => { const d = new Date(t), p = n => String(n).padStart(2, '0'); return dataTxt(d.getFullYear() * 10000 + (d.getMonth() + 1) * 100 + d.getDate()) + ' ' + p(d.getHours()) + ':' + p(d.getMinutes()); };
  const desenhar = () => {
    const h = ler().h || [], box = document.getElementById(ids + '-hist'), lista = document.getElementById(ids + '-hist-lista'); lista.textContent = ''; box.hidden = !h.length;
    h.forEach(x => { const b = el('button', {type: 'button', className: 'chip', textContent: quando(x.t) + ' · ' + x.r}); b.addEventListener('click', () => aplicar(x.e)); lista.append(b); });
  };
  document.getElementById(ids + '-hist-limpar').addEventListener('click', () => { try { localStorage.removeItem(chave); } catch (e) {} desenhar(); });
  return {
    ultimo: () => ler().u || null,
    desenhar,
    salvar(e) {
      const o = ler(), j = JSON.stringify(e); let h = o.h || [];
      if (h[0] && JSON.stringify(h[0].e) === j) return;
      const novo = {t: Date.now(), e, r: resumoFn(e)};
      if (h[0] && Date.now() - h[0].t < 600000) h[0] = novo; else h.unshift(novo);
      h = h.filter((x, i) => i === 0 || JSON.stringify(x.e) !== j).slice(0, 5); o.u = e; o.h = h; gravar(o); desenhar();
    }
  };
}
let cenarios = [], prox = 1, valorAplicado = 10000;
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
    const cor = el('span', {className: 'cor'}); cor.style.background = 'var(--s' + c.cor + ')';
    const rm = el('button', {type: 'button', className: 'remover', textContent: '×', ariaLabel: TXT.remover, title: TXT.remover});
    rm.addEventListener('click', () => { cenarios = cenarios.filter(x => x !== c); desenharLista(); atualizar(); });
    const li = el('li', {}, [el('div', {className: 'ap-cab'}, [cor, sel])]);
    const linha = el('div', {className: 'ap-linha'});
    if (TIPOS[c.tipo].taxa) {
      const inp = el('input', {type: 'number', step: 'any', value: c.taxa, ariaLabel: TIPOS[c.tipo].taxa});
      inp.addEventListener('input', () => { const v = parseFloat(inp.value); if (!isNaN(v)) { c.taxa = v; atualizar(); } });
      linha.append(inp, el('span', {className: 'unid', textContent: TIPOS[c.tipo].taxa}));
    } else {
      linha.append(el('span', {className: 'unid'}));
    }
    if (c.tipo !== 'poup') {
      const cb = el('input', {type: 'checkbox', checked: c.isento});
      cb.addEventListener('change', () => { c.isento = cb.checked; atualizar(); });
      linha.append(el('label', {className: 'isento'}, [cb, TXT.isento]));
    }
    li.append(linha, rm);
    ul.append(li);
  });
  document.getElementById('c-add').disabled = cenarios.length >= 8;
}

// prazo entre duas datas em anos e meses ("5 anos", "6 anos, 8 meses"); abaixo de um mês, em dias
function prazoTxt(a, b) {
  const y = d => Math.floor(d / 10000), m = d => Math.floor(d / 100) % 100, dd = d => d % 100;
  const meses = (y(b) - y(a)) * 12 + m(b) - m(a) - (dd(b) < dd(a) ? 1 : 0), an = Math.floor(meses / 12), me = meses % 12, partes = [];
  if (an) partes.push(an === 1 ? TXT.ano1 : TXT.anosN.replace('#', an));
  if (me) partes.push(me === 1 ? TXT.mes1 : TXT.mesesN.replace('#', me));
  return partes.length ? partes.join(', ') : TXT.diasN.replace('#', diasCorridos(a, b));
}

// calcula cada aplicação numa janela [dA, dB], tratada como uma aplicação própria (IR pelo prazo da janela)
function janela(dA, dB) {
  const i0 = idx(dA), i1 = Math.min(idx(dB), LIM), cdi = calcular({tipo: 'pcdi', taxa: 100}, i0, i1, dA, dB).f;
  return cenarios.map(c => {
    const r = calcular(c, i0, i1, dA, dB), du = r.f.length - 1, fb = r.f[du];
    const parcial = r.fim < i1, fimEf = parcial ? T[r.fim] : dB, dcEf = diasCorridos(dA, fimEf);
    const isento = c.isento || c.tipo === 'poup', aliq = isento ? 0 : aliquota(dcEf);
    const fl = fb > 1 ? 1 + (fb - 1) * (1 - aliq) : fb, anual = f => du > 0 ? Math.pow(f, 252 / du) - 1 : 0;
    const aa = anual(fb), aaL = anual(fl), ganhoCdi = cdi[du] - 1;
    return {c, r, du, fb, fl, parcial, fimEf, i1, aa, isento, aliq, am: Math.pow(1 + aa, 1 / 12) - 1, aaL, amL: Math.pow(1 + aaL, 1 / 12) - 1,
      pcdi: ganhoCdi > 0 ? fmtN((fb - 1) / ganhoCdi * 100, 1).replace('-', '−') + '%' : '–',
      ir: isento ? (c.tipo === 'poup' ? TXT.poupIsenta : TXT.isentoSim) : fb > 1 ? fmtN(aliq * 100, 1) + '%' : '–'};
  });
}

function preencher(id, dA, dB, linhas, valor, avisos) {
  const sec = document.getElementById('c-sec-' + id), tb = document.getElementById('c-tab-' + id).tBodies[0], av = document.getElementById('c-av-' + id);
  tb.textContent = ''; av.textContent = '';
  sec.hidden = !linhas;
  if (!linhas) return;
  document.getElementById('c-per-' + id).textContent = dataTxt(dA) + ' – ' + dataTxt(dB);
  linhas.forEach(x => {
    const cor = el('span', {className: 'cor'}); cor.style.background = 'var(--s' + x.c.cor + ')';
    const cel = [el('td', {}, [cor, nome(x.c)]), fmtR(valor), fmtR(valor * x.fb), fmtP(x.fb - 1), fmtP(x.am), fmtP(x.aa), x.pcdi, x.ir, fmtR(valor * x.fl), fmtP(x.fl - 1)];
    tb.append(el('tr', {}, cel.map(v => v instanceof Node ? v : el('td', {textContent: v}))));
    if (x.parcial && x.r.motivo === 'semProj') av.append(el('p', {className: 'aviso', textContent: nome(x.c) + TXT.semProj + dataTxt(T[HOJE]) + '.'}));
    else if (x.parcial) av.append(el('p', {className: 'aviso', textContent: nome(x.c) + TXT.parouEm + mesTxt(Math.floor(T[x.r.fim - 1] / 100)) + TXT.semIndice}));
    if (x.c.tipo === 'poup' && x.du > 0 && x.fb === 1) av.append(el('p', {className: 'aviso', textContent: nome(x.c) + TXT.semAniversario}));
  });
  (avisos || []).forEach(a => av.prepend(el('p', {className: 'aviso', textContent: a})));
}

function atualizar() {
  atualizarJanelas();
  if (window.agendaMemCalc) window.agendaMemCalc();
  const valor = valorAplicado;
  const d0 = intDe(document.getElementById('c-ini').value), d1 = intDe(document.getElementById('c-fim').value);
  const avisos = document.getElementById('c-avisos'), resumo = document.getElementById('c-resumo');
  avisos.textContent = ''; resumo.textContent = '';
  marcarPeriodo();
  const hoje = T[HOJE], iv = document.getElementById('c-intervalo');
  iv.textContent = ''; iv.hidden = true;
  if (!(d0 && d1) || d1 <= d0) {
    avisos.append(el('p', {className: 'aviso', textContent: TXT.semPeriodo}));
    preencher('bt', 0, 0, null, valor); preencher('sim', 0, 0, null, valor); desenharGrafico(null); return;
  }
  const bt = d0 < hoje ? [d0, Math.min(d1, hoje)] : null, sim = d1 > hoje && P() ? [Math.max(d0, hoje), d1] : null;
  const lbt = bt ? janela(bt[0], bt[1]) : null, lsim = sim ? janela(sim[0], sim[1]) : null;
  // intervalo escolhido, em datas e dias úteis, para quem usou os botões saber o período exato
  const linhaIv = (rot, a, b) => iv.append(el('div', {}, [el('b', {textContent: rot}),
    el('span', {textContent: dataTxt(a) + ' – ' + dataTxt(b) + ' · ' + fmtN(Math.min(idx(b), LIM) - idx(a), 0) + TXT.du})]));
  if (bt) linhaIv(TXT.backtest, bt[0], bt[1]);
  if (sim) linhaIv(TXT.simulacao, sim[0], sim[1]);
  iv.hidden = !(bt || sim);
  const primeiroSemIpca = somaMes(ultimoMes(IPCA) * 100 + 1, 1);
  const ipcaNoBt = bt && P() && cenarios.some(c => c.tipo === 'ipca') && bt[1] >= primeiroSemIpca;
  document.getElementById('c-cenario').hidden = !(sim || ipcaNoBt);
  preencher('bt', bt && bt[0], bt && bt[1], lbt, valor,
    ipcaNoBt ? [TXT.ipcaProj + mesTxt(Math.floor(primeiroSemIpca / 100)) + TXT.ipcaProjFim] : []);
  preencher('sim', sim && sim[0], sim && sim[1], lsim, valor,
    sim ? [(CEN === 'curva' ? TXT.projCurva : TXT.projFocus) + dataTxt(P().data) + (CEN === 'curva' ? TXT.projCurvaFim : TXT.projFocusFim)] : []);

  // cartões: um grupo por janela (backtest, depois simulação), com bruto e líquido; selo no maior valor líquido de cada grupo
  const grupo = (rot, linhas, j) => {
    if (!linhas) return;
    const completas = linhas.filter(x => !x.parcial), cards = el('div', {className: 'resumo-cards'});
    const melhor = completas.length > 1 ? completas.reduce((a, b) => b.fl > a.fl ? b : a) : null;
    const celula = (cls, v) => el('div', {className: cls, textContent: v});
    linhas.forEach(x => {
      const cor = el('span', {className: 'cor'}); cor.style.background = 'var(--s' + x.c.cor + ')';
      const tile = el('article', {className: 'tile'}, [el('div', {className: 'tile-nome'}, [cor, nome(x.c)])]);
      if (x.parcial && x.du === 0) tile.append(el('div', {className: 'tile-datas', textContent: TXT.semSim}));
      else {
        if (x.parcial) tile.append(el('div', {className: 'tile-datas', textContent: '(' + TXT.liquidoAte + dataTxt(x.fimEf) + ')'}));
        const linha = (rot, v) => el('div', {}, [el('span', {className: 'tl-rot', textContent: rot}), el('span', {className: 'tl-v', textContent: v})]);
        // bruto em destaque; aplicado e líquido embaixo, com a nota do IR logo depois do líquido
        tile.append(el('div', {className: 'tile-rot', textContent: TXT.valorBruto}),
          el('div', {className: 'tile-valor', textContent: fmtR(valor * x.fb)}),
          el('div', {className: 'tile-linhas'}, [linha(TXT.valorAplicado, fmtR(valor)), linha(TXT.liquido, fmtR(valor * x.fl))]),
          el('div', {className: 'tile-ir', textContent: x.isento ? TXT.irIsento : x.fb > 1 ? TXT.irLiq + fmtN(x.aliq * 100, 1) + '%' : TXT.irSemGanho}),
          el('div', {className: 'tile-dados'}, [el('span'), celula('td-cab', TXT.noPeriodo), celula('td-cab', TXT.aoMes), celula('td-cab', TXT.aoAno),
            celula('td-lin', TXT.bruto), celula('td-v', fmtP(x.fb - 1)), celula('td-v', fmtP(x.am)), celula('td-v', fmtP(x.aa)),
            celula('td-lin', TXT.liquidoCurto), celula('td-v', fmtP(x.fl - 1)), celula('td-v', fmtP(x.amL)), celula('td-v', fmtP(x.aaL))]));
      }
      if (x === melhor) { tile.classList.add('melhor'); tile.append(el('span', {className: 'selo', textContent: TXT.melhor})); }
      cards.append(tile);
    });
    resumo.append(el('div', {className: 'resumo-grupo'}, [el('h2', {className: 'resumo-tit'}, [rot,
      el('span', {className: 'tab-per', textContent: prazoTxt(j[0], j[1]) + ' · ' + dataTxt(j[0]) + ' – ' + dataTxt(j[1])})]), cards]));
  };
  grupo(TXT.backtest, lbt, bt);
  grupo(TXT.simulacao, lsim, sim);

  // gráfico: período inteiro emendado, tracejado depois de hoje
  const i0 = idx(d0), i1 = Math.min(idx(d1), LIM);
  // isentos com gross up (14/12/2026): bruto equivalente a um tributado, IR pela tabela regressiva no prazo do período,
  // só sobre o ganho (perda não paga IR, não tem o que reverter)
  const aliqG = aliquota(diasCorridos(d0, d1));
  const series = cenarios.map(c => { const f = calcular(c, i0, i1, d0, d1).f;
    return c.isento ? {c, gu: aliqG, f: f.map(v => v > 1 ? 1 + (v - 1) / (1 - aliqG) : v)} : {c, gu: 0, f}; });
  const nota = document.getElementById('c-gu-nota');
  nota.hidden = !series.some(s => s.gu); nota.textContent = nota.hidden ? '' : TXT.guNota.replace('#', fmtN(aliqG * 100, 1));
  desenharGrafico({i0, valor, series, kHoje: d1 > hoje ? HOJE - i0 : null});
}

let ultimoG = null;
function desenharGrafico(g) {
  ultimoG = g;
  const box = document.getElementById('c-grafico'), leg = document.getElementById('c-legenda');
  box.textContent = ''; leg.textContent = '';
  if (!g) document.getElementById('c-gu-nota').hidden = true;
  if (!g || !g.series.length) return;
  const nomeG = s => nome(s.c) + (s.gu ? TXT.comGu.replace('#', fmtN(s.gu * 100, 1)) : '');
  g.series.forEach(s => { const sw = el('span', {className: 'cor'}); sw.style.background = 'var(--s' + s.c.cor + ')'; leg.append(el('span', {}, [sw, nomeG(s)])); });
  const L = Math.max.apply(null, g.series.map(s => s.f.length));
  if (L < 2) return;
  const W = Math.max(300, Math.round(box.clientWidth || 960)), estreito = W < 600, H = estreito ? 260 : 380;
  const m = {t: 12, r: g.series.length <= 4 && !estreito ? 150 : 16, b: 28, l: estreito ? 62 : 72};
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
  for (let k = 0; k < L; k++) { const d = T[g.i0 + k]; if (d && (k === 0 || Math.floor(d / 10000) !== Math.floor(T[g.i0 + k - 1] / 10000))) anos.push(k); }
  const saltoAno = Math.max(1, Math.ceil(anos.length / 8));
  let ultX = -1e9;
  (anos.length > 1 ? anos.filter((_, j) => j % saltoAno === 0) : [0, L - 1]).forEach(k => {
    if (x(k) - ultX < (anos.length > 1 ? 36 : 80)) return;
    ultX = x(k);
    const t = nsEl('text', {x: x(k), y: H - 6, 'text-anchor': 'middle'}); const d = T[g.i0 + k];
    t.textContent = anos.length > 1 ? String(Math.floor(d / 10000)) : dataTxt(d); eixo.append(t);
  });
  svg.append(eixo);
  const trecho = (s, a, b) => { let p = '';
    for (let k = a; k < b; k += passo) p += (p ? 'L' : 'M') + x(k).toFixed(1) + ',' + y(s.f[k] * g.valor).toFixed(1);
    return p + (p ? 'L' : 'M') + x(b).toFixed(1) + ',' + y(s.f[b] * g.valor).toFixed(1); };
  if (g.kHoje != null && g.kHoje >= 0) {
    svg.append(nsEl('line', {class: 'hoje', x1: x(g.kHoje), x2: x(g.kHoje), y1: m.t, y2: H - m.b}));
    const th = nsEl('text', {class: 'hoje-rot', x: x(g.kHoje) + 4, y: m.t + 10}); th.textContent = TXT.hoje; svg.append(th);
  }
  g.series.forEach(s => {
    const u = s.f.length - 1, kh = g.kHoje == null ? u : Math.max(0, Math.min(g.kHoje, u));
    if (kh > 0) svg.append(nsEl('path', {class: 'linha', d: trecho(s, 0, kh), stroke: 'var(--s' + s.c.cor + ')'}));
    if (u > kh) { const pp = nsEl('path', {class: 'linha', d: trecho(s, kh, u), stroke: 'var(--s' + s.c.cor + ')'}); pp.classList.add('proj'); svg.append(pp); }
  });
  if (g.series.length <= 4 && !estreito) {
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
    dica.textContent = ''; dica.append(el('b', {textContent: dataTxt(T[g.i0 + k])}));
    g.series.forEach(s => { const v = s.f[Math.min(k, s.f.length - 1)] * g.valor, sw = el('span', {className: 'cor'}); sw.style.background = 'var(--s' + s.c.cor + ')';
      dica.append(el('div', {}, [el('span', {}, [sw, nomeG(s)]), fmtR(v)])); });
    dica.hidden = false;
    const bx = box.getBoundingClientRect(), esq = ev.clientX - bx.left;
    dica.style.left = (esq > bx.width / 2 ? esq - dica.offsetWidth - 12 : esq + 12) + 'px';
    dica.style.top = Math.max(0, ev.clientY - bx.top - dica.offsetHeight / 2) + 'px';
  };
  alvo.addEventListener('pointermove', mover);
  alvo.addEventListener('pointerleave', () => { dica.hidden = true; mira.setAttribute('visibility', 'hidden'); });
}

// ---------- janelas móveis: retorno bruto de cada aplicação em janelas de tamanho fixo, arrastáveis (07/12/2026) ----------
const TAMANHOS = [{du: 126, rot: '6 meses'}, {du: 252, rot: '1 ano'}, {du: 504, rot: '2 anos'}, {du: 756, rot: '3 anos'},
  {du: 1260, rot: '5 anos'}, {du: 2520, rot: '10 anos'}];
let janTam = 252, janFim = HOJE, janSeries = [], janG = null;
// fator de s até e (índices de T) para uma aplicação; null onde a série não chega
function indiceTotal(c) {
  const f = indiceBruto(c);
  // isentos com gross up: bruto equivalente a um tributado, IR pela tabela regressiva no prazo da janela, só sobre o ganho
  return c.isento ? (a, b) => { const v = f(a, b); return v != null && v > 1 ? 1 + (v - 1) / (1 - aliquota(diasCorridos(T[a], T[b]))) : v; } : f;
}
function indiceBruto(c) {
  if (c.tipo === 'poup') {
    const i2 = idx(20120504), fa = calcular(c, 0, LIM, T[0], T[LIM]).f, fn = calcular(c, i2, LIM, T[i2], T[LIM]).f;
    return (a, b) => a < i2 ? (b < fa.length ? fa[b] / fa[a] : null) : (b - i2 < fn.length ? fn[b - i2] / fn[a - i2] : null);
  }
  const f = calcular(c, 0, LIM, T[0], T[LIM]).f;
  return (a, b) => b < f.length ? f[b] / f[a] : null;
}
const anualJan = r => r == null ? null : Math.pow(r, 252 / janTam) - 1;
function atualizarJanelas() {
  janSeries = cenarios.map(c => ({c, ret: indiceTotal(c)}));
  desenharJanelas();
}
function desenharJanelas() {
  const box = document.getElementById('c-jan-graf'), leg = document.getElementById('c-jan-leg'), pos = document.getElementById('c-jan-pos');
  box.textContent = ''; leg.textContent = ''; janG = null;
  document.querySelectorAll('#c-jan-tam .chip').forEach(b => b.setAttribute('aria-pressed', String(+b.dataset.du === janTam)));
  if (!janSeries.length || janTam > LIM) { document.getElementById('c-jan-rank').textContent = ''; document.getElementById('c-jan-per').textContent = ''; return; }
  janFim = Math.max(janTam, Math.min(janFim, LIM));
  pos.min = janTam; pos.max = LIM; pos.value = janFim;
  janSeries.forEach(s => { const sw = el('span', {className: 'cor'}); sw.style.background = 'var(--s' + s.c.cor + ')'; leg.append(el('span', {}, [sw, nome(s.c)])); });
  const W = Math.max(300, Math.round(box.clientWidth || 960)), estreito = W < 600, H = estreito ? 240 : 320;
  const m = {t: 12, r: 16, b: 28, l: estreito ? 52 : 60}, passo = Math.max(1, Math.ceil(LIM / 700));
  // retorno móvel ao ano, amostrado a cada `passo` dias úteis (mais o último ponto)
  const amostra = [];
  for (let e = janTam; e <= LIM; e += passo) amostra.push(e);
  if (amostra[amostra.length - 1] !== LIM) amostra.push(LIM);
  let ymin = 0, ymax = 0;
  const linhas = janSeries.map(s => amostra.map(e => { const v = anualJan(s.ret(e - janTam, e)); if (v != null) { ymin = Math.min(ymin, v); ymax = Math.max(ymax, v); } return v; }));
  if (ymax === ymin) ymax = ymin + 0.01;
  const pad = (ymax - ymin) * 0.06; ymin -= pad; ymax += pad;
  // eixo de 0 a LIM; o ponto da janela que termina em e fica dentro dela: no início na primeira janela e proporcional até
  // a que termina hoje, desenhada em cima da linha Hoje; depois, no fim da janela. Assim as linhas vão de ponta a ponta
  // e o tracejado (janelas com dias simulados) começa exatamente em Hoje
  const pe = e => e >= HOJE ? e : (e - janTam) * HOJE / (HOJE - janTam || 1);
  const x = k => m.l + k / LIM * (W - m.l - m.r), y = v => m.t + (1 - (v - ymin) / (ymax - ymin)) * (H - m.t - m.b);
  const NS = 'http://www.w3.org/2000/svg', svg = document.createElementNS(NS, 'svg');
  const nsEl = (tag, at) => { const e = document.createElementNS(NS, tag); for (const k in at) e.setAttribute(k, at[k]); return e; };
  svg.setAttribute('viewBox', '0 0 ' + W + ' ' + H); svg.setAttribute('role', 'img'); svg.setAttribute('aria-label', 'Retorno bruto ao ano em janelas móveis');
  const eixo = nsEl('g', {class: 'eixo'});
  for (let k = 0; k <= 4; k++) {
    const v = ymin + (ymax - ymin) * k / 4, yy = y(v);
    svg.append(nsEl('line', {class: 'grade', x1: m.l, x2: W - m.r, y1: yy, y2: yy}));
    const t = nsEl('text', {x: m.l - 8, y: yy + 4, 'text-anchor': 'end'}); t.textContent = fmtN(v * 100, 0) + '%'; eixo.append(t);
  }
  if (ymin < 0 && ymax > 0) svg.append(nsEl('line', {class: 'zero', x1: m.l, x2: W - m.r, y1: y(0), y2: y(0)}));
  const anoDe = k => Math.floor(T[k] / 10000), salto = Math.max(1, Math.ceil((anoDe(LIM) - anoDe(0)) / (estreito ? 5 : 10)));
  for (let k = 1; k <= LIM; k++) if (anoDe(k) !== anoDe(k - 1) && anoDe(k) % salto === 0) {
    const t = nsEl('text', {x: x(k), y: H - 6, 'text-anchor': 'middle'}); t.textContent = String(anoDe(k)); eixo.append(t);
  }
  svg.append(eixo);
  if (LIM > HOJE) {
    svg.append(nsEl('line', {class: 'hoje', x1: x(HOJE), x2: x(HOJE), y1: m.t, y2: H - m.b}));
    const th = nsEl('text', {class: 'hoje-rot', x: x(HOJE) + 4, y: m.t + 10}); th.textContent = TXT.hoje; svg.append(th);
  }
  // linhas: contínuas até hoje, tracejadas depois; interrompidas onde a série não tem dado
  janSeries.forEach((s, j) => {
    let real = '', proj = '', antes = false;
    amostra.forEach((e, n) => {
      const v = linhas[j][n];
      if (v == null) { antes = false; return; }
      const p = x(pe(e)).toFixed(1) + ',' + y(v).toFixed(1);
      if (e <= HOJE) real += (antes ? 'L' : 'M') + p;
      else { if (!proj && antes && n > 0 && amostra[n - 1] <= HOJE) proj = 'M' + x(pe(amostra[n - 1])).toFixed(1) + ',' + y(linhas[j][n - 1]).toFixed(1); proj += (proj ? 'L' : 'M') + p; }
      antes = true;
    });
    if (real) svg.append(nsEl('path', {class: 'linha', d: real, stroke: 'var(--s' + s.c.cor + ')'}));
    if (proj) { const pp = nsEl('path', {class: 'linha', d: proj, stroke: 'var(--s' + s.c.cor + ')'}); pp.classList.add('proj'); svg.append(pp); }
  });
  const rect = nsEl('rect', {class: 'janela', y: m.t, height: H - m.t - m.b, rx: 3, tabindex: 0, 'aria-label': TXT.janelaAria});
  svg.append(rect);
  const pontos = janSeries.map(s => { const c = nsEl('circle', {class: 'ponto', r: 4, fill: 'var(--s' + s.c.cor + ')'}); svg.append(c); return c; });
  box.append(svg);
  janG = {x, y, pe, rect, pontos, W, m, svg};
  // arrastar: dentro do destaque, mantém a distância até a borda direita; fora dele, centraliza no ponteiro
  let arraste = null;
  const kDe = ev => { const r = svg.getBoundingClientRect(), px = (ev.clientX - r.left) / r.width * W; return (px - m.l) / (W - m.l - m.r) * LIM; };
  svg.addEventListener('pointerdown', ev => {
    const k = kDe(ev), dentro = k >= janFim - janTam && k <= janFim;
    arraste = dentro ? janFim - k : janTam / 2;
    svg.setPointerCapture(ev.pointerId); moverJanela(Math.round(k + arraste)); ev.preventDefault();
  });
  svg.addEventListener('pointermove', ev => { if (arraste != null) moverJanela(Math.round(kDe(ev) + arraste)); });
  const soltar = () => { arraste = null; };
  svg.addEventListener('pointerup', soltar); svg.addEventListener('pointercancel', soltar);
  rect.addEventListener('keydown', ev => {
    const d = {ArrowLeft: -21, ArrowRight: 21, PageDown: -252, PageUp: 252}[ev.key];
    if (d) { moverJanela(janFim + d); ev.preventDefault(); }
  });
  montarRanking();
  moverJanela(janFim);
}
function moverJanela(fimNovo) {
  janFim = Math.max(janTam, Math.min(fimNovo, LIM));
  document.getElementById('c-jan-pos').value = janFim;
  const ini = janFim - janTam;
  if (janG) {
    janG.rect.setAttribute('x', janG.x(ini)); janG.rect.setAttribute('width', Math.max(2, janG.x(janFim) - janG.x(ini)));
    janSeries.forEach((s, j) => { const v = anualJan(s.ret(ini, janFim)), p = janG.pontos[j];
      p.setAttribute('visibility', v == null ? 'hidden' : 'visible'); if (v != null) { p.setAttribute('cx', janG.x(janG.pe(janFim))); p.setAttribute('cy', janG.y(v)); } });
  }
  const tam = TAMANHOS.find(t => t.du === janTam);
  document.getElementById('c-jan-per').textContent = TXT.janela + dataTxt(T[ini]) + ' – ' + dataTxt(T[janFim]) + ' (' + (tam ? tam.rot : janTam + TXT.du) + ')'
    + (janFim > HOJE ? (ini >= HOJE ? TXT.janelaSimToda : TXT.janelaSim) + (CEN === 'curva' ? TXT.curva : TXT.focus) : '');
  // ranking: cada linha vai para a posição do seu retorno ao ano; a barra parte do zero, na escala da janela
  const vals = janSeries.map(s => { const r = s.ret(ini, janFim); return {s, r, a: anualJan(r)}; }), ok = vals.filter(v => v.a != null);
  const lo = Math.min(0, ...ok.map(v => v.a)), hi = Math.max(0, ...ok.map(v => v.a)), esc = v => (v - lo) / ((hi - lo) || 1) * 100;
  vals.slice().sort((p, q) => (q.a == null ? -Infinity : q.a) - (p.a == null ? -Infinity : p.a)).forEach((v, k) => {
    const u = v.s.ui;
    if (!u) return;
    u.li.style.transform = 'translateY(' + k * altLinha() + 'px)';
    u.li.classList.toggle('lider', k === 0 && v.a != null);
    u.pos.textContent = v.a == null ? '–' : String(k + 1);
    u.zero.style.left = esc(0) + '%';
    if (v.a == null) { u.barra.style.width = '0'; u.ac.textContent = u.aa.textContent = '–'; return; }
    const a = esc(Math.min(0, v.a)), b = esc(Math.max(0, v.a));
    u.barra.style.left = a + '%'; u.barra.style.width = Math.max(0.5, b - a) + '%';
    u.ac.textContent = fmtP(v.r - 1); u.aa.textContent = fmtP(v.a);
  });
}
// ranking da janela: uma linha por aplicação, com a pior e a melhor janela inteira do histórico (fim até hoje)
const altLinha = () => matchMedia('(max-width:600px)').matches ? 64 : 52;
function montarRanking() {
  const box = document.getElementById('c-jan-rank'), tam = TAMANHOS.find(t => t.du === janTam);
  box.textContent = '';
  box.append(el('div', {className: 'jr-cab', ariaHidden: 'true'}, [el('span'), el('span'), el('span'), el('span', {textContent: TXT.acumulado}), el('span', {textContent: TXT.aoAno})]));
  const lista = el('ol', {className: 'jr-lista'});
  lista.style.height = janSeries.length * altLinha() + 'px';
  janSeries.forEach(s => {
    let pior = null, melhor = null;
    for (let e = janTam; e <= HOJE; e++) { const v = s.ret(e - janTam, e); if (v == null) continue; if (pior == null || v < pior) pior = v; if (melhor == null || v > melhor) melhor = v; }
    const cor = el('span', {className: 'cor'}); cor.style.background = 'var(--s' + s.c.cor + ')';
    const hist = pior == null ? '' : TXT.historico + (tam ? tam.rot : '') + ': ' + TXT.pior + fmtP(anualJan(pior)) + ', ' + TXT.melhorJ + fmtP(anualJan(melhor)) + TXT.aoAnoSuf;
    const u = s.ui = {pos: el('span', {className: 'jr-pos'}), zero: el('span', {className: 'jr-zero'}), barra: el('span', {className: 'jr-barra'}),
      ac: el('span', {className: 'jr-v jr-ac'}), aa: el('span', {className: 'jr-v jr-aa'})};
    u.barra.style.background = 'var(--s' + s.c.cor + ')';
    u.li = el('li', {className: 'jr-linha'}, [u.pos, el('div', {className: 'jr-nome'}, [el('span', {className: 'tile-nome'}, [cor, nome(s.c)]), el('span', {className: 'jr-hist', textContent: hist, title: hist})]),
      el('div', {className: 'jr-trilho'}, [u.zero, u.barra]), u.ac, u.aa]);
    lista.append(u.li);
  });
  box.append(lista);
}
TAMANHOS.forEach(t => {
  const b = el('button', {type: 'button', className: 'chip', textContent: t.rot});
  b.dataset.du = t.du;
  b.addEventListener('click', () => { janTam = t.du; desenharJanelas(); });
  document.getElementById('c-jan-tam').append(b);
});
document.getElementById('c-jan-pos').addEventListener('input', ev => moverJanela(+ev.target.value));

const ini = document.getElementById('c-ini'), fim = document.getElementById('c-fim');
const ultimo = DIAS[N - 1];
ini.min = fim.min = isoDe(DIAS[0]); ini.max = isoDe(ultimo); fim.max = isoDe(T[LIM]);
document.getElementById('c-base').textContent = TXT.base + dataTxt(DIAS[0]) + TXT.ate + dataTxt(ultimo) + '. ' + TXT.ultimoIpca + mesTxt(ultimoMes(IPCA)) + '; ' + TXT.ultimoIgpm + mesTxt(ultimoMes(IGPM)) + '.'
  + (PROJ.curva ? TXT.baseProj + dataTxt(PROJ.curva.data) : '') + (PROJ.focus ? TXT.baseFocus + dataTxt(PROJ.focus.data) + '.' : '');
// desloca k meses a partir de d (k negativo volta); dia além do fim do mês cai no último dia (31/08 - 6 meses = 28/02)
const deslocaMes = (d, k) => { const t = Math.floor(d / 10000) * 12 + Math.floor(d / 100) % 100 - 1 + k, a = Math.floor(t / 12), m = t - a * 12 + 1;
  return a * 10000 + m * 100 + Math.min(d % 100, new Date(a, m, 0).getDate()); };
const anosAtras = n => !n ? ultimo : Math.max(deslocaMes(ultimo, -Math.round(n * 12)), DIAS[0]);
const anosFrente = n => !n ? ultimo : Math.min(deslocaMes(ultimo, Math.round(n * 12)), T[LIM]);
// meses inteiros e dias restantes entre duas datas (a <= b)
const mesesEntre = (a, b) => {
  let m = (Math.floor(b / 10000) - Math.floor(a / 10000)) * 12 + Math.floor(b / 100) % 100 - Math.floor(a / 100) % 100;
  if (m > 0 && deslocaMes(a, m) > b) m--;
  const r = deslocaMes(a, Math.max(m, 0)), dt = x => new Date(Math.floor(x / 10000), Math.floor(x / 100) % 100 - 1, x % 100).getTime();
  return {m: Math.max(m, 0), d: Math.max(0, Math.round((dt(b) - dt(r)) / 864e5))};
};
const durTxt = (x, zero) => {
  if (!x || (!x.m && !x.d)) return zero;
  const a = Math.floor(x.m / 12), m = x.m % 12, ps = [];
  if (a) ps.push(a + (a === 1 ? TXT.pAno : TXT.pAnos)); if (m) ps.push(m + (m === 1 ? TXT.pMes : TXT.pMeses)); if (x.d) ps.push(x.d + (x.d === 1 ? TXT.pDia : TXT.pDias));
  return ps.join(', ');
};
// seletor de prazo: -- e ++ mexem um ano, - e + um mês; texto() mostra o prazo, mover(meses) aplica e pode(meses) diz se o passo é permitido
function criarPasso(raiz, texto, mover, pode) {
  const out = el('output', {}), bs = [[-12, '−−', TXT.menosAno], [-1, '−', TXT.menosMes], [1, '+', TXT.maisMes], [12, '++', TXT.maisAno]].map(([d, t, r]) => {
    const b = el('button', {type: 'button', textContent: t, title: r, ariaLabel: r}); b.dataset.d = d; b.addEventListener('click', () => mover(d)); return b; });
  raiz.append(bs[0], bs[1], out, bs[2], bs[3]);
  return () => { out.textContent = texto(); bs.forEach(b => { b.disabled = !pode(+b.dataset.d); }); };
}
const passoBt = criarPasso(document.getElementById('c-passo-bt'), () => durTxt(intDe(ini.value) < ultimo ? mesesEntre(intDe(ini.value), ultimo) : null, TXT.zeroBt),
  d => { const a = intDe(ini.value), n = Math.min(Math.max(deslocaMes(a < ultimo ? a : ultimo, -d), DIAS[0]), ultimo);  // + volta o início um mês; - avança
    ini.value = isoDe(n); if (intDe(fim.value) < ultimo) fim.value = isoDe(ultimo); atualizar(); },
  d => d > 0 ? intDe(ini.value) > DIAS[0] : intDe(ini.value) < ultimo);
const passoSim = criarPasso(document.getElementById('c-passo-sim'), () => durTxt(intDe(fim.value) > ultimo ? mesesEntre(ultimo, intDe(fim.value)) : null, TXT.zeroSim),
  d => { const f = intDe(fim.value), n = Math.min(Math.max(deslocaMes(f > ultimo ? f : ultimo, d), ultimo), T[LIM]);
    fim.value = isoDe(n); if (intDe(ini.value) > ultimo) ini.value = isoDe(ultimo); atualizar(); },
  d => d > 0 ? intDe(fim.value) < T[LIM] : intDe(fim.value) > ultimo);
function marcarPeriodo() {
  passoBt(); passoSim();
  document.querySelectorAll('#c-cenarios .chip').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.cen === CEN)));
}
if (CEN) {
  ['curva', 'focus'].filter(k => PROJ[k]).forEach(k => {
    const b = el('button', {type: 'button', className: 'chip', textContent: TXT[k]});
    b.dataset.cen = k;
    b.addEventListener('click', () => { CEN = k; atualizar(); if (window.simAtualizar) window.simAtualizar(); });
    document.getElementById('c-cenarios').append(b);
  });
} else {
  document.getElementById('c-passo-sim').hidden = true; document.getElementById('c-rot-fim').textContent = TXT.dataFinal;
}
ini.value = isoDe(anosAtras(5)); fim.value = isoDe(CEN ? anosFrente(1) : ultimo);
[ini, fim].forEach(e => e.addEventListener('input', atualizar));
// valor aplicado com máscara em reais: os dígitos digitados são centavos (1 → R$ 0,01; 1000000 → R$ 10.000,00)
const vInp = document.getElementById('c-valor');
vInp.value = fmtR(valorAplicado);
vInp.addEventListener('input', () => { valorAplicado = parseInt(vInp.value.replace(/\D/g, '') || '0', 10) / 100; vInp.value = fmtR(valorAplicado); atualizar(); });
document.getElementById('c-add').addEventListener('click', () => { adicionar('pcdi', 100); desenharLista(); atualizar(); });
const estadoCalc = () => ({valor: valorAplicado, c: cenarios.map(x => ({tipo: x.tipo, taxa: x.taxa, isento: x.isento})), cen: CEN, ini: ini.value, fim: fim.value,
  iniM: (m => deslocaMes(ultimo, -m) === intDe(ini.value) ? m : undefined)(mesesEntre(intDe(ini.value), ultimo).m), fimM: (m => deslocaMes(ultimo, m) === intDe(fim.value) ? m : undefined)(mesesEntre(ultimo, intDe(fim.value)).m)});
function aplicarCalc(e) {
  if (!e || !Array.isArray(e.c) || !e.c.length) return false;
  const novos = []; e.c.slice(0, 8).forEach(x => { if (x && TIPOS[x.tipo]) novos.push(x); }); if (!novos.length) return false;
  cenarios = []; prox = 1; novos.forEach(x => { adicionar(x.tipo, isFinite(x.taxa) && x.taxa !== null ? +x.taxa : undefined); cenarios[cenarios.length - 1].isento = !!x.isento && x.tipo !== 'poup'; });
  valorAplicado = +e.valor > 0 ? +e.valor : 10000; vInp.value = fmtR(valorAplicado);
  if (e.cen && PROJ[e.cen]) CEN = e.cen;
  const lim = (v, a, b) => Math.min(Math.max(v, a), b), okIso = v => /^\d{4}-\d{2}-\d{2}$/.test(v || '');
  const dI = Number.isInteger(e.iniM) && e.iniM >= 0 ? deslocaMes(ultimo, -e.iniM) : typeof e.iniN === 'number' ? anosAtras(e.iniN) : okIso(e.ini) ? intDe(e.ini) : anosAtras(5);
  const dF = Number.isInteger(e.fimM) && e.fimM >= 0 ? deslocaMes(ultimo, e.fimM) : typeof e.fimN === 'number' ? anosFrente(e.fimN) : okIso(e.fim) ? intDe(e.fim) : anosFrente(1);
  ini.value = isoDe(lim(dI, DIAS[0], ultimo)); fim.value = isoDe(lim(dF, DIAS[0], T[LIM]));
  desenharLista(); atualizar(); if (window.simAtualizar) window.simAtualizar(); return true;
}
const memCalc = criarMemoria('ap-calc-v1', e => e.c.length + (e.c.length === 1 ? TXT.memAplic1 : TXT.memAplicN) + fmtR(e.valor), 'c', aplicarCalc);
window.memoriaApp = criarMemoria;
adicionar('pcdi', 100); adicionar('pre', 12); adicionar('ipca', 6); adicionar('poup');
const salvo = memCalc.ultimo(); if (salvo) aplicarCalc(salvo);
const estadoIniCalc = JSON.stringify(estadoCalc()); let tmrMem = 0;
window.agendaMemCalc = () => { clearTimeout(tmrMem); tmrMem = setTimeout(() => { const e = estadoCalc(); if (JSON.stringify(e) !== estadoIniCalc) memCalc.salvar(e); }, 1500); };
memCalc.desenhar();
desenharLista(); atualizar();
// dólar no funil: bandas de Bollinger sobre a PTAX (média móvel simples de n dias úteis ± 2 desvios), últimos 12 meses
const USD_TAM = [{n: 20, rot: '20 dias úteis'}, {n: 50, rot: '50 dias úteis'}, {n: 100, rot: '100 dias úteis'}];
const USD_TXT = {ptax: 'PTAX de ', media: 'Média de # dias', baixo: 'Banda de baixo', cima: 'Banda de cima', posicao: 'Posição no funil',
  largura: 'Largura do funil', estreito: 'estreito para os últimos 12 meses', normal: 'normal para os últimos 12 meses', largo: 'largo para os últimos 12 meses',
  foraB: 'Abaixo da banda de baixo: o dólar está mais barato que o normal das últimas # sessões.',
  pertoB: 'Perto da banda de baixo: o dólar está barato em relação às últimas # sessões.',
  meio: 'No meio do funil: o dólar está dentro do normal das últimas # sessões.',
  pertoC: 'Perto da banda de cima: o dólar está caro em relação às últimas # sessões.',
  foraC: 'Acima da banda de cima: o dólar está mais caro que o normal das últimas # sessões.',
  tendC: 'Há # sessões seguidas perto ou acima da banda de cima: sinal de tendência de alta, em que o dólar costuma seguir colado na banda em vez de voltar à média.',
  tendB: 'Há # sessões seguidas perto ou abaixo da banda de baixo: sinal de tendência de queda, em que o dólar costuma seguir colado na banda em vez de voltar à média.',
  legPtax: 'PTAX de venda', legMedia: 'Média móvel', legBandas: 'Bandas (2 desvios)'};
let usdN = 20;
const reais4 = v => 'R$ ' + fmtN(v, 4);
function bandasUsd(n) {
  const P = S.ptax, pts = [];
  for (let k = Math.max(n - 1, HOJE - 251); k <= HOJE; k++) {
    let a = 0, b = 0;
    for (let j = k - n + 1; j <= k; j++) { a += P[j]; b += P[j] * P[j]; }
    const m = a / n, dp = Math.sqrt(Math.max(0, b / n - m * m));
    pts.push({k, p: P[k], m, lo: m - 2 * dp, hi: m + 2 * dp, pb: dp ? (P[k] - (m - 2 * dp)) / (4 * dp) : 0.5, bw: 4 * dp / m});
  }
  return pts;
}
function desenharDolar() {
  const pts = bandasUsd(usdN), h = pts[pts.length - 1], q = s => s.replace('#', usdN);
  document.querySelectorAll('#c-usd-tam .chip').forEach(b => b.setAttribute('aria-pressed', String(+b.dataset.n === usdN)));
  // largura do funil de hoje contra a dos últimos 12 meses (terços)
  const ordem = pts.map(p => p.bw).sort((a, b) => a - b), pos = ordem.filter(v => v < h.bw).length / Math.max(1, ordem.length - 1);
  const card = (rot, v, sub, cls) => el('div', {className: 'usd-num' + (cls ? ' ' + cls : '')},
    [el('div', {className: 'rot', textContent: rot}), el('div', {className: 'v', textContent: v})].concat(sub ? [el('div', {className: 'sub', textContent: sub})] : []));
  const num = document.getElementById('c-usd-num'); num.textContent = '';
  num.append(card(USD_TXT.ptax + dataTxt(DIAS[h.k]), reais4(h.p), '', 'destaque'), card(USD_TXT.baixo, reais4(h.lo)), card(q(USD_TXT.media), reais4(h.m)),
    card(USD_TXT.cima, reais4(h.hi)), card(USD_TXT.posicao, fmtN(h.pb * 100, 0) + '%'),
    card(USD_TXT.largura, fmtN(h.bw * 100, 1) + '%', pos < 1 / 3 ? USD_TXT.estreito : pos > 2 / 3 ? USD_TXT.largo : USD_TXT.normal));
  // régua de -25% a 125% da posição no funil: as bandas ficam em 1/6 e 5/6 da largura
  const larg = [0.25, 0.2, 0.6, 0.2, 0.25];
  document.querySelectorAll('#c-usd-regua span').forEach((z, j) => { z.style.width = larg[j] / 1.5 * 100 + '%'; });
  document.getElementById('c-usd-marca').style.left = Math.min(100, Math.max(0, (h.pb + 0.25) / 1.5 * 100)) + '%';
  document.getElementById('c-usd-rot-b').style.left = 0.25 / 1.5 * 100 + '%';
  document.getElementById('c-usd-rot-m').style.left = '50%';
  document.getElementById('c-usd-rot-c').style.left = 1.25 / 1.5 * 100 + '%';
  document.getElementById('c-usd-leitura').textContent = q(h.pb < 0 ? USD_TXT.foraB : h.pb < 0.2 ? USD_TXT.pertoB : h.pb <= 0.8 ? USD_TXT.meio : h.pb <= 1 ? USD_TXT.pertoC : USD_TXT.foraC);
  // tendência: sessões seguidas na mesma ponta do funil até hoje
  const ponta = h.pb > 0.8 ? 1 : h.pb < 0.2 ? -1 : 0;
  let seg = 0;
  for (let j = pts.length - 1; j >= 0 && ponta && (ponta > 0 ? pts[j].pb > 0.8 : pts[j].pb < 0.2); j--) seg++;
  document.getElementById('c-usd-alerta').textContent = seg >= 5 ? (ponta > 0 ? USD_TXT.tendC : USD_TXT.tendB).replace('#', seg) : '';
  // legenda e gráfico
  const leg = document.getElementById('c-usd-leg'); leg.textContent = '';
  [[USD_TXT.legPtax, 'var(--s1)'], [USD_TXT.legMedia, 'var(--ink-3)'], [USD_TXT.legBandas, 'color-mix(in srgb,var(--s1) 25%,transparent)']].forEach(([t, c]) => {
    const sw = el('span', {className: 'cor'}); sw.style.background = c; leg.append(el('span', {}, [sw, t])); });
  const box = document.getElementById('c-usd-graf'); box.textContent = '';
  const W = Math.max(300, Math.round(box.clientWidth || 960)), estreito = W < 600, H = estreito ? 240 : 300;
  const m = {t: 12, r: 16, b: 28, l: estreito ? 52 : 60};
  let ymin = Math.min(...pts.map(p => Math.min(p.lo, p.p))), ymax = Math.max(...pts.map(p => Math.max(p.hi, p.p)));
  const pad = (ymax - ymin) * 0.06 || 0.01; ymin -= pad; ymax += pad;
  const k0 = pts[0].k, x = k => m.l + (k - k0) / ((h.k - k0) || 1) * (W - m.l - m.r), y = v => m.t + (1 - (v - ymin) / (ymax - ymin)) * (H - m.t - m.b);
  const NS = 'http://www.w3.org/2000/svg', svg = document.createElementNS(NS, 'svg');
  const nsEl = (tag, at) => { const e = document.createElementNS(NS, tag); for (const a in at) e.setAttribute(a, at[a]); return e; };
  svg.setAttribute('viewBox', '0 0 ' + W + ' ' + H); svg.setAttribute('role', 'img'); svg.setAttribute('aria-label', 'PTAX de venda e bandas de Bollinger');
  const eixo = nsEl('g', {class: 'eixo'});
  for (let j = 0; j <= 4; j++) {
    const v = ymin + (ymax - ymin) * j / 4, yy = y(v);
    svg.append(nsEl('line', {class: 'grade', x1: m.l, x2: W - m.r, y1: yy, y2: yy}));
    const t = nsEl('text', {x: m.l - 8, y: yy + 4, 'text-anchor': 'end'}); t.textContent = fmtN(v, 2); eixo.append(t);
  }
  const mesDe = k => Math.floor(DIAS[k] / 100), passoMes = estreito ? 3 : 2;
  pts.forEach((p, j) => { if (j && mesDe(p.k) !== mesDe(pts[j - 1].k) && (mesDe(p.k) % 100 - 1) % passoMes === 0) {
    const t = nsEl('text', {x: x(p.k), y: H - 6, 'text-anchor': 'middle'});
    t.textContent = new Date(isoDe(DIAS[p.k]) + 'T12:00:00').toLocaleDateString(LOC, {month: 'short', year: '2-digit'}); eixo.append(t); } });
  svg.append(eixo);
  const caminho = f => pts.map((p, j) => (j ? 'L' : 'M') + x(p.k).toFixed(1) + ',' + y(f(p)).toFixed(1)).join('');
  svg.append(nsEl('path', {class: 'faixa', d: caminho(p => p.hi) + pts.slice().reverse().map(p => 'L' + x(p.k).toFixed(1) + ',' + y(p.lo).toFixed(1)).join('') + 'Z'}));
  svg.append(nsEl('path', {class: 'banda', d: caminho(p => p.hi)}), nsEl('path', {class: 'banda', d: caminho(p => p.lo)}), nsEl('path', {class: 'media', d: caminho(p => p.m)}));
  svg.append(nsEl('path', {class: 'linha', d: caminho(p => p.p), stroke: 'var(--s1)'}));
  svg.append(nsEl('circle', {class: 'ponto', r: 4.5, cx: x(h.k), cy: y(h.p), fill: 'var(--s1)'}));
  // dica ao passar o mouse: data, PTAX, média e bandas
  const mira = nsEl('line', {class: 'mira', y1: m.t, y2: H - m.b, visibility: 'hidden'}); svg.append(mira);
  const dica = el('div', {className: 'dica', hidden: true});
  box.append(svg, dica);
  svg.addEventListener('pointermove', ev => {
    const r = svg.getBoundingClientRect(), px = (ev.clientX - r.left) / r.width * W;
    const j = Math.max(0, Math.min(pts.length - 1, Math.round((px - m.l) / (W - m.l - m.r) * (pts.length - 1)))), p = pts[j];
    mira.setAttribute('x1', x(p.k)); mira.setAttribute('x2', x(p.k)); mira.setAttribute('visibility', 'visible');
    dica.textContent = '';
    const lin = (a, b) => el('div', {}, [el('span', {textContent: a}), el('span', {textContent: b})]);
    dica.append(el('b', {textContent: dataTxt(DIAS[p.k])}), lin(USD_TXT.legPtax, reais4(p.p)), lin(USD_TXT.cima, reais4(p.hi)),
      lin(q(USD_TXT.media), reais4(p.m)), lin(USD_TXT.baixo, reais4(p.lo)), lin(USD_TXT.posicao, fmtN(p.pb * 100, 0) + '%'));
    dica.hidden = false;
    const bx = box.getBoundingClientRect(), lx = ev.clientX - bx.left;
    dica.style.left = Math.min(lx + 12, bx.width - dica.offsetWidth - 4) + 'px'; dica.style.top = '8px';
  });
  svg.addEventListener('pointerleave', () => { mira.setAttribute('visibility', 'hidden'); dica.hidden = true; });
}
USD_TAM.forEach(t => {
  const b = el('button', {type: 'button', className: 'chip', textContent: t.rot});
  b.dataset.n = t.n;
  b.addEventListener('click', () => { usdN = t.n; desenharDolar(); });
  document.getElementById('c-usd-tam').append(b);
});
desenharDolar();
if (window.iniciarSim) iniciarSim({calcular, idx, T, N, HOJE, LIM, S, P, PROJ, TIPOS, aliquota, diasCorridos, fmtN, fmtR, fmtP, dataTxt, el, somaMes, mesTxt,
  getCen: () => CEN, setCen: k => { CEN = k; }, atualizar, criarMemoria, criarPasso, durTxt, mesesEntre, deslocaMes, isoDe, intDe});
// tabelas largas: a rolagem para coluna a coluna, depois da primeira coluna fixa
const ajustaSnap = w => { const c = w.querySelector('th:first-child'); if (c) w.style.scrollPaddingLeft = c.offsetWidth + 'px'; };
if (window.ResizeObserver) { const ro = new ResizeObserver(es => es.forEach(e => ajustaSnap(e.target.closest('.tabela-wrap')))); document.querySelectorAll('.tabela-wrap table').forEach(t => ro.observe(t)); }
// o índice abre o "Como é calculado", que é um <details> fechado
document.querySelector('.calc-indice a[href="#p-metodo"]').addEventListener('click', () => { document.getElementById('p-metodo').open = true; });
let espera; window.addEventListener('resize', () => { clearTimeout(espera); espera = setTimeout(() => { desenharGrafico(ultimoG); desenharJanelas(); desenharDolar(); }, 150); });
}
fetch('/calculadora/series.json', {cache: 'no-cache'}).then(r => r.json()).then(s => { window.SERIES = s; iniciarCalc(); })
  .catch(() => { document.getElementById('c-base').textContent = 'Não foi possível carregar os dados. Tente recarregar a página.'; });
"""
