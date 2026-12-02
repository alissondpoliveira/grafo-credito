"""Regimes de juros e inflação (www.alissonprata.io/regimes), linha de estudo do Alisson, 02/12/2026.

Cada dia útil desde 2005 cai em um de quatro regimes, cruzando dois sinais públicos:
- Juros: LTN de 1 ano (coletor/tesouro_ltn.py) contra a Selic meta (SGS 432). Corte quando a LTN fica 0,5 p.p. ou
  mais abaixo da Selic; alta quando fica 0,5 p.p. ou mais acima; entre as duas, mantém o estado anterior.
- Inflação: IPCA de 12 meses contra o IPCA de 36 meses anualizado (SGS 433). Subindo quando o de 12 meses é maior.
  O IPCA de um mês só entra no dia 15 do mês seguinte, depois da divulgação do IBGE.

Retorno por regime: o retorno do Ibovespa (coletor/ibovespa.py) e do CDI entre dois pregões vai para o regime do
pregão anterior, o último conhecido no momento da decisão. Retorno real descontado pelo IPCA do mês, distribuído
pelos dias úteis do mês; o cálculo para no último mês com IPCA publicado.

Decisões do Alisson em 02/12/2026: página descritiva, sem recomendação; metodologia própria e publicada inteira;
LTN de 1 ano no lugar do swap de 360 dias (descontinuado no SGS em 2019); banda de 0,5 p.p. no sinal de juros.
"""

import csv
import json
import math
from datetime import date, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
BCB = RAIZ / "dados" / "bcb"
BANDA = 0.5
DIA_IPCA = 15
INICIO = date(2005, 1, 1)

# código: (inflação subindo?, juros em corte?)
REGIMES = {"R1": (False, True), "R2": (False, False), "R3": (True, True), "R4": (True, False)}
NOME = {"R1": "Inflação caindo, juros em corte", "R2": "Inflação caindo, juros em alta",
        "R3": "Inflação subindo, juros em corte", "R4": "Inflação subindo, juros em alta"}
COR = {"R1": "--s3", "R2": "--s1", "R3": "--s4", "R4": "--s8"}


def _csv(p: Path) -> list[dict]:
    with p.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _d(s: str) -> date:
    return date.fromisoformat(s)


def _br(d: date) -> str:
    return f"{d:%d/%m/%Y}"


def _n(v: float, c: int = 1, sinal: bool = False) -> str:
    s = f"{v:+.{c}f}" if sinal else f"{v:.{c}f}"
    return s.replace("-", "−").replace(".", ",")


def _pct(v: float | None, c: int = 1, sinal: bool = True) -> str:
    return "–" if v is None else _n(v * 100, c, sinal) + "%"


def _codigo(infl_sobe: bool, corte: bool) -> str:
    return next(k for k, v in REGIMES.items() if v == (infl_sobe, corte))


def calcular() -> dict | None:
    try:
        selic_l = [(_d(r["data"]), float(r["valor"])) for r in _csv(BCB / "selic_meta.csv") if r["valor"]]
        ltn = {_d(r["data"]): float(r["taxa"]) for r in _csv(RAIZ / "dados" / "tesouro" / "ltn_1ano.csv")}
        ibov = [(_d(r["data"]), float(r["fechamento"])) for r in _csv(RAIZ / "dados" / "mercado" / "ibovespa.csv")]
        ipca_l = [(_d(r["data"]), float(r["valor"])) for r in _csv(BCB / "ipca_mensal_calc.csv")]
        cdi_l = [(_d(r["data"]), float(r["valor"])) for r in _csv(BCB / "cdi_diario.csv")]
    except FileNotFoundError:
        return None
    ultimo_cdi = cdi_l[-1][0]
    grade = [(d, p) for d, p in ibov if INICIO <= d <= ultimo_cdi]

    # Selic meta vigente em cada dia (a série tem data futura até a próxima reunião do Copom)
    selic, i_s, atual = {}, 0, None
    for d, _ in grade:
        while i_s < len(selic_l) and selic_l[i_s][0] <= d:
            atual = selic_l[i_s][1]
            i_s += 1
        selic[d] = atual

    # IPCA: 12 meses e 36 meses anualizado de cada mês, e a data em que o mês passa a valer
    nivel = [1.0]
    for _, v in ipca_l:
        nivel.append(nivel[-1] * (1 + v / 100))
    meses = []  # (vale_desde, mês, ipca12, ipca36aa)
    for k in range(35, len(ipca_l)):
        m = ipca_l[k][0]
        prox = date(m.year + (m.month == 12), m.month % 12 + 1, DIA_IPCA)
        meses.append((prox, m, nivel[k + 1] / nivel[k - 11] - 1, (nivel[k + 1] / nivel[k - 35]) ** (1 / 3) - 1))
    ipca_mes = {(d.year, d.month): v / 100 for d, v in ipca_l}

    # estados diários
    dias = []
    est_j = None
    i_m, mes_atual = 0, None
    for d, p in grade:
        if d in ltn:
            sp = ltn[d] - selic[d]
            if sp <= -BANDA:
                est_j = True
            elif sp >= BANDA:
                est_j = False
        while i_m < len(meses) and meses[i_m][0] <= d:
            mes_atual = meses[i_m]
            i_m += 1
        inf = None if mes_atual is None else mes_atual[2] > mes_atual[3]
        reg = None if est_j is None or inf is None else _codigo(inf, est_j)
        dias.append({"d": d, "ibov": p, "selic": selic[d], "ltn": ltn.get(d), "corte": est_j, "sobe": inf, "reg": reg,
                     "i12": mes_atual and mes_atual[2], "i36": mes_atual and mes_atual[3], "mes": mes_atual and mes_atual[1]})

    # retorno entre pregões, atribuído ao regime do pregão anterior
    du_mes = {}
    for d, _ in cdi_l:
        du_mes[(d.year, d.month)] = du_mes.get((d.year, d.month), 0) + 1
    cdi_pos = {d: i for i, (d, _) in enumerate(cdi_l)}
    ultimo_ipca = ipca_l[-1][0]
    acum = {}  # chave -> [du, log ibov, log cdi, log ipca]
    for a, b in zip(dias, dias[1:]):
        if a["reg"] is None or a["d"] not in cdi_pos:
            continue
        fat_cdi = fat_ipca = 0.0
        du = 0
        i = cdi_pos[a["d"]]
        while i < len(cdi_l) and cdi_l[i][0] < b["d"]:
            k = (cdi_l[i][0].year, cdi_l[i][0].month)
            fat_cdi += math.log1p(cdi_l[i][1] / 100)
            fat_ipca += math.log1p(ipca_mes[k]) / du_mes[k] if k in ipca_mes else math.nan
            du += 1
            i += 1
        if not du or math.isnan(fat_ipca):
            continue
        fat_ibov = math.log(b["ibov"] / a["ibov"])
        for chave in (a["reg"], "J" + str(a["corte"]), "I" + str(a["sobe"]), "total"):
            x = acum.setdefault(chave, [0, 0.0, 0.0, 0.0])
            x[0] += du
            x[1] += fat_ibov
            x[2] += fat_cdi
            x[3] += fat_ipca
    total_du = acum["total"][0]

    def anual(chave):
        if chave not in acum:
            return None
        du, li, lc, lp = acum[chave]
        aa = lambda l: math.exp(l * 252 / du) - 1
        return {"du": du, "fracao": du / total_du, "ibov": aa(li), "cdi": aa(lc), "ipca": aa(lp),
                "ibov_real": aa(li - lp), "cdi_real": aa(lc - lp), "premio": aa(li - lc)}

    # episódios de cada regime e transições
    eps = []
    for x in dias:
        if x["reg"] is None:
            continue
        if not eps or eps[-1]["reg"] != x["reg"]:
            eps.append({"reg": x["reg"], "ini": x["d"], "fim": x["d"], "p0": x["ibov"], "p1": x["ibov"]})
        eps[-1]["fim"], eps[-1]["p1"] = x["d"], x["ibov"]
    cdi_ac = {}
    s = 0.0
    for d, v in cdi_l:
        cdi_ac[d] = s
        s += math.log1p(v / 100)
    for k, e in enumerate(eps):
        fim = eps[k + 1]["ini"] if k + 1 < len(eps) else dias[-1]["d"]
        e["fim_efetivo"] = fim
        e["corridos"] = (fim - e["ini"]).days
        e["aberto"] = k + 1 == len(eps)
        p1 = eps[k + 1]["p0"] if k + 1 < len(eps) else e["p1"]
        e["ibov_ac"] = p1 / e["p0"] - 1
        e["cdi_ac"] = math.exp(cdi_ac.get(fim, s) - cdi_ac.get(e["ini"], 0)) - 1 if e["ini"] in cdi_ac else None
    trans = {}
    for a, b in zip(eps, eps[1:]):
        trans[(a["reg"], b["reg"])] = trans.get((a["reg"], b["reg"]), 0) + 1

    # trocas de estado de cada sinal (para a contagem de ciclos e o "desde quando")
    def inicio_estado(campo):
        ini = None
        for a, b in zip(dias, dias[1:]):
            if b[campo] is not None and b[campo] != a[campo]:
                ini = b["d"]
        return ini

    ciclos = lambda campo: sum(1 for a, b in zip(dias, dias[1:]) if a[campo] is not None and b[campo] != a[campo]) + 1

    # sinal de juros sem a banda, só para mostrar por que ela existe
    bruto = [(x["d"], x["ltn"] < x["selic"]) for x in dias if x["ltn"] is not None]
    trocas = [i for i in range(1, len(bruto)) if bruto[i][1] != bruto[i - 1][1]]
    curtos = sum(1 for a, b in zip(trocas, trocas[1:]) if (bruto[b][0] - bruto[a][0]).days < 20)

    hoje = dias[-1]
    ultimo_ltn = next(x for x in reversed(dias) if x["ltn"] is not None)
    return {"dias": dias, "acum": {k: anual(k) for k in list(REGIMES) + ["JTrue", "JFalse", "ITrue", "IFalse", "total"]},
            "eps": eps, "trans": trans, "hoje": hoje, "ltn_ref": ultimo_ltn, "ini_juros": inicio_estado("corte"),
            "ini_infl": inicio_estado("sobe"), "ciclos_juros": ciclos("corte"), "ciclos_infl": ciclos("sobe"),
            "ultimo_ipca": ultimo_ipca, "sem_banda": (len(trocas), curtos), "primeiro": next(x["d"] for x in dias if x["reg"])}


def dados_grafico(r: dict) -> dict:
    """Uma amostra por semana (toda sexta ou o último pregão da semana) e o último dia."""
    sem = []
    for x in r["dias"]:
        if x["reg"] is None:
            continue
        if sem and sem[-1]["d"].isocalendar()[:2] == x["d"].isocalendar()[:2]:
            sem[-1] = x
        else:
            sem.append(x)
    arred = lambda v, c=2: None if v is None else round(v, c)
    ultimo_ltn = None
    ltn = []
    for x in sem:
        ultimo_ltn = x["ltn"] if x["ltn"] is not None else ultimo_ltn
        ltn.append(arred(ultimo_ltn))
    return {"d": [int(x["d"].strftime("%Y%m%d")) for x in sem], "selic": [x["selic"] for x in sem], "ltn": ltn,
            "i12": [arred(x["i12"] * 100) for x in sem], "i36": [arred(x["i36"] * 100) for x in sem],
            "ibov": [round(x["ibov"]) for x in sem], "reg": [x["reg"] for x in sem],
            "corte": [1 if x["corte"] else 0 for x in sem], "sobe": [1 if x["sobe"] else 0 for x in sem]}


def _celula(r: dict, chave: str, titulo: str, texto: str, cor: str | None = None) -> str:
    a = r["acum"][chave]
    n_eps = sum(1 for e in r["eps"] if e["reg"] == chave) if chave in REGIMES else None
    atual = " atual" if chave == r["hoje"]["reg"] else ""
    marca = f'<span class="cor" style="background:var({cor})"></span>' if cor else ""
    selo = '<span class="selo">Regime de hoje</span>' if atual else ""
    extra = f"<div><dt>Episódios</dt><dd>{n_eps}</dd></div>" if n_eps is not None else ""
    return f"""<div class="celula{atual}"><h3>{marca}{titulo}</h3>{selo}<p>{texto}</p>
<dl class="nums"><div><dt>Ibovespa real</dt><dd>{_pct(a["ibov_real"])}</dd></div><div><dt>CDI real</dt><dd>{_pct(a["cdi_real"])}</dd></div>
<div><dt>Ibovespa − CDI</dt><dd>{_pct(a["premio"])}</dd></div><div><dt>Tempo no regime</dt><dd>{_pct(a["fracao"], 0, False)}</dd></div>{extra}</dl></div>"""


def corpo(r: dict) -> str:
    h, ref = r["hoje"], r["ltn_ref"]
    reg = h["reg"]
    spread = ref["ltn"] - ref["selic"]
    feitos = [e for e in r["eps"] if e["reg"] == reg and not e["aberto"]]
    media = sum(e["corridos"] for e in feitos) / len(feitos) if feitos else None
    ep_atual = r["eps"][-1]
    mes = h["mes"]
    if h["corte"]:
        leitura_j = (f"O sinal está em <b>corte</b> desde {_br(r['ini_juros'])}. Volta para alta se a LTN passar de "
                     f"{_n(ref['selic'] + BANDA, 2)}% (Selic meta mais 0,5 p.p.).")
    else:
        leitura_j = (f"O sinal está em <b>alta</b> desde {_br(r['ini_juros'])}. Passa para corte se a LTN cair abaixo de "
                     f"{_n(ref['selic'] - BANDA, 2)}% (Selic meta menos 0,5 p.p.).")
    posicao = "acima" if spread > 0 else "abaixo"
    acima_inf = "acima" if h["sobe"] else "abaixo"
    eps_reg = len([e for e in r["eps"] if e["reg"] == reg])
    media_txt = (f"Os {len(feitos)} episódios anteriores deste regime duraram em média {media:.0f} dias corridos; o atual tem "
                 f"{ep_atual['corridos']}." if media else "")

    trans_lin = ""
    for a in REGIMES:
        total = sum(v for (x, _), v in r["trans"].items() if x == a)
        cel = "".join(f"<td>{r['trans'].get((a, b), 0) or '–'}</td>" if a != b else '<td class="diag">·</td>' for b in REGIMES)
        trans_lin += f'<tr><td><span class="cor" style="background:var({COR[a]})"></span>{NOME[a]}</td>{cel}<td>{total}</td></tr>'

    lin_eps = "".join(
        f'<tr><td><span class="cor" style="background:var({COR[e["reg"]]})"></span>{NOME[e["reg"]]}</td>'
        f'<td>{_br(e["ini"])}</td><td>{"em curso" if e["aberto"] else _br(e["fim_efetivo"])}</td><td>{e["corridos"]}</td>'
        f'<td>{_pct(e["ibov_ac"])}</td><td>{_pct(e["cdi_ac"])}</td></tr>' for e in reversed(r["eps"]))

    tot = r["acum"]["total"]
    return f"""<header class="reg-topo">
<div class="kicker">Macro · linha de estudo</div>
<h1>Regimes de juros e inflação</h1>
<p class="dek">Classifico cada dia útil desde {_br(r['primeiro'])} em um de quatro regimes, cruzando dois sinais públicos: se a taxa prefixada de 1 ano está acima ou abaixo da Selic, e se a inflação dos últimos 12 meses está acima ou abaixo da tendência de 3 anos. A página mostra o regime de hoje, o que cada sinal está dizendo, como o Ibovespa e o CDI se comportaram em cada combinação e a metodologia inteira.</p>
<div class="aviso-estudo"><b>Estudo pessoal, não é recomendação.</b> A página descreve o passado com regras fixas e públicas. Ela não diz o que comprar ou vender, não considera objetivo, prazo ou perfil de ninguém e não prevê retorno. A amostra é pequena ({r['ciclos_juros']} ciclos de juros e {r['ciclos_infl']} de inflação), e cada regime junta episódios muito diferentes entre si.</div>
</header>

<section class="painel hoje" aria-labelledby="t-hoje">
<h2 id="t-hoje">Hoje</h2>
<div class="hoje-cab"><span class="cor grande" style="background:var({COR[reg]})"></span><div><div class="hoje-nome">{NOME[reg]}</div>
<div class="hoje-desde">desde {_br(ep_atual['ini'])} · {ep_atual['corridos']} dias corridos · dados até {_br(h['d'])}</div></div></div>
<dl class="tiles">
<div class="tile"><dt>Selic meta</dt><dd>{_n(ref['selic'], 2)}%</dd></div>
<div class="tile"><dt>LTN de 1 ano</dt><dd>{_n(ref['ltn'], 2)}%</dd><dd class="sub">{_n(spread, 2, True)} p.p. em relação à Selic, em {_br(ref['d'])}</dd></div>
<div class="tile"><dt>IPCA 12 meses</dt><dd>{_n(h['i12'] * 100, 2)}%</dd><dd class="sub">até {mes:%m/%Y}</dd></div>
<div class="tile"><dt>IPCA 3 anos, ao ano</dt><dd>{_n(h['i36'] * 100, 2)}%</dd><dd class="sub">até {mes:%m/%Y}</dd></div>
</dl>
<div class="leituras">
<p><b>Juros.</b> A LTN de 1 ano está {_n(abs(spread), 2)} p.p. {posicao} da Selic meta. {leitura_j}</p>
<p><b>Inflação.</b> O IPCA de 12 meses está {acima_inf} da média anualizada de 3 anos: inflação <b>{"subindo" if h["sobe"] else "caindo"}</b> em relação à tendência, desde {_br(r['ini_infl'])}. O próximo IPCA entra no dia {DIA_IPCA} do mês seguinte ao de referência.</p>
<p>{media_txt}</p>
</div>
</section>

<section aria-labelledby="t-sinais">
<h2 id="t-sinais">Os dois sinais</h2>
<div class="sinais">
<article class="painel">
<h3>Juros: LTN de 1 ano contra a Selic meta</h3>
<div class="legenda"><span><span class="cor" style="background:var(--ink)"></span>Selic meta</span><span><span class="cor" style="background:var(--s7)"></span>LTN de 1 ano</span><span><span class="faixa" style="background:var(--s3)"></span>Corte</span><span><span class="faixa" style="background:var(--s8)"></span>Alta</span></div>
<div class="grafico" id="g-juros"></div>
<p><b>O que mede.</b> A LTN é o título prefixado do Tesouro. A taxa de uma LTN de 1 ano embute a Selic média que o mercado espera para os próximos 12 meses, mais um prêmio de prazo. Quando ela fica abaixo da Selic de hoje, o mercado está pagando por cortes; acima, por altas.</p>
<p><b>Regra.</b> Corte quando a LTN fica 0,5 p.p. ou mais abaixo da Selic meta; alta quando fica 0,5 p.p. ou mais acima; entre as duas, o sinal mantém o estado anterior.</p>
<p><b>Por que a banda.</b> Sem ela, a regra trocaria de estado {r['sem_banda'][0]} vezes desde 2005, {r['sem_banda'][1]} delas por menos de 20 dias, quase sempre com a LTN colada na Selic. Com a banda, são {r['ciclos_juros']} ciclos. Meio ponto equivale a dois movimentos de 0,25 p.p. do Copom e cobre o prêmio da LTN sobre o swap de 1 ano, de 0,11 p.p. na mediana de 2005 a 2019.</p>
</article>
<article class="painel">
<h3>Inflação: IPCA de 12 meses contra o de 3 anos</h3>
<div class="legenda"><span><span class="cor" style="background:var(--ink)"></span>IPCA 12 meses</span><span><span class="cor" style="background:var(--s7)"></span>IPCA 3 anos, ao ano</span><span><span class="faixa" style="background:var(--s3)"></span>Caindo</span><span><span class="faixa" style="background:var(--s8)"></span>Subindo</span></div>
<div class="grafico" id="g-infl"></div>
<p><b>O que mede.</b> Se a inflação recente está acima ou abaixo da sua própria tendência. O IPCA de 3 anos anualizado é a tendência de médio prazo; o de 12 meses, o ritmo recente.</p>
<p><b>Regra.</b> Inflação subindo quando o IPCA de 12 meses é maior que o de 36 meses anualizado, (índice<sub>t</sub> / índice<sub>t−36</sub>)<sup>1/3</sup> − 1; caindo no caso contrário.</p>
<p><b>Quando muda.</b> Uma vez por mês, no dia {DIA_IPCA} do mês seguinte ao de referência, para não usar o IPCA antes da divulgação do IBGE. Este sinal não precisa de banda: são {r['ciclos_infl']} ciclos desde 2005, e só três duraram um ou dois meses.</p>
</article>
</div>
</section>

<section aria-labelledby="t-conversa">
<h2 id="t-conversa">Como os dois sinais conversam</h2>
<p class="intro">Cada sinal sozinho diz pouco sobre o investidor. Juros em queda com inflação em queda é um ambiente; juros em queda com inflação subindo é outro, porque o juro real esperado cai por motivos diferentes. A matriz abaixo cruza os dois. Em cada quadro, o retorno anualizado do Ibovespa e do CDI acima do IPCA nos dias em que o regime vigorou, de {_br(r['primeiro'])} até o último IPCA publicado ({r['ultimo_ipca']:%m/%Y}).</p>
<div class="matriz">
<div class="m-canto"></div><div class="m-col">Juros em corte</div><div class="m-col">Juros em alta</div><div class="m-col margem">Só a inflação</div>
<div class="m-lin">Inflação caindo</div>
{_celula(r, "R1", NOME["R1"], "A inflação perde força e o mercado precifica Selic menor. O juro nominal e o real esperado caem juntos.", COR["R1"])}
{_celula(r, "R2", NOME["R2"], "A inflação já cede, mas o mercado ainda precifica Selic maior. É o fim de ciclos de aperto, com juro real alto.", COR["R2"])}
{_celula(r, "IFalse", "Inflação caindo", "Todos os dias com inflação abaixo da tendência, qualquer que seja o sinal de juros.")}
<div class="m-lin">Inflação subindo</div>
{_celula(r, "R3", NOME["R3"], "O mercado precifica Selic menor mesmo com a inflação acima da tendência: o juro real esperado cai.", COR["R3"])}
{_celula(r, "R4", NOME["R4"], "A inflação acelera e o mercado precifica Selic maior. Juro nominal subindo e custo das empresas pressionado.", COR["R4"])}
{_celula(r, "ITrue", "Inflação subindo", "Todos os dias com inflação acima da tendência, qualquer que seja o sinal de juros.")}
<div class="m-lin margem">Só os juros</div>
{_celula(r, "JTrue", "Juros em corte", "Todos os dias com o mercado precificando Selic menor.")}
{_celula(r, "JFalse", "Juros em alta", "Todos os dias com o mercado precificando Selic maior.")}
{_celula(r, "total", "Período todo", f"Referência: {tot['du']} dias úteis.")}
</div>
<p class="nota">Retornos anualizados por 252 dias úteis, somando todos os dias do regime, sem dividendos (o Ibovespa é índice de preço). "Ibovespa − CDI" é o retorno do Ibovespa sobre o CDI no mesmo período. Os números descrevem o passado desta amostra e mudam com poucos episódios: veja a lista completa mais abaixo.</p>
<article class="painel">
<h3>Ibovespa e os quatro regimes</h3>
<div class="legenda">{"".join(f'<span><span class="faixa" style="background:var({COR[k]})"></span>{NOME[k]}</span>' for k in REGIMES)}</div>
<div class="grafico" id="g-ibov"></div>
<p class="nota">Ibovespa em escala logarítmica, fechamento semanal. Cada faixa é o regime vigente naquela semana.</p>
</article>
</section>

<section aria-labelledby="t-trans">
<h2 id="t-trans">Para onde cada regime foi</h2>
<p class="intro">Quantas vezes cada regime terminou em cada um dos outros. Ler como contagem, não como probabilidade: com tão poucos episódios, um ciclo a mais muda a proporção.</p>
<div class="painel tabela-wrap"><table><thead><tr><th>De \\ para</th>{"".join(f'<th>{NOME[k].replace(", ", ",<br>")}</th>' for k in REGIMES)}<th>Total</th></tr></thead><tbody>{trans_lin}</tbody></table></div>
</section>

<details class="painel episodios">
<summary>Todos os episódios ({len(r['eps'])})</summary>
<div class="tabela-wrap"><table><thead><tr><th>Regime</th><th>Início</th><th>Fim</th><th>Dias corridos</th><th>Ibovespa no período</th><th>CDI no período</th></tr></thead><tbody>{lin_eps}</tbody></table></div>
<p class="nota">Retornos nominais acumulados do início do episódio ao início do seguinte.</p>
</details>

<section class="painel metodo-reg" aria-labelledby="t-metodo">
<h2 id="t-metodo">Metodologia</h2>
<ol>
<li><b>Dias.</b> Pregões do Ibovespa desde {_br(r['primeiro'])}, primeiro dia com os dois sinais definidos.</li>
<li><b>Sinal de juros.</b> Taxa de 1 ano da LTN (Tesouro Prefixado) no Tesouro Direto: taxa de recompra da manhã, interpolada pelos dias corridos entre a LTN que vence antes de 360 dias e a que vence depois. Comparada com a Selic meta vigente no dia. Corte quando LTN ≤ Selic − 0,5 p.p.; alta quando LTN ≥ Selic + 0,5 p.p.; entre os dois limites, mantém o estado. Em dia sem taxa do Tesouro, mantém o estado anterior.</li>
<li><b>Sinal de inflação.</b> IPCA mensal encadeado em número-índice. Subindo quando a variação de 12 meses supera a de 36 meses anualizada. O mês de referência passa a valer no dia {DIA_IPCA} do mês seguinte.</li>
<li><b>Regime.</b> A combinação dos dois estados, em quatro quadros. Não há nota nem peso: o regime é uma classificação.</li>
<li><b>Retorno por regime.</b> O retorno do Ibovespa entre dois pregões e o CDI dos dias úteis entre eles vão para o regime do pregão anterior, o último conhecido no fechamento. O IPCA de cada mês é distribuído igualmente pelos dias úteis do mês. Anualização por 252 dias úteis sobre a soma dos dias de cada regime. O cálculo para no último mês com IPCA publicado.</li>
<li><b>Episódio.</b> Sequência de dias seguidos no mesmo regime; termina no primeiro dia do regime seguinte.</li>
</ol>
<h3>Limites</h3>
<ul>
<li>A amostra começa em 2005 porque o histórico de taxas do Tesouro Direto começa em 31/12/2004. Os quadros reúnem poucos episódios cada, e um episódio longo pesa mais que vários curtos.</li>
<li>O swap pré-DI de 360 dias, usado em estudos de regime, deixou de ser publicado pelo Banco Central em setembro de 2019. A LTN é título público, não derivativo, e paga um prêmio pequeno sobre o swap; de 2005 a 2019, o sinal de juros pela LTN concordou com o sinal pelo swap em 95% dos dias, sem banda.</li>
<li>A taxa de recompra do Tesouro Direto inclui a margem do Tesouro sobre o mercado secundário. A banda de 0,5 p.p. absorve essa diferença, mas a data exata da troca de estado pode variar alguns dias em relação ao mercado.</li>
<li>O Ibovespa é índice de preço e não inclui dividendos; o retorno total das ações foi maior que o mostrado.</li>
<li>Os regimes descrevem o ambiente, não o explicam: crises externas, eleições e choques de commodities aparecem dentro dos quadros sem distinção.</li>
</ul>
<h3>Fontes</h3>
<ul>
<li>Selic meta (série 432), IPCA (433) e CDI (12): Sistema Gerenciador de Séries do Banco Central.</li>
<li>LTN: Preços e taxas dos títulos públicos do Tesouro Direto, Tesouro Transparente.</li>
<li>Ibovespa: Yahoo Finance (^BVSP), conferido contra a série 7 do Banco Central de 2002 a 2019 (diferença mediana zero).</li>
</ul>
<p>A ideia de cruzar o ciclo de juros com o de inflação aparece em relatórios de estratégia de mercado; as regras, os dados e os números desta página são próprios. Atualizada todo dia útil às 20h. <a href="https://github.com/alissondpoliveira/grafo-credito/blob/main/site/regimes.py">Código</a></p>
</section>"""


CSS = """
.reg{max-width:1200px}
.reg nav{flex-wrap:wrap;gap:6px 16px}.reg nav .nav-dir a{margin:0 1.1rem 0 0;color:var(--ink-2);font-weight:400}.reg nav .nav-dir a:last-child{margin-right:0}
:root{--s1:#257de0;--s3:#00b894;--s4:#f2a600;--s7:#6a4ce2;--s8:#ec4647;--sombra:0 1px 2px rgba(16,16,15,.04),0 4px 16px rgba(16,16,15,.05)}
@media (prefers-color-scheme:dark){:root:where(:not([data-theme="light"])){--s1:#338ced;--s3:#00a888;--s4:#d28e05;--s7:#9887ef;--s8:#eb6263;--sombra:0 1px 2px rgba(0,0,0,.3)}}
:root[data-theme="dark"]{--s1:#338ced;--s3:#00a888;--s4:#d28e05;--s7:#9887ef;--s8:#eb6263;--sombra:0 1px 2px rgba(0,0,0,.3)}
.reg section,.reg details{margin:0 0 28px}
.reg-topo{margin-bottom:22px}.reg-topo h1{margin-bottom:.4rem}
.aviso-estudo{background:var(--surface-2);border-left:3px solid var(--accent);border-radius:10px;padding:12px 14px;font-size:.88rem;color:var(--ink-2);margin-top:14px}
.aviso-estudo b{color:var(--ink)}
.painel{background:var(--surface);border:1px solid var(--line);border-radius:16px;padding:20px;box-shadow:var(--sombra)}
.reg h2{font-size:1.25rem;margin:0 0 .8rem}
.painel h2,.painel h3{font-family:Inter,system-ui,sans-serif;letter-spacing:0}
.painel h3{font-size:1rem;font-weight:600;margin:0 0 .7rem}
.painel p{font-size:.9rem;color:var(--ink-2);margin:.55rem 0 0}.painel p b{color:var(--ink)}
.intro{font-size:.92rem;color:var(--ink-2);margin:0 0 14px}
.nota{font-size:.8rem;color:var(--ink-3);margin:.7rem 0 0}
.cor{width:10px;height:10px;border-radius:50%;flex:none;display:inline-block;margin-right:8px;vertical-align:middle}
.cor.grande{width:18px;height:18px;margin:4px 0 0}
.faixa{width:14px;height:10px;border-radius:3px;display:inline-block;opacity:.35}
.hoje-cab{display:flex;gap:12px;align-items:flex-start;margin-bottom:14px}
.hoje-nome{font-size:1.35rem;font-weight:600;line-height:1.25}
.hoje-desde{font-size:.82rem;color:var(--ink-3);margin-top:2px;font-variant-numeric:tabular-nums}
.tiles{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(200px,100%),1fr));gap:10px;margin:0}
.tiles .tile{background:var(--bg);border:1px solid var(--line);border-radius:12px;padding:12px 14px;margin:0}
.tiles dt{font-size:.72rem;color:var(--ink-3)}.tiles dd{margin:0;font-size:1.35rem;font-weight:600;font-variant-numeric:tabular-nums}
.tiles dd.sub{font-size:.72rem;font-weight:400;color:var(--ink-3);margin-top:2px}
.leituras{margin-top:8px}
.sinais{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(460px,100%),1fr));gap:16px}
.legenda{display:flex;flex-wrap:wrap;gap:6px 16px;font-size:.8rem;color:var(--ink-2);margin:0 0 8px}
.legenda>span{display:inline-flex;align-items:center;gap:6px}.legenda .cor{margin:0}
.grafico{position:relative;height:240px}
.grafico svg{width:100%;height:100%;display:block;overflow:visible}
.grafico .eixo text{fill:var(--ink-3);font-size:11px;font-family:Inter,system-ui,sans-serif}
.grafico .grade{stroke:var(--line);stroke-width:1}
.grafico .linha{fill:none;stroke-width:1.8;stroke-linejoin:round;stroke-linecap:round}
.grafico .mira{stroke:var(--ink-3);stroke-width:1;stroke-dasharray:3 3}
.dica{position:absolute;pointer-events:none;background:var(--surface);border:1px solid var(--line-2);border-radius:10px;padding:8px 10px;font-size:.78rem;box-shadow:0 4px 16px rgba(0,0,0,.12);min-width:180px;z-index:5}
.dica b{display:block;margin-bottom:4px;font-weight:600}
.dica div{display:flex;justify-content:space-between;gap:12px;font-variant-numeric:tabular-nums}
.matriz{display:grid;grid-template-columns:auto repeat(3,minmax(0,1fr));gap:10px;margin-bottom:6px}
.m-col,.m-lin{font-size:.72rem;font-weight:600;letter-spacing:.04em;text-transform:uppercase;color:var(--ink-3);align-self:end}
.m-lin{align-self:center;writing-mode:vertical-rl;transform:rotate(180deg);text-align:center}
.m-col.margem,.m-lin.margem{color:var(--ink-3);font-weight:500}
.celula{background:var(--surface);border:1px solid var(--line);border-radius:14px;padding:14px;box-shadow:var(--sombra);display:flex;flex-direction:column}
.celula.atual{border-color:var(--accent);box-shadow:0 0 0 1px var(--accent)}
.celula h3{font-size:.92rem;font-weight:600;margin:0;display:flex;align-items:center;font-family:Inter,system-ui,sans-serif}
.celula p{font-size:.8rem;color:var(--ink-2);margin:.4rem 0 0;flex:1}
.selo{align-self:flex-start;font-size:.68rem;font-weight:600;color:var(--accent);background:color-mix(in srgb,var(--accent) 12%,transparent);border-radius:999px;padding:2px 8px;margin-top:6px}
.nums{display:grid;grid-template-columns:repeat(2,1fr);gap:6px 10px;margin:10px 0 0;padding-top:10px;border-top:1px solid var(--line)}
.nums div{margin:0}.nums dt{font-size:.68rem;color:var(--ink-3)}.nums dd{margin:0;font-size:.92rem;font-weight:600;font-variant-numeric:tabular-nums}
.tabela-wrap{overflow-x:auto}
.reg table{border-collapse:collapse;width:100%;font-size:.84rem;font-variant-numeric:tabular-nums}
.reg th{font-size:.68rem;letter-spacing:.03em;text-transform:uppercase;color:var(--ink-3);font-weight:600;text-align:right;padding:8px 6px;border-bottom:1px solid var(--line-2);vertical-align:bottom;line-height:1.3}
.reg td{text-align:right;padding:9px 6px;border-bottom:1px solid var(--line);white-space:nowrap}
.reg tbody tr:last-child td{border-bottom:0}
.reg th:first-child,.reg td:first-child{text-align:left}
.reg td.diag{color:var(--ink-3)}
.episodios summary{cursor:pointer;font-weight:600;font-size:1.05rem}
.episodios .tabela-wrap{margin-top:12px;max-height:520px;overflow-y:auto}
.metodo-reg ol,.metodo-reg ul{font-size:.88rem;color:var(--ink-2);padding-left:1.2rem;margin:.4rem 0 0}.metodo-reg li{margin:.4rem 0}
.metodo-reg li b{color:var(--ink)}.metodo-reg h3{margin-top:1.1rem}
@media (max-width:760px){.matriz{grid-template-columns:1fr}.m-canto,.m-col{display:none}.m-lin{writing-mode:horizontal-tb;transform:none;text-align:left;margin-top:8px}}
"""

JS = r"""
const DADOS = __DADOS__;
const TXT = {selic: 'Selic meta', ltn: 'LTN 1 ano', i12: 'IPCA 12 meses', i36: 'IPCA 3 anos, ao ano', ibov: 'Ibovespa',
  corte: 'Juros em corte', alta: 'Juros em alta', caindo: 'Inflação caindo', subindo: 'Inflação subindo',
  R1: 'Inflação caindo, juros em corte', R2: 'Inflação caindo, juros em alta', R3: 'Inflação subindo, juros em corte', R4: 'Inflação subindo, juros em alta'};
const CORES = {R1: '--s3', R2: '--s1', R3: '--s4', R4: '--s8'};
const NS = 'http://www.w3.org/2000/svg';
const css = v => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
const dataTxt = d => document.documentElement.lang.startsWith('en')
  ? new Date(Math.floor(d / 10000), Math.floor(d / 100) % 100 - 1, d % 100).toLocaleDateString('en-US', {month: 'short', day: 'numeric', year: 'numeric'})
  : String(d % 100).padStart(2, '0') + '/' + String(Math.floor(d / 100) % 100).padStart(2, '0') + '/' + Math.floor(d / 10000);
const fmt = (v, c) => v == null ? '–' : v.toLocaleString(document.documentElement.lang || 'pt-BR', {minimumFractionDigits: c, maximumFractionDigits: c});
const el = (tag, at) => { const e = document.createElementNS(NS, tag); for (const k in at) e.setAttribute(k, at[k]); return e; };

function faixas(chave) {
  const D = DADOS[chave], out = [];
  D.forEach((v, i) => { if (!out.length || out[out.length - 1].v !== v) out.push({v, i0: i, i1: i}); else out[out.length - 1].i1 = i; });
  return out;
}

function desenhar(id, series, chaveFaixa, corFaixa, log, rotFaixa) {
  const box = document.getElementById(id); box.textContent = '';
  const W = box.clientWidth, H = box.clientHeight, m = {l: log ? 52 : 36, r: 8, t: 8, b: 22};
  const n = DADOS.d.length, x = i => m.l + (W - m.l - m.r) * i / (n - 1);
  const tr = log ? Math.log : v => v;
  let lo = Infinity, hi = -Infinity;
  series.forEach(s => DADOS[s.k].forEach(v => { if (v != null) { lo = Math.min(lo, tr(v)); hi = Math.max(hi, tr(v)); } }));
  const folga = (hi - lo) * 0.05; lo -= folga; hi += folga;
  const y = v => m.t + (H - m.t - m.b) * (1 - (tr(v) - lo) / (hi - lo));
  const svg = el('svg', {width: W, height: H, role: 'img'});
  faixas(chaveFaixa).forEach(f => {
    const x0 = x(f.i0), x1 = f.i1 + 1 < n ? x(f.i1 + 1) : x(f.i1);
    svg.appendChild(el('rect', {x: x0, y: m.t, width: Math.max(x1 - x0, 1), height: H - m.t - m.b, fill: css(corFaixa(f.v)), opacity: 0.18}));
  });
  const eixo = el('g', {class: 'eixo'});
  const passos = log ? [10000, 20000, 50000, 100000, 200000] : null;
  const ticks = [];
  if (log) passos.forEach(p => { if (tr(p) > lo && tr(p) < hi) ticks.push(p); });
  else { const st = hi - lo > 12 ? 5 : 2; for (let v = Math.ceil(lo / st) * st; v < hi; v += st) ticks.push(v); }
  ticks.forEach(v => {
    eixo.appendChild(el('line', {class: 'grade', x1: m.l, x2: W - m.r, y1: y(v), y2: y(v)}));
    const t = el('text', {x: m.l - 6, y: y(v) + 4, 'text-anchor': 'end'}); t.textContent = log ? fmt(v / 1000, 0) + ' mil' : fmt(v, 0) + '%'; eixo.appendChild(t);
  });
  const anoIni = Math.floor(DADOS.d[0] / 10000) + 1, anoFim = Math.floor(DADOS.d[n - 1] / 10000), passoAno = W < 600 ? 5 : 2;
  for (let a = anoIni; a <= anoFim; a++) {
    if (a % passoAno) continue;
    const i = DADOS.d.findIndex(d => d >= a * 10000); if (i < 0) continue;
    const t = el('text', {x: x(i), y: H - 6, 'text-anchor': 'middle'}); t.textContent = a; eixo.appendChild(t);
  }
  svg.appendChild(eixo);
  series.forEach(s => {
    let d = ''; DADOS[s.k].forEach((v, i) => { if (v != null) d += (d ? 'L' : 'M') + x(i).toFixed(1) + ',' + y(v).toFixed(1); });
    svg.appendChild(el('path', {d, class: 'linha', stroke: css(s.cor)}));
  });
  const mira = el('line', {class: 'mira', y1: m.t, y2: H - m.b, visibility: 'hidden'}); svg.appendChild(mira);
  box.appendChild(svg);
  const dica = document.createElement('div'); dica.className = 'dica'; dica.hidden = true; box.appendChild(dica);
  const mover = ev => {
    const r = box.getBoundingClientRect(), px = (ev.touches ? ev.touches[0].clientX : ev.clientX) - r.left;
    const i = Math.max(0, Math.min(n - 1, Math.round((px - m.l) / (W - m.l - m.r) * (n - 1))));
    mira.setAttribute('x1', x(i)); mira.setAttribute('x2', x(i)); mira.setAttribute('visibility', 'visible');
    dica.textContent = '';
    const b = document.createElement('b'); b.textContent = dataTxt(DADOS.d[i]); dica.appendChild(b);
    series.forEach(s => { const l = document.createElement('div'), a = document.createElement('span'), v = document.createElement('span');
      a.textContent = TXT[s.k]; v.textContent = s.k === 'ibov' ? fmt(DADOS.ibov[i], 0) : fmt(DADOS[s.k][i], 2) + '%'; l.append(a, v); dica.appendChild(l); });
    const f = document.createElement('div'); f.textContent = rotFaixa(DADOS[chaveFaixa][i]); dica.appendChild(f);
    dica.hidden = false;
    const esq = x(i) + 12 + 200 > W ? x(i) - 12 - dica.offsetWidth : x(i) + 12;
    dica.style.left = Math.max(0, esq) + 'px'; dica.style.top = '8px';
  };
  const sair = () => { dica.hidden = true; mira.setAttribute('visibility', 'hidden'); };
  svg.addEventListener('mousemove', mover); svg.addEventListener('touchmove', mover, {passive: true});
  svg.addEventListener('mouseleave', sair); svg.addEventListener('touchend', sair);
}

function tudo() {
  desenhar('g-juros', [{k: 'selic', cor: '--ink'}, {k: 'ltn', cor: '--s7'}], 'corte', v => v ? '--s3' : '--s8', false, v => v ? TXT.corte : TXT.alta);
  desenhar('g-infl', [{k: 'i12', cor: '--ink'}, {k: 'i36', cor: '--s7'}], 'sobe', v => v ? '--s8' : '--s3', false, v => v ? TXT.subindo : TXT.caindo);
  desenhar('g-ibov', [{k: 'ibov', cor: '--ink'}], 'reg', v => CORES[v], true, v => TXT[v]);
}
tudo();
let espera; window.addEventListener('resize', () => { clearTimeout(espera); espera = setTimeout(tudo, 150); });
matchMedia('(prefers-color-scheme: dark)').addEventListener('change', tudo);
"""


def js(r: dict) -> str:
    return JS.replace("__DADOS__", json.dumps(dados_grafico(r), separators=(",", ":")))
