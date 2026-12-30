"""Gera o site estático (alissonprata.io) a partir dos dados do repositório.

Saída em site/public/: index.html (página pessoal), grafo-credito/index.html
(mapa de controle e risco, desvio em relação aos pares, simulador, tabela e modelo), artigos/
(Financial Syntax, a partir de site/artigos/*.json; ver site/importar_linkedin.py), sitemap.xml e robots.txt.
A versão em inglês sai em site/public/en/, traduzida do HTML em português (ver site/i18n.py); o que faltar na
memória de tradução fica listado em site/i18n/pendentes.json para site/traduzir.py.

Uso: python site/gerar.py
"""

import csv
import shutil
import html
import re
import unicodedata
import json
import statistics
from datetime import date, timedelta
from pathlib import Path

import aviso
import calculadora
import simulador
import i18n
import regimes

RAIZ = Path(__file__).resolve().parent.parent
PUBLICO = RAIZ / "site" / "public"
PREC = RAIZ / "dados" / "derivados" / "precificacao"
JUSTO = RAIZ / "dados" / "derivados" / "spread_justo"
UNIVERSO = RAIZ / "dados" / "referencia" / "universo_series.csv"
CONTROLADORES = RAIZ / "dados" / "referencia" / "controladores_cvm.csv"
CLAUSULAS = RAIZ / "dados" / "referencia" / "clausulas_escrituras.csv"
ARTIGOS = RAIZ / "site" / "artigos"
SITE = "https://www.alissonprata.io"
NEWSLETTER = "https://www.linkedin.com/newsletters/financial-syntax-7449592226130874368/"
# Substack (23/11/2026): publicação em português e em inglês; a versão em inglês do site troca uma pela outra (main)
SUBSTACK = "https://alissonoliveiracfp.substack.com/"
SUBSTACK_EN = "https://financialsyntax.substack.com/"
SUBSTACK_PERFIL = "https://substack.com/@alissonoliveiracfp"

FONTES = '<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin><link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500&family=Inter:wght@400;500;600;700&family=Newsreader:opsz,wght@6..72,500;6..72,600&display=swap" rel="stylesheet">'

# Tokens (11/12/2026, novo layout pedido pelo Alisson): o claro é o editorial (papel creme, serifa) e o escuro é o
# terminal (grafite e ouro). Páginas de leitura seguem o sistema; ferramentas abrem no terminal (pagina(estilo="terminal")),
# com o botão de tema para voltar ao claro. Dourado, alta, queda e série têm o mesmo papel nos dois.
_CLARO = """--bg:#f7f6f3;--surface:#ffffff;--surface-2:#efede8;--ink:#1d1b17;--ink-2:#57524a;--ink-3:#6f695e;--line:#e3e0d9;--line-2:#d1cdc3;
 --accent:#7d5f17;--ouro:#8a6a2f;--alta:#2f7d55;--queda:#b8453a;--hull:rgba(87,82,74,.06);--hull-line:rgba(87,82,74,.28);--edge:#b9b0a0;
 --div-neg-2:#1c5cab;--div-neg-1:#86b6ef;--div-0:#dcd5c8;--div-pos-1:#f0a3a2;--div-pos-2:#c7302f;--doc-oficial:#4a3aa7;--doc-noticia:#eda100;--m-energia:#eda100;--m-infra:#4a3aa7;--m-commod:#008300;--m-consumo:#e87ba4;"""
_ESCURO = """color-scheme:dark;
 --bg:#0f0f10;--surface:#18181a;--surface-2:#222225;--ink:#f4f2ee;--ink-2:#b0ada6;--ink-3:#8f8c85;--line:#29292d;--line-2:#3a3a3f;
 --accent:#d9b25a;--ouro:#d9b25a;--alta:#3fb68b;--queda:#ef6f6c;--hull:rgba(176,173,166,.06);--hull-line:rgba(176,173,166,.25);--edge:#4d4d53;
 --div-neg-2:#3987e5;--div-neg-1:#1c4f8f;--div-0:#3a3a3f;--div-pos-1:#8f3534;--div-pos-2:#e66767;--doc-oficial:#9085e9;--doc-noticia:#c98500;--m-energia:#c98500;--m-infra:#9085e9;--m-commod:#2fa84f;--m-consumo:#d55181;"""
CSS = """
:root{color-scheme:light;--mono:"IBM Plex Mono",ui-monospace,SFMono-Regular,Menlo,monospace;
 """ + _CLARO + """}
@media (prefers-color-scheme:dark){:root:where(:not([data-theme="light"])){""" + _ESCURO + """}}
:root[data-theme="dark"]{""" + _ESCURO + """}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.6 Inter,system-ui,-apple-system,"Segoe UI",sans-serif;-webkit-font-smoothing:antialiased}
main{max-width:1120px;margin:0 auto;padding:40px 16px 80px}
.estreito{max-width:680px;padding-top:48px}
.home{max-width:none;padding:0}
/* ---------- cabeçalho e rodapé únicos (etapa 1 do novo layout, 11/12/2026) ---------- */
.site-topo{background:var(--bg);border-bottom:1px solid var(--line)}
.site-in{max-width:1200px;margin:0 auto;padding:12px 16px;display:flex;align-items:center;gap:22px}
.site-marca{font-family:Newsreader,Georgia,serif;font-size:1.3rem;font-weight:600;letter-spacing:-.01em;color:var(--ink);text-decoration:none;flex:none}
.site-topo nav.site-menu{display:flex;flex-wrap:nowrap;justify-content:flex-start;gap:2px;padding:0;margin:0;border:0;font-size:.875rem;overflow-x:auto;scrollbar-width:none}
.site-topo .site-menu a{margin:0;padding:6px 10px;color:var(--ink-2);font-weight:500;text-decoration:none;white-space:nowrap}
.site-topo .site-menu a:hover{color:var(--ink)}.site-topo .site-menu a[aria-current]{color:var(--ink);box-shadow:inset 0 -2px 0 var(--ouro)}
.site-acoes{margin-left:auto;display:flex;gap:8px;align-items:center;flex:none}.site-acoes .idioma{position:static}
.site-tema{width:32px;height:32px;display:inline-grid;place-items:center;border-radius:8px;border:1px solid var(--line-2);background:var(--surface);color:var(--ink-2);padding:0;font-size:.9rem}
footer.site-rodape{margin-top:72px;padding:0;border-top:1px solid var(--line);font-size:.8125rem;color:var(--ink-3)}
.site-rodape .site-in{display:grid;grid-template-columns:auto 1fr;gap:6px 32px;padding:24px 16px 40px;align-items:start}
.site-rodape .site-marca{font-size:1.1rem}.site-rodape p{margin:0}.site-rodape .links{justify-self:end}.site-rodape .links a{margin:0 0 0 1.25rem}
.site-rodape .aviso{grid-column:1/-1;max-width:720px}
[data-estilo="terminal"] :is(.tile b,.stats dd,.res b,.tile-valor,.usd-num .v,.grande,.gauge-leitura .v){font-family:var(--mono);font-weight:500;letter-spacing:-.02em}
@media (max-width:700px){.site-in{flex-wrap:wrap;gap:4px 12px;padding:10px 12px}.site-topo nav.site-menu{order:3;flex:1 1 100%;margin:0 -10px}.site-rodape .site-in{grid-template-columns:1fr}.site-rodape .links{justify-self:start}.site-rodape .links a{margin:0 1.1rem 0 0}}
.topo-home .dek{font-size:1.15rem;max-width:680px}
.cred{font-size:.875rem;color:var(--ink-3);margin-top:.2rem}
.cartoes{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(300px,100%),1fr));gap:16px;margin-top:14px}
.cartao{background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:20px 20px 16px;display:flex;flex-direction:column}
.cartao h3{font-family:Newsreader,Georgia,serif;font-size:1.3rem;font-weight:600;margin:.15rem 0 .4rem}
.cartao h3 a{color:var(--ink);text-decoration:none}.cartao h3 a:hover{color:var(--accent)}
.cartao p{color:var(--ink-2);margin:.2rem 0 .7rem}
.cartao .mini{width:100%;height:64px;margin:.3rem 0 0;fill:var(--ink-3);opacity:.55}.cartao .mini .ref{stroke:var(--ink);stroke-width:1.5;stroke-dasharray:3 3}
.cartao .leg{font-size:.75rem;color:var(--ink-3);margin:.15rem 0 .6rem}
.stats{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin:.2rem 0 .7rem;border-top:1px solid var(--line);padding-top:10px}
.stats div{margin:0}.stats dt{font-size:.7rem;letter-spacing:.06em;text-transform:uppercase;color:var(--ink-3)}.stats dd{margin:0;font-size:1.25rem;font-weight:600;font-variant-numeric:tabular-nums}
.cartao .base{margin-top:auto}.cartao .meta{font-size:.8rem;color:var(--ink-3)}
.acoes{margin:.3rem 0 0}.acoes a{font-weight:500;margin-right:1.1rem;text-decoration:none}.acoes a::after{content:" →"}
.cartao.leve{background:transparent}
.notas{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(240px,100%),1fr));gap:20px;margin-top:10px}
.notas h3{font-size:.95rem;margin:0 0 .3rem}.notas p{color:var(--ink-2);font-size:.92rem;margin:0}
.bio{color:var(--ink-2);max-width:680px}
h1,h2,.serif{font-family:Newsreader,Georgia,serif;font-weight:600;letter-spacing:-.01em}
h1{font-size:2.6rem;line-height:1.1;margin:.25rem 0 .75rem}
h2{font-size:1.45rem;margin:0 0 .35rem}
h3{font-size:.9375rem;margin:1.25rem 0 .4rem}
p{margin:.4rem 0 .9rem}
a{color:var(--accent)}
.kicker{font-size:.75rem;font-weight:600;letter-spacing:.08em;text-transform:uppercase;color:var(--ouro)}
.dek{color:var(--ink-2);font-size:1.05rem;max-width:720px}
.muted{color:var(--ink-2)}.fraco{color:var(--ink-3)}.pequeno{font-size:.875rem}
nav{display:flex;justify-content:space-between;align-items:center;font-size:.875rem;padding-bottom:28px;border-bottom:1px solid var(--line);margin-bottom:28px}
nav a{color:var(--ink-2);text-decoration:none;margin-left:1.1rem}nav a:first-child{margin-left:0;color:var(--ink);font-weight:600}
section{margin-top:48px}
.cab{display:flex;justify-content:space-between;align-items:end;gap:16px;flex-wrap:wrap;margin-bottom:12px}
.cab p{margin:0;max-width:640px}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:0;background:var(--surface);border:1px solid var(--line);border-radius:10px;overflow:hidden;margin-top:28px}
.tile{background:var(--surface);padding:14px 16px;box-shadow:inset -1px -1px 0 var(--line)}
.tile span{display:block;font-size:.8125rem;color:var(--ink-2)}
.tile b{display:block;font-size:1.55rem;font-weight:600;font-variant-numeric:tabular-nums;margin-top:2px}
.tile small{color:var(--ink-3);font-size:.75rem}
.painel{background:var(--surface);border:1px solid var(--line);border-radius:12px}
#grafo{width:100%;height:auto;aspect-ratio:16/10;display:block;touch-action:none;border-radius:10px}
.controles{display:flex;flex-wrap:wrap;gap:8px;align-items:center;padding:10px 12px;border-bottom:1px solid var(--line)}
.controles label{font-size:.8125rem;color:var(--ink-2);display:inline-flex;gap:6px;align-items:center}
select,input,button{font:inherit;font-size:.875rem;color:var(--ink);background:var(--surface);border:1px solid var(--line-2);border-radius:6px;padding:.35rem .55rem}
button{cursor:pointer;background:var(--surface-2)}
button.ativo{background:var(--ink);color:var(--surface);border-color:var(--ink)}
.legenda{display:flex;flex-wrap:wrap;gap:6px 16px;font-size:.8125rem;color:var(--ink-2);padding:10px 12px;border-top:1px solid var(--line)}
.legenda i{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:5px;vertical-align:-1px}
.escala{display:inline-flex;align-items:center;gap:6px}.escala b{display:inline-flex}.escala b i{width:18px;height:10px;border-radius:2px;margin:0 1px 0 0}
.tip{position:fixed;pointer-events:none;background:var(--surface);color:var(--ink);border:1px solid var(--line-2);border-radius:8px;padding:8px 10px;font-size:.8125rem;line-height:1.45;max-width:300px;display:none;z-index:20;box-shadow:0 6px 24px rgba(0,0,0,.14)}
.tip b{font-weight:600}.tip .l{display:flex;justify-content:space-between;gap:14px;font-variant-numeric:tabular-nums}.tip .l span:first-child{color:var(--ink-2)}
#desvio{width:100%;display:block}
.sim{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.35fr);gap:0}
.sim>div{padding:16px}.sim>div:first-child{border-right:1px solid var(--line)}
@media (max-width:760px){.sim{grid-template-columns:1fr}.sim>div:first-child{border-right:0;border-bottom:1px solid var(--line)}}
.sim label{display:block;font-size:.8125rem;color:var(--ink-2);margin:.7rem 0 .25rem}.sim label:first-child{margin-top:0}
.sim select,.sim input{width:100%}
.botoes{display:flex;flex-wrap:wrap;gap:6px;margin-top:.6rem}
.res{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:1px;background:var(--line);border:1px solid var(--line);border-radius:8px;overflow:hidden}
.res div{background:var(--surface);padding:10px 12px}
.res small{color:var(--ink-2);display:block;font-size:.75rem}
.res b{font-size:1.15rem;font-weight:600;font-variant-numeric:tabular-nums}
.tabela{overflow:auto;max-height:640px}
table{border-collapse:collapse;width:100%;font-size:.8125rem;font-variant-numeric:tabular-nums}
th,td{padding:.42rem .6rem;border-bottom:1px solid var(--line);text-align:right;white-space:nowrap}
th{font-weight:600;color:var(--ink-2);background:var(--surface-2);position:sticky;top:0;cursor:pointer;user-select:none;z-index:1}
th:hover{color:var(--ink)}
td.t,th.t{text-align:left}
tbody tr[data-codigo]{cursor:pointer}tbody tr:hover{background:var(--surface-2)}
.marca{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:6px;vertical-align:0}
.selo.hy{border-color:var(--div-pos-2);color:var(--div-pos-2);font-weight:600}
.selo{display:inline-block;padding:0 .4rem;border-radius:4px;font-size:.75rem;border:1px solid var(--line-2);color:var(--ink-2)}
.coef td:first-child{text-align:left}
ul.metodo li{margin-bottom:.45rem;color:var(--ink-2)}ul.metodo b{color:var(--ink)}
input[type=range]{-webkit-appearance:none;appearance:none;width:100%;height:28px;background:transparent;padding:0;border:0;cursor:pointer}
input[type=range]::-webkit-slider-runnable-track{height:6px;border-radius:3px;background:linear-gradient(90deg,var(--div-neg-2),var(--div-0) 50%,var(--div-pos-2))}
input[type=range]::-moz-range-track{height:6px;border-radius:3px;background:linear-gradient(90deg,var(--div-neg-2),var(--div-0) 50%,var(--div-pos-2))}
input[type=range]::-webkit-slider-thumb{-webkit-appearance:none;width:18px;height:18px;border-radius:50%;background:var(--surface);border:2px solid var(--ink);margin-top:-6px;box-shadow:0 1px 4px rgba(0,0,0,.2)}
input[type=range]::-moz-range-thumb{width:16px;height:16px;border-radius:50%;background:var(--surface);border:2px solid var(--ink)}
.regua-marcas{display:flex;justify-content:space-between;font-size:.75rem;color:var(--ink-3);margin-top:-4px;font-variant-numeric:tabular-nums}
#curva{width:100%;height:auto;aspect-ratio:2.2/1;display:block;margin-top:10px;touch-action:none}
#trilha a{color:var(--accent);text-decoration:none}#trilha a:hover{text-decoration:underline}#trilha span{color:var(--ink)}
.busca-caixa{position:relative;margin-top:22px;max-width:720px}
#busca{width:100%;padding:.7rem .9rem;font-size:1rem;border-radius:8px;border:1px solid var(--line-2);background:var(--surface)}
#resultados{position:absolute;z-index:15;left:0;right:0;top:100%;margin:4px 0 0;padding:4px;list-style:none;background:var(--surface);border:1px solid var(--line-2);border-radius:8px;box-shadow:0 8px 24px rgba(0,0,0,.12);display:none;max-height:380px;overflow:auto}
#resultados li{padding:.45rem .6rem;border-radius:6px;cursor:pointer;font-size:.875rem}
#resultados li:hover,#resultados li.foco{background:var(--surface-2)}
#ativo{margin-top:28px}
.ativo-grade{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:0;border:1px solid var(--line);border-radius:8px;overflow:hidden;margin-top:14px}
.ativo-grade div{padding:10px 12px;box-shadow:inset -1px -1px 0 var(--line)}
.ativo-grade small{display:block;color:var(--ink-2);font-size:.75rem}.ativo-grade b{font-size:1.1rem;font-variant-numeric:tabular-nums}
.ativo-grade em{display:block;font-style:normal;font-size:.75rem;color:var(--ink-3)}
.aviso-sel{position:absolute;left:12px;bottom:12px;background:var(--surface);border:1px solid var(--line-2);border-radius:8px;padding:.45rem .7rem;font-size:.875rem;box-shadow:0 4px 14px rgba(0,0,0,.1)}
.aviso-sel a{color:var(--accent)}
#tab tbody tr.sel{background:var(--surface-2);box-shadow:inset 3px 0 0 var(--ink)}
.res span{display:block;margin-top:2px}
.boleta{border:1px solid var(--line-2);border-radius:10px;padding:14px 16px;margin:14px 0 6px;background:var(--surface)}
.boleta .linha{font-size:1.02rem;line-height:1.55}
.boleta .linha b{font-variant-numeric:tabular-nums}
.boleta .kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px 18px;margin-top:12px}
.boleta .kpi .r{font-size:.75rem;text-transform:uppercase;letter-spacing:.06em;color:var(--ink-3)}
.boleta .kpi .v{font-size:1.25rem;font-weight:650;font-variant-numeric:tabular-nums}
.boleta .kpi .s{font-size:.8125rem;color:var(--ink-2)}
.carac{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:0 22px;margin-top:6px}
.carac div{display:flex;justify-content:space-between;gap:10px;font-size:.875rem;padding:.3rem 0;border-bottom:1px solid var(--line)}
.carac div span:first-child{color:var(--ink-3)}.carac div span:last-child{text-align:right;font-variant-numeric:tabular-nums}
.legenda-macro i{width:12px;height:12px}
#ficha{margin-top:12px;padding:16px;display:none}
#ficha h3{margin:0 0 .2rem;font-family:Newsreader,Georgia,serif;font-size:1.2rem}
.ficha-grade{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:14px;margin-top:12px}
.ficha-grade h4{margin:0 0 .35rem;font-size:.8125rem;text-transform:uppercase;letter-spacing:.06em;color:var(--ink-3)}
.ficha-grade ul{list-style:none;margin:0;padding:0}.ficha-grade li{font-size:.8125rem;padding:.25rem 0;border-bottom:1px solid var(--line)}
.ficha-grade li span{color:var(--ink-3);font-variant-numeric:tabular-nums;margin-right:6px}
.ficha-grade a{color:var(--ink);text-decoration:none}.ficha-grade a:hover{color:var(--accent);text-decoration:underline}
footer{margin-top:56px;font-size:.8125rem;color:var(--ink-3);border-top:1px solid var(--line);padding-top:16px}
.links a{margin-right:1.25rem}
/* ---------- aplicativo: barra fixa, abas, telas e ficha lateral ---------- */
.pular{position:absolute;left:-999px;top:8px;z-index:60;background:var(--ink);color:var(--surface);padding:.4rem .7rem;border-radius:6px}.pular:focus{left:8px}
:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.barra{position:sticky;top:0;z-index:30;background:color-mix(in srgb,var(--bg) 90%,transparent);-webkit-backdrop-filter:saturate(1.4) blur(10px);backdrop-filter:saturate(1.4) blur(10px);border-bottom:1px solid var(--line)}
.barra-in{max-width:1240px;margin:0 auto;padding:10px 16px 2px;display:flex;align-items:center;gap:18px}
.marca-site{display:flex;flex-direction:column;text-decoration:none;color:var(--ink);line-height:1.15;flex:none}
.marca-site b{font-family:Newsreader,Georgia,serif;font-size:1.3rem;font-weight:600;letter-spacing:-.01em}
.marca-site span{font-size:.75rem;color:var(--ink-3)}
.barra .busca-caixa{flex:1;max-width:560px;margin:0;position:relative}
.barra #busca{padding:.5rem 2.2rem .5rem 2.2rem;font-size:.9375rem;border-radius:9px;background:var(--surface) url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='16' height='16' fill='none' stroke='%238a8984' stroke-width='2'%3E%3Ccircle cx='7' cy='7' r='5'/%3E%3Cpath d='m11 11 3.5 3.5'/%3E%3C/svg%3E") no-repeat 10px 50%}
.atalho,kbd{font:600 .75rem Inter,system-ui,sans-serif;border:1px solid var(--line-2);border-bottom-width:2px;border-radius:4px;padding:0 .35rem;color:var(--ink-3);background:var(--surface)}
.atalho{position:absolute;right:9px;top:50%;transform:translateY(-50%)}
.icone{width:34px;height:34px;display:inline-grid;place-items:center;border-radius:8px;border:1px solid var(--line-2);background:var(--surface);padding:0;font-size:.9375rem;color:var(--ink-2);text-decoration:none;flex:none}
.icone:hover{color:var(--ink);border-color:var(--ink-3)}
.abas{max-width:1240px;margin:0 auto;padding:0 10px;display:flex;gap:2px;overflow-x:auto;scrollbar-width:none}
nav.abas,nav#trilha{justify-content:flex-start;padding-bottom:0;margin-bottom:0;border-bottom:0}nav.abas a,nav#trilha a{margin-left:0}
.recentes[hidden]{display:none}
.abas::-webkit-scrollbar{display:none}
.abas a{flex:none;padding:.6rem .7rem .55rem;font-size:.875rem;color:var(--ink-2);text-decoration:none;border-bottom:2px solid transparent;white-space:nowrap}
.abas a:hover{color:var(--ink)}
.abas a[aria-current=page]{color:var(--ink);border-bottom-color:var(--ink);font-weight:600}
main.app{max-width:1240px;margin:0 auto;padding:26px 16px 64px}
.vista{margin-top:0}.vista[hidden]{display:none}
.vista-cab{display:flex;justify-content:space-between;align-items:flex-start;gap:10px 24px;flex-wrap:wrap;margin-bottom:14px}
.vista-cab h2{font-size:1.65rem;margin:0}
.vista-cab p{margin:.25rem 0 0;max-width:720px;color:var(--ink-2);font-size:.9375rem}
details.ajuda{font-size:.875rem;color:var(--ink-2);max-width:460px;padding-top:.4rem}
details.ajuda summary,details.legenda-det summary{cursor:pointer;color:var(--accent);font-size:.875rem;list-style:none}
details.ajuda summary::before,details.legenda-det summary::before{content:'▸ ';display:inline-block;transition:transform .15s}
details[open].ajuda summary::before,details[open].legenda-det summary::before{transform:rotate(90deg)}
details.ajuda p{margin:.4rem 0 0;background:var(--surface);border:1px solid var(--line);border-radius:8px;padding:10px 12px}
details.legenda-det{border-top:1px solid var(--line);padding:8px 12px}
details.legenda-det .legenda{border-top:0;padding:8px 0 0}
.barra-filtros,.controles{display:flex;flex-wrap:wrap;gap:8px;align-items:center;padding:10px 12px;border-bottom:1px solid var(--line)}
.espaco{flex:1}
.barra-filtros input[type=search]{min-width:220px;flex:1;max-width:340px}
.chk{display:inline-flex;gap:6px;align-items:center;font-size:.875rem;color:var(--ink-2);cursor:pointer}
.seg{display:inline-flex;border:1px solid var(--line-2);border-radius:7px;overflow:hidden;flex:none}
.seg button{border:0;border-radius:0;background:var(--surface);padding:.35rem .6rem}
.seg button+button{border-left:1px solid var(--line-2)}
.seg button.ativo{background:var(--ink);color:var(--surface)}
.rotulo-ctrl{margin-left:4px}
#trilha{display:flex;flex-wrap:wrap;gap:4px;align-items:center}
.proximo{margin-top:14px;font-size:.875rem;color:var(--ink-2)}
.heroi{max-width:780px}
.heroi h1{font-size:2.7rem}
h2.sec{font-size:1.25rem;margin:2.2rem 0 .7rem}
.jornada{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:12px;counter-reset:passo}
.jornada a{position:relative;display:flex;flex-direction:column;gap:.25rem;height:100%;text-decoration:none;color:var(--ink);background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:16px 16px 14px;transition:border-color .15s,transform .15s,box-shadow .15s}
.jornada a:hover{border-color:var(--ink-3);transform:translateY(-2px);box-shadow:0 6px 18px rgba(0,0,0,.06)}
.jornada li{counter-increment:passo}
.jornada .passo{font-size:.8125rem;color:var(--ink-3);font-weight:600;letter-spacing:.02em}
.jornada .passo::before{content:counter(passo) '. '}
.jornada b{font-family:Newsreader,Georgia,serif;font-size:1.25rem;font-weight:600}
.jornada span:not(.passo){font-size:.875rem;color:var(--ink-2)}
.jornada em{font-style:normal;font-size:.875rem;color:var(--accent);margin-top:auto;padding-top:.4rem}
.ranking{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:12px}
.ranking .painel{padding:12px 14px}
.ranking h3{margin:0 0 .4rem;font-size:.9375rem}.ranking h3 span{font-weight:400;font-size:.8125rem;margin-left:4px}
.lista-clicavel{list-style:none;margin:0;padding:0}
.lista-clicavel li{display:flex;justify-content:space-between;align-items:center;gap:12px;padding:.5rem .4rem;border-top:1px solid var(--line);cursor:pointer;font-size:.875rem;border-radius:6px}
.lista-clicavel li:hover,.lista-clicavel li:focus-visible{background:var(--surface-2)}
.lista-clicavel li>span:first-child{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.lista-clicavel li b{font-variant-numeric:tabular-nums;white-space:nowrap}
.recentes{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin:14px 0 0}
.chip{display:inline-flex;gap:6px;align-items:center;border:1px solid var(--line-2);background:var(--surface);border-radius:999px;padding:.2rem .65rem;font-size:.8125rem;cursor:pointer;color:var(--ink)}
.chip:hover{border-color:var(--ink-3)}
.tabela{max-height:calc(100vh - 230px)}
.educ{display:flex;gap:10px;align-items:flex-start;background:var(--surface);border:1px solid var(--line-2);border-left:3px solid #b26a00;border-radius:8px;padding:9px 14px;font-size:.8125rem;color:var(--ink-2);margin:0 0 18px}
#tab td:first-child,#tab th:first-child{position:sticky;left:0;z-index:2;background:var(--surface)}
#tab th:first-child{z-index:3;background:var(--surface-2)}
#tab tbody tr:hover td:first-child{background:var(--surface-2)}
#tab .extra{display:none}#tab.mostrar-extra .extra{display:table-cell}
.grafico-desvio{padding:8px 4px}
/* ficha lateral */
.fundo{position:fixed;inset:0;background:rgba(0,0,0,.32);z-index:40;opacity:0;pointer-events:none;transition:opacity .2s}
body.gaveta-aberta .fundo{opacity:1;pointer-events:auto}
.gaveta{position:fixed;top:0;right:0;bottom:0;width:min(540px,100vw);background:var(--surface);border-left:1px solid var(--line-2);z-index:41;display:flex;flex-direction:column;transform:translateX(102%);transition:transform .25s ease;box-shadow:-14px 0 36px rgba(0,0,0,.14)}
body.gaveta-aberta .gaveta{transform:none}
.gaveta[hidden]{display:none}
.gav-topo{display:flex;gap:10px;align-items:flex-start;padding:14px 16px 8px 18px}
.gav-cab{flex:1;min-width:0}
.gav-cab h2{font-size:1.55rem;margin:.1rem 0 0;line-height:1.15}
.gav-cab h2 small{font-family:Inter,system-ui,sans-serif;font-size:.9rem;font-weight:400;color:var(--ink-2);display:block;margin-top:2px}
.gav-cab .linha-info{font-size:.8125rem;color:var(--ink-2);margin:.35rem 0 0}
.gav-acoes{display:flex;gap:6px;flex-wrap:wrap;margin-top:10px}
.gav-acoes button{font-size:.8125rem}
.gav-abas{display:flex;gap:0;overflow-x:auto;padding:0 10px;border-bottom:1px solid var(--line);flex:none;scrollbar-width:none}
.gav-abas::-webkit-scrollbar{display:none}
.gav-abas button{border:0;background:none;border-bottom:2px solid transparent;border-radius:0;padding:.55rem .65rem;color:var(--ink-2);white-space:nowrap;font-size:.875rem}
.gav-abas button[aria-selected=true]{color:var(--ink);border-bottom-color:var(--ink);font-weight:600}
.gav-corpo{overflow-y:auto;padding:12px 18px 40px;flex:1;overscroll-behavior:contain}
.gav-corpo .boleta{margin-top:4px}
.gav-corpo .boleta .kpis{grid-template-columns:repeat(2,minmax(0,1fr))}
.gav-corpo .boleta .kpi .v{font-size:1.1rem}
.gav-corpo h3:first-child{margin-top:.2rem}
.gav-corpo .tabela{max-height:300px;border:1px solid var(--line);border-radius:8px}
.passos{margin-top:22px;border-top:1px solid var(--line);padding-top:12px}
.passos h3{margin:0 0 .5rem}
.passos .lista-clicavel li{border-top:0;border-bottom:1px solid var(--line)}
.passos .lista-clicavel li>span:last-child{color:var(--accent)}
.info{display:inline-grid;place-items:center;position:relative;width:15px;height:15px;margin:0 0 0 5px;padding:0;border:1px solid var(--ink-3);border-radius:50%;background:none;color:var(--ink-3);font:italic 600 10px/1 Georgia,serif;text-transform:none;letter-spacing:0;vertical-align:1px;cursor:help;flex:none}
.info::after{content:'';position:absolute;inset:-7px}
.info:hover,.info:focus-visible,.info[aria-describedby]{color:var(--accent);border-color:var(--accent)}
.info-pop{position:fixed;z-index:70;display:none;max-height:calc(100vh - 16px);overflow:auto;background:var(--surface);color:var(--ink);border:1px solid var(--line-2);border-radius:10px;padding:10px 12px;font-size:.8125rem;line-height:1.5;box-shadow:0 10px 30px rgba(0,0,0,.18)}
.info-pop b{display:block;font-size:.875rem;margin-bottom:.2rem}.info-pop p{margin:.35rem 0 0}
.formula{display:block;font-family:ui-monospace,SFMono-Regular,Consolas,monospace;font-size:.75rem;background:var(--surface-2);border-radius:6px;padding:6px 8px;margin:.4rem 0;color:var(--ink)}
.choque-bloco{margin-top:.9rem;padding:10px 12px 8px;border:1px solid var(--line);border-radius:10px;background:var(--surface)}
.choque-bloco.desativado{opacity:.55}
.choque-cab{display:flex;justify-content:space-between;align-items:baseline;gap:8px}
.sim .choque-cab label{margin:0;font-size:.875rem;color:var(--ink)}
.choque-cab b{font-size:1.15rem;font-variant-numeric:tabular-nums}
.choque-exato{display:flex;gap:6px;align-items:center;margin-top:4px}
.choque-exato .passo{width:34px;height:34px;padding:0;font-size:1.1rem;font-weight:600;line-height:1;flex:none}
.choque-exato .passo:disabled{opacity:.5;cursor:not-allowed}
.sim .choque-exato input{width:90px}
.cenarios{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin:.9rem 0 .4rem}
.cenarios button{font-size:.8125rem;padding:.3rem .55rem}
.cenarios button.ativo{background:var(--ink);color:var(--surface);border-color:var(--ink)}
.res .res-largo{grid-column:1/-1}
#cascata{width:100%;display:block;margin-top:8px}
.mapa-choques{margin-top:14px;padding:14px 16px}
.cab-mini{display:flex;flex-wrap:wrap;gap:4px 14px;align-items:baseline;margin-bottom:6px}.cab-mini h3{margin:0}
#mapaChoques{width:100%;max-width:760px;display:block}
.eqs{background:var(--surface-2);border-radius:8px;padding:4px 10px;margin:.5rem 0;overflow-x:auto}
.eqs .katex-display{margin:.45rem 0;text-align:left}
.eqs .katex{font-size:1.02em;color:var(--ink)}
.eq-nota{font-size:.75rem;color:var(--ink-2);margin:.1rem 0 .4rem !important}
.glossario dd .eqs{margin:.45rem 0}
.glossario{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:4px 28px;margin:0}
.glossario div{padding:.6rem 0;border-bottom:1px solid var(--line)}
.glossario dt{font-weight:600;font-size:.88rem}.glossario dd{margin:.15rem 0 0;font-size:.875rem;color:var(--ink-2)}
.glossario dd span{display:block;margin-top:.3rem}
.status-dados{font-style:normal;margin-left:4px;color:var(--accent)}
.status-dados::before{content:'';display:inline-block;width:6px;height:6px;border-radius:50%;background:currentColor;margin-right:4px;vertical-align:1px;animation:pulso 1s ease-in-out infinite}
.status-dados.erro{color:var(--div-pos-2)}.status-dados.erro::before{animation:none}
@keyframes pulso{50%{opacity:.25}}
@media (prefers-reduced-motion:reduce){.status-dados::before{animation:none}*{transition:none !important}}
.carregando{color:var(--ink-2);font-size:.875rem;padding:1rem 0}
.vazio{padding:16px 12px;margin:0;color:var(--ink-2);font-size:.875rem}
#tab tbody tr[data-codigo]:focus-visible{outline:2px solid var(--accent);outline-offset:-2px}
.mini-sim label{display:block;font-size:.8125rem;color:var(--ink-2);margin-bottom:.2rem}
@media (min-width:1280px){
 body.gaveta-aberta .fundo{opacity:0;pointer-events:none}
 body{transition:padding-right .25s ease}
 body.gaveta-aberta{padding-right:540px}
 .gaveta{box-shadow:none}
}
@media (max-width:760px){
 .barra-in{flex-wrap:wrap;gap:8px 12px;padding-top:8px}
 .barra .busca-caixa{order:3;flex-basis:100%;max-width:none}
 .atalho{display:none}
 .marca-site b{font-size:1.15rem}
 .marca-site{flex:1 1 0;min-width:0}
 .marca-site span{white-space:normal}
 main.app{padding-top:18px}
 .heroi h1{font-size:2.1rem}
 .vista-cab h2{font-size:1.35rem}
 .tiles{grid-template-columns:repeat(2,minmax(0,1fr))}
 .barra-filtros input[type=search]{min-width:0;max-width:none;flex-basis:100%}
 .barra-filtros select{flex:1}
 .rotulo-ctrl{display:none}
 .so-largo{display:none}
 .controles .espaco{display:none}
 .controles select{flex:1 1 100%}
 .gaveta{width:100vw;border-left:0}
 .gav-cab h2{font-size:1.35rem}
 .tabela{max-height:none}
}
"""


FAVICON = ("data:image/svg+xml," + "%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='7' fill='%231c5cab'/%3E"
           "%3Ctext x='16' y='22' font-family='Georgia,serif' font-size='16' font-weight='700' fill='white' text-anchor='middle'%3EAP%3C/text%3E%3C/svg%3E")


def link_idioma() -> str:
    """Marcador do botão PT | EN; i18n.finalizar() troca pelo link certo de cada idioma."""
    return i18n.MARCADOR_IDIOMA


def pagina(titulo: str, descricao: str, corpo: str, head_extra: str = "", caminho: str | None = None, botao: bool = False,
           estilo: str = "editorial") -> str:
    """caminho: endereço da página sem o /en (ex.: "/artigos"); com ele, entram as versões alternativas por idioma.
    estilo: "editorial" segue o tema do sistema; "terminal" abre no escuro, salvo se a pessoa escolheu o claro.
    botao: botão de idioma solto no canto (o padrão agora é o que vai dentro de topo())."""
    tema = ("<script>try{document.documentElement.dataset.theme=localStorage.getItem('tema')||'dark'}"
            "catch(e){document.documentElement.dataset.theme='dark'}</script>") if estilo == "terminal" else ""
    alternativas = ""
    if caminho is not None:
        alternativas = (f'<link rel="alternate" hreflang="pt-BR" href="{SITE}{caminho}"><link rel="alternate" hreflang="en" href="{SITE}/en{caminho}">'
                        f'<link rel="alternate" hreflang="x-default" href="{SITE}{caminho}"><meta name="caminho" content="{caminho}">')
        if 'rel="canonical"' not in head_extra:  # páginas sem canonical próprio (ex.: Grafo de Crédito) declaram o endereço sem barra final
            alternativas += f'<link rel="canonical" href="{SITE}{caminho}">'
    return f"""<!doctype html>
<html lang="pt-BR" data-estilo="{estilo}">
<head>
<meta charset="utf-8">
{tema}
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(titulo)}</title>
<meta name="description" content="{html.escape(descricao)}">
<link rel="icon" href="{FAVICON}">
{alternativas}
{head_extra}
{FONTES}
<style>{CSS}{aviso.CSS}{i18n.CSS_IDIOMA}</style>
</head>
<body>
{link_idioma() if botao else ""}
{corpo}
</body>
</html>
"""


_link_en = i18n.link_en_para(SITE, "https://beneish.alissonprata.io")


def I(k: str) -> str:
    """Botão "i" do glossário; o texto da explicação vem do GLOSS no JavaScript."""
    return f'<button type="button" class="info" data-info="{k}" aria-label="Explicação">i</button>'


def num(v, casas=2):
    if v in ("", None):
        return "–"
    return f"{float(v):,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".").replace("-", "−")


def _mini_hist(valores: list, minimo: float, maximo: float, marca: float | None = None, faixas: int = 28) -> str:
    """Histograma pequeno em SVG para os cartões da página inicial (cor do texto secundário, linha de referência)."""
    vs = [v for v in valores if v is not None and minimo <= v <= maximo]
    if len(vs) < 10:
        return ""
    passo = (maximo - minimo) / faixas
    cont = [0] * faixas
    for v in vs:
        cont[min(faixas - 1, int((v - minimo) / passo))] += 1
    W, H, topo = 280, 64, max(cont)
    lb = W / faixas
    barras = "".join(f'<rect x="{i * lb + 1:.1f}" y="{H - 2 - c / topo * (H - 8):.1f}" width="{lb - 2:.1f}" height="{c / topo * (H - 8):.1f}" rx="1.5"/>'
                     for i, c in enumerate(cont) if c)
    linha = ""
    if marca is not None and minimo < marca < maximo:
        x = (marca - minimo) / (maximo - minimo) * W
        linha = f'<line x1="{x:.1f}" x2="{x:.1f}" y1="0" y2="{H}" class="ref"/>'
    return f'<svg class="mini" viewBox="0 0 {W} {H}" role="img" aria-hidden="true"><g>{barras}</g>{linha}</svg>'


def _numeros_home() -> dict:
    """Números dos dois projetos para os cartões. Falha de leitura deixa o cartão só com texto."""
    out = {"grafo": None, "beneish": None, "bancos": None}
    try:
        d = json.loads((PUBLICO / "grafo-credito" / "dados.json").read_text(encoding="utf-8"))
        dias = sorted((RAIZ / "dados" / "anbima" / "debentures" / "normalizado").glob("*/*.csv"))
        dia = dias[-1].stem if dias else ""
        out["grafo"] = {"series": len(d["series"]), "emissores": len({x["emissor"] for x in d["series"]}),
                        "grupos": len({x["grupo"] for x in d["desvios"]}), "data": dia[8:10] + "/" + dia[5:7] + "/" + dia[:4] if dia else "",
                        "svg": _mini_hist([x.get("desvio") for x in d["desvios"]], -150, 150, 0)}
    except Exception as exc:
        print(f"home: números do Grafo indisponíveis ({exc})")
    try:
        import urllib.request
        req = urllib.request.Request("https://beneish.alissonprata.io/dados.json", headers={"User-Agent": "alissonprata.io"})
        b = json.load(urllib.request.urlopen(req, timeout=30))
        ms = [e["mscore"] for e in b["empresas"] if e.get("mscore") is not None]
        per = b.get("periodo") or {}
        if per.get("ltm"):  # últimos 12 meses (ITR + DFP) até o fim do trimestre
            rotulo = f"12 meses até {per['fim'][5:7]}/{per['fim'][:4]}"  # número no mês: a tradução não muda a cada trimestre
        else:
            rotulo = f"exercício {b['exercicio']}"
        out["beneish"] = {"empresas": len(ms), "acima": sum(m > b["limiar"] for m in ms), "exercicio": b["exercicio"], "rotulo": rotulo,
                          "svg": _mini_hist(ms, -5, 1, b["limiar"])}
    except Exception as exc:
        print(f"home: números do M-Score indisponíveis ({exc})")
    try:
        import urllib.request
        req = urllib.request.Request("https://beneish.alissonprata.io/bancos.json", headers={"User-Agent": "alissonprata.io"})
        k = json.load(urllib.request.urlopen(req, timeout=60))
        out["bancos"] = {"avaliadas": sum(1 for i in k["instituicoes"] if i.get("avaliavel")), "data_base": str(k["data_base"])}
    except Exception as exc:
        print(f"home: números dos bancos indisponíveis ({exc})")
    return out


def _csv_ultimos(caminho: Path, col: str, n: int = 2, ate: str | None = None) -> list[tuple[str, float]]:
    """Últimas n linhas com valor de uma coluna de CSV (data na coluna "data"), até a data `ate`, se dada."""
    with caminho.open(encoding="utf-8") as f:
        lin = [(r["data"], float(r[col])) for r in csv.DictReader(f) if r.get(col) and (ate is None or r["data"] <= ate)]
    return lin[-n:]


def _mercado_home() -> dict:
    """Números da faixa de mercado e dos cartões da home. Cada item que falhar some da faixa, sem derrubar a página."""
    bcb, merc, hoje = RAIZ / "dados" / "bcb", RAIZ / "dados" / "mercado", date.today().isoformat()
    out = {}
    def item(nome, f):
        try:
            out[nome] = f()
        except Exception as exc:
            print(f"home: {nome} indisponível ({exc})")
    var = lambda l: l[-1][1] / l[-2][1] - 1
    item("selic", lambda: _csv_ultimos(bcb / "selic_meta.csv", "valor", 1, hoje)[-1][1])
    item("cdi", lambda: (1 + _csv_ultimos(bcb / "cdi_diario.csv", "valor", 1)[-1][1] / 100) ** 252 - 1)
    item("ptax", lambda: (lambda l: (l[-1][1], var(l), l[-1][0]))(_csv_ultimos(bcb / "ptax_venda.csv", "valor")))
    item("ibov", lambda: (lambda l: (l[-1][1], var(l), l[-1][0]))(_csv_ultimos(merc / "ibovespa.csv", "fechamento")))
    item("imab", lambda: (lambda l: (l[-1][1], var(l)))(_csv_ultimos(merc / "ima.csv", "IMA-B")))

    def ipca12():
        with (bcb / "ipca_mensal.csv").open(encoding="utf-8") as f:
            l = [(r["mes"], float(r["variacao_pct"])) for r in csv.DictReader(f) if r.get("variacao_pct")][-12:]
        v = 1.0
        for _, x in l:
            v *= 1 + x / 100
        return v - 1, l[-1][0]
    item("ipca12", ipca12)

    def focus():  # medianas da última pesquisa Focus para o ano seguinte
        with (bcb / "focus_anual.csv").open(encoding="utf-8") as f:
            l = list(csv.DictReader(f))
        ult = max(r["data_pesquisa"] for r in l)
        ano = str(int(ult[:4]) + 1)
        v = {r["indicador"]: float(r["mediana"]) for r in l if r["data_pesquisa"] == ult and r["ano"] == ano}
        return ano, v["IPCA"], v["Selic"]
    item("focus", focus)

    def pib():  # IBGE, Contas Nacionais Trimestrais (SIDRA 5932): PIB acumulado em 4 trimestres contra os 4 anteriores
        from urllib.request import urlopen
        url = "https://apisidra.ibge.gov.br/values/t/5932/n1/all/v/6562/p/last%201/c11255/90707"
        with urlopen(url, timeout=20) as r:
            x = json.load(r)[1]
        return float(x["V"]) / 100, x["D3N"]
    item("pib", pib)

    def ihfa():
        l = _csv_ultimos(merc / "ihfa.csv", "IHFA", 400)
        base = [v for d, v in l if d[:4] < l[-1][0][:4]][-1]
        return l[-1][1] / base - 1
    item("ihfa", ihfa)

    def funil():  # dólar no funil: posição da PTAX nas bandas de 20 dias úteis e 2 desvios, como na calculadora
        p = [v for _, v in _csv_ultimos(bcb / "ptax_venda.csv", "valor", 20)]
        m = sum(p) / len(p)
        dp = (sum((x - m) ** 2 for x in p) / len(p)) ** .5
        return (p[-1] - (m - 2 * dp)) / (4 * dp)
    item("funil", funil)

    def calc():  # R$ 10 mil a 100% do CDI nos últimos 5 anos, bruto (o primeiro cartão da calculadora)
        with (bcb / "cdi_diario.csv").open(encoding="utf-8") as f:
            l = [(r["data"], float(r["valor"])) for r in csv.DictReader(f)]
        fim = date.fromisoformat(l[-1][0])
        ini = fim.replace(year=fim.year - 5).isoformat()
        v = 10000.0
        for d, x in l:
            if ini <= d < l[-1][0]:
                v *= 1 + x / 100
        return v
    item("calc", calc)

    def regime():
        r = regimes.calcular()
        return regimes.NOME[r["hoje"]["reg"]], regimes.COR[r["hoje"]["reg"]]
    item("regime", regime)
    return out


def _faixa(m: dict) -> str:
    """Faixa rolante no topo da home: dados macro e fechamentos do último pregão coletado (gerados aqui) e, por cima,
    as cotações do dia que o script da home busca em /api/cotacoes (B3 com cerca de 15 minutos de atraso, exterior
    pelo Yahoo Finance). Sem as cotações do dia, fica o fechamento do Ibovespa."""
    pct = lambda v, c=2: f"{v * 100:+.{c}f}%".replace(".", ",").replace("-", "−")
    br = lambda v, c=2: f"{v:,.{c}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    seta = lambda v: f'<div class="{"sobe" if v >= 0 else "cai"}">{pct(v)}</div>'
    zona = lambda p: "abaixo do funil" if p < 0 else "perto da banda de baixo" if p < .2 else "meio do funil" if p <= .8 else "perto da banda de cima" if p <= 1 else "acima do funil"
    macro, fech = [], []
    if "selic" in m:
        macro.append(f'<div class="r">Selic</div><div class="n">{br(m["selic"])}%</div>')
    if "cdi" in m:
        macro.append(f'<div class="r">CDI</div><div class="n">{br(m["cdi"] * 100)}%</div>')
    if "ipca12" in m:
        macro.append(f'<div class="r">IPCA 12 meses</div><div class="n">{br(m["ipca12"][0] * 100)}%</div>')
    if "pib" in m:
        macro.append(f'<div class="r">PIB 4 trimestres</div><div class="n">{pct(m["pib"][0], 1)}</div>')
    if "focus" in m:
        macro.append(f'<div class="r">Focus IPCA {m["focus"][0]}</div><div class="n">{br(m["focus"][1])}%</div>')
        macro.append(f'<div class="r">Focus Selic {m["focus"][0]}</div><div class="n">{br(m["focus"][2])}%</div>')
    if "ptax" in m:
        fech.append(f'<div class="r">PTAX</div><div class="n">R$ {br(m["ptax"][0], 4)}</div>{seta(m["ptax"][1])}')
    if "funil" in m:
        fech.append(f'<div class="r">Dólar no funil</div><div class="n">{zona(m["funil"])}</div>')
    if "ibov" in m:
        fech.append(f'<div class="r">Ibovespa</div><div class="n">{br(m["ibov"][0], 0)}</div>{seta(m["ibov"][1])}')
    if "imab" in m:
        fech.append(f'<div class="r">IMA-B</div>{seta(m["imab"][1])}')
    if "ihfa" in m:
        fech.append(f'<div class="r">IHFA no ano</div><div class="n">{pct(m["ihfa"])}</div>')
    if not macro and not fech:
        return ""
    grupo = lambda rot, its, extra="": (f'<div class="faixa-g"{extra}><div class="faixa-rot">{rot}</div>'
                                        + "".join(f'<div class="faixa-it">{x}</div>' for x in its) + "</div>")
    data = f'fechamento de {m["ibov"][2][8:10]}/{m["ibov"][2][5:7]}' if "ibov" in m else "último fechamento"
    return ('<div class="faixa" aria-label="Mercado"><div class="faixa-in"><div class="faixa-trilho" id="faixa">'
            + '<div class="faixa-g" id="faixa-agora" hidden><div class="faixa-rot">Agora</div></div>'
            + (grupo("Macro", macro) if macro else "") + (grupo(data, fech) if fech else "")
            + "</div></div></div>")


# cotações do dia e carrossel do News Digest (busca no navegador; sem resposta, a faixa fica com os fechamentos)
JS_HOME = r"""
(function(){
const L=document.documentElement.lang==='en'?'en-US':'pt-BR';
const RM='(prefers-reduced-motion: reduce)';
const br=(v,c)=>v.toLocaleString(L,{minimumFractionDigits:c,maximumFractionDigits:c});
const pct=v=>(v>=0?'+':'−')+br(Math.abs(v*100),2)+'%';
const pp=v=>(v>=0?'+':'−')+br(Math.abs(v),2)+' p.p.';
const NOMES={ibov:['Ibovespa',0,'',''],smll:['Small Caps',0,'',''],ifix:['IFIX',0,'',''],
 usd:['Dólar',4,'R$ ',''],eur:['Euro',4,'R$ ',''],spx:['S&P 500',0,'',''],ndx:['Nasdaq',0,'',''],
 ust:['Treasury 10 anos',2,'','%'],brent:['Petróleo Brent',2,'US$ ',''],
 ouro:['Ouro',0,'US$ ',''],btc:['Bitcoin',0,'US$ ','']};
const TAXA={ust:1};
const DI=/^di(\d\d)$/;
const esc=t=>String(t).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
function rolar(trilho){
 if(matchMedia(RM).matches||trilho.dataset.rola)return;
 trilho.dataset.rola=1;
 trilho.insertAdjacentHTML('beforeend',trilho.innerHTML.replace(/ id="[^"]*"/g,''));
 [...trilho.children].slice(trilho.children.length/2).forEach(x=>x.setAttribute('aria-hidden','true'));
 trilho.style.setProperty('--dur',Math.max(20,trilho.scrollWidth/2/45)+'s');
 trilho.classList.add('rola');
}
const trilho=document.getElementById('faixa');
if(trilho){
 fetch('/api/cotacoes').then(r=>r.ok?r.json():Promise.reject()).then(d=>{
  (d.itens||[]).forEach(x=>{const m=DI.exec(x.id);if(m){NOMES[x.id]=['DI jan/'+m[1],2,'','%'];TAXA[x.id]=1;}});
  const its=(d.itens||[]).filter(x=>NOMES[x.id]&&isFinite(x.v));
  if(!its.length)return Promise.reject();
  const h=its.map(x=>{const n=NOMES[x.id];const dif=TAXA[x.id]?x.v-x.v/(1+x.var):null;
   return '<div class="faixa-it"><div class="r">'+n[0]+'</div><div class="n">'+n[2]+br(x.v,n[1])+n[3]+'</div><div class="'+(x.var>=0?'sobe':'cai')+'">'+(dif!==null?pp(dif):pct(x.var))+'</div></div>';}).join('');
  const g=document.getElementById('faixa-agora');
  g.insertAdjacentHTML('beforeend',h);
  g.querySelector('.faixa-rot').textContent='Hoje, com atraso';
  g.hidden=false;
 }).catch(()=>{}).finally(()=>rolar(trilho));
}
const sec=document.getElementById('noticias');
if(sec){
 fetch('/api/noticias').then(r=>r.ok?r.json():Promise.reject()).then(d=>{
  const its=(d.itens||[]).slice(0,18);
  if(!its.length)return;
  const quando=q=>{const t=new Date(q);return t.toLocaleDateString(L,{day:'2-digit',month:'2-digit'})};
  const tr=document.getElementById('noticias-trilho');
  tr.innerHTML=its.map(x=>'<a class="noticia" href="'+esc(x.link)+'"><span class="nt-ed">'+esc(x.edicao)+' · '+quando(x.quando)+'</span><span class="nt-tit">'+esc(x.titulo)+'</span></a>').join('');
  sec.hidden=false;
  if(!matchMedia(RM).matches){
   tr.insertAdjacentHTML('beforeend',tr.innerHTML);
   [...tr.children].slice(its.length).forEach(x=>{x.setAttribute('aria-hidden','true');x.tabIndex=-1});
   tr.style.setProperty('--dur',Math.max(40,its.length*6)+'s');
   tr.classList.add('rola');
  }
 }).catch(()=>{});
}
})();
"""

CSS_HOME = ('\n/* ---------- home (etapa 2 do novo layout, 11/12/2026) ---------- */\n.faixa{background:var(--ink);color:var(--bg)}\n.faixa-in{overflow:hidden;font-size:.8125rem;white-space:nowrap}\n.faixa-trilho{display:flex;width:max-content;padding:9px 0}\n.faixa-trilho.rola{animation:rolar var(--dur,60s) linear infinite}.faixa:hover .faixa-trilho,.faixa:focus-within .faixa-trilho{animation-play-state:paused}\n@keyframes rolar{from{transform:translateX(0)}to{transform:translateX(-50%)}}\n.faixa-g{display:flex;gap:26px;align-items:baseline;padding:0 26px 0 16px}.faixa-g[hidden]{display:none}\n.faixa-rot{font-size:.68rem;font-weight:600;letter-spacing:.08em;text-transform:uppercase;color:var(--ouro);opacity:.95}\n@media (prefers-reduced-motion:reduce){.faixa-in{overflow-x:auto;scrollbar-width:none}}\n.faixa-it{display:flex;gap:6px;align-items:baseline}.faixa-it .r{opacity:.72}.faixa-it .n{font-family:var(--mono);font-weight:500}\n.faixa-it .sobe,.faixa-it .cai{font-family:var(--mono);font-size:.75rem}.faixa-it .sobe{color:#7fc99a}.faixa-it .cai{color:#ef9a8e}\n.h-noticias{padding:0 0 44px}.h-noticias[hidden]{display:none}\n.h-noticias .h-cab{display:flex;justify-content:space-between;align-items:baseline;gap:16px;flex-wrap:wrap;margin-bottom:12px}\n.h-noticias h2{font-size:.75rem;font-family:Inter,system-ui,sans-serif;font-weight:600;letter-spacing:.08em;text-transform:uppercase;color:var(--ouro);margin:0}\n.h-noticias .h-cab a{font-size:.85rem;font-weight:500;text-decoration:none}\n.nt-janela{overflow:hidden;-webkit-mask-image:linear-gradient(90deg,transparent,#000 4%,#000 96%,transparent);mask-image:linear-gradient(90deg,transparent,#000 4%,#000 96%,transparent)}\n.nt-trilho{display:flex;gap:14px;width:max-content}.nt-trilho.rola{animation:rolar var(--dur,90s) linear infinite}.nt-janela:hover .nt-trilho,.nt-janela:focus-within .nt-trilho{animation-play-state:paused}\n.noticia{display:flex;flex-direction:column;gap:6px;width:280px;flex:none;background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:14px 16px;text-decoration:none;color:var(--ink)}\n.noticia:hover{border-color:var(--accent)}.nt-ed{font-size:.7rem;font-weight:600;letter-spacing:.04em;text-transform:uppercase;color:var(--ink-3)}\n.nt-tit{font-family:Newsreader,Georgia,serif;font-size:1.05rem;font-weight:600;line-height:1.3;white-space:normal}\n@media (prefers-reduced-motion:reduce){.nt-janela{overflow-x:auto}}\n.h-in{max-width:1200px;margin:0 auto;padding:0 16px}\n.h-heroi{display:grid;grid-template-columns:minmax(0,1.5fr) minmax(0,1fr);gap:48px;padding-top:56px;padding-bottom:48px;align-items:start}\n.h-heroi h1{font-size:3.1rem;margin:.35rem 0 .8rem}\n.h-ultimos{border-left:1px solid var(--line);padding-left:28px}\n.h-ultimos h2{font-size:.75rem;font-family:Inter,system-ui,sans-serif;font-weight:600;letter-spacing:.08em;text-transform:uppercase;color:var(--ouro);margin:0 0 .4rem}\n.h-ultimos ol{list-style:none;margin:0;padding:0}.h-ultimos li{padding:.7rem 0;border-bottom:1px solid var(--line)}\n.h-ultimos li a{font-family:Newsreader,Georgia,serif;font-size:1.1rem;font-weight:600;line-height:1.3;color:var(--ink);text-decoration:none}.h-ultimos li a:hover{color:var(--accent)}\n.h-ultimos time{display:block;font-size:.75rem;color:var(--ink-3);margin-top:2px}\n.bloco-terminal{' + _ESCURO + 'background:var(--bg);color:var(--ink);padding:44px 0 48px;border-top:1px solid var(--line);border-bottom:1px solid var(--line)}\n.bloco-terminal .h-cab{display:flex;justify-content:space-between;align-items:baseline;gap:16px;flex-wrap:wrap;margin-bottom:18px}\n.bloco-terminal h2{margin:0}.bloco-terminal .h-cab p{margin:0;color:var(--ink-2);font-size:.9rem}\n.cards-num{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(250px,100%),1fr));gap:14px}\n.card-num{background:var(--surface);border:1px solid var(--line);border-radius:10px;padding:16px 18px 14px;display:flex;flex-direction:column}\n.card-num .kicker{font-size:.7rem}\n.card-num h3{font-family:Newsreader,Georgia,serif;font-size:1.2rem;font-weight:600;margin:.15rem 0 .5rem}.card-num h3 a{color:var(--ink);text-decoration:none}.card-num h3 a:hover{color:var(--accent)}\n.card-num .val{font-family:var(--mono);font-size:1.9rem;font-weight:500;letter-spacing:-.02em;line-height:1.1;font-variant-numeric:tabular-nums}\n.card-num .ctx{color:var(--ink-2);font-size:.875rem;margin:.2rem 0 .4rem}\n.card-num .mini{width:100%;height:48px;margin:.2rem 0 .3rem;fill:var(--ouro);opacity:.75}.card-num .mini .ref{stroke:var(--ink);stroke-width:1.5;stroke-dasharray:3 3}\n.card-num .desc{color:var(--ink-2);font-size:.85rem;margin:.2rem 0 .7rem}\n.card-num .meta{margin-top:auto;font-size:.75rem;color:var(--ink-3)}.card-num .acoes{margin:.4rem 0 0;font-size:.875rem}\n.h-secao{padding-top:56px}.h-secao>h2{margin-bottom:14px}\n.home .notas{margin-top:6px}.home .bio{font-size:1rem}\n@media (max-width:820px){.h-heroi{grid-template-columns:1fr;gap:28px;padding-top:36px}.h-heroi h1{font-size:2.4rem}.h-ultimos{border-left:0;padding-left:0}}\n')


def gerar_home() -> str:
    n = _numeros_home()
    fmtn = lambda v: f"{v:,}".replace(",", ".")
    g, b, k = n["grafo"], n["beneish"], n["bancos"]
    datas_b = (f' · {b["rotulo"]}' if b else "") + (f' · bancos em {k["data_base"][4:]}/{k["data_base"][:4]}' if k else "")
    m = _mercado_home()
    br = lambda v, c=0: f"{v:,.{c}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    ultimos = "".join(f'<li><a href="/artigos/{a["slug"]}" data-i18n-skip>{html.escape(a["titulo"])}</a><time datetime="{a["publicado"]}">{_data_br(a["publicado"])}</time></li>'
                      for a in _artigos()[:4])
    ultimos = f'<aside class="h-ultimos" aria-labelledby="t-ult"><h2 id="t-ult">Últimos artigos</h2><ol>{ultimos}</ol><p class="acoes"><a href="/artigos">Todos os artigos</a></p></aside>' if ultimos else ""
    val_reg = (f'<div class="val" style="font-size:1.25rem;font-family:Newsreader,Georgia,serif;font-weight:600;letter-spacing:0">'
               f'{m["regime"][0]}</div>'
               if "regime" in m else "")
    corpo = f"""{topo()}
<main class="home">
{_faixa(m)}
<div class="h-in h-heroi">
<header class="topo-home">
<div class="kicker">Crédito privado · qualidade contábil · mercado brasileiro</div>
<h1>Alisson Prata</h1>
<p class="dek">Especialista em investimentos e alocação de ativos, com experiência em carteiras de alta renda, crédito privado, suitability e análise macroeconômica na XP Investimentos, no Santander e no Itaú Unibanco.</p>
<p class="dek">Engenheiro de produção (UFTM), com MBA em Investimentos e Private Banking (Ibmec), CFP®, C-Pro I (ANBIMA) e aprovado no Level I do CFA. Aqui publico, de forma independente, modelos analíticos, estudos de crédito e acompanhamentos de mercado feitos com dados públicos da CVM, da ANBIMA e da B3.</p>
</header>
{ultimos}
</div>

<section class="h-in h-noticias" id="noticias" aria-labelledby="t-not" hidden>
<div class="h-cab"><h2 id="t-not">Últimas do News Digest</h2><a href="/mercado/">Todas as edições →</a></div>
<div class="nt-janela"><div class="nt-trilho" id="noticias-trilho" data-i18n-skip></div></div>
</section>

<section class="bloco-terminal" aria-labelledby="t-proj">
<div class="h-in">
<div class="h-cab"><h2 id="t-proj">Ferramentas</h2><p>Dados públicos, atualizados sozinhos, com a fórmula de cada número.</p></div>
<div class="cards-num">
<article class="card-num">
<div class="kicker">Crédito privado</div>
<h3><a href="/grafo-credito">Grafo de Crédito</a></h3>
{f'<div class="val">{fmtn(g["series"])}</div><p class="ctx">séries de {fmtn(g["emissores"])} emissores comparadas aos pares</p>' if g else ""}
{g["svg"] if g else ""}
<p class="desc">Quanto cada debênture paga acima da curva de juros, quem controla o emissor e como o spread se compara ao dos pares.</p>
<p class="meta">ANBIMA, SND, CVM e ANEEL{(" · mercado de " + g["data"]) if g and g["data"] else ""}</p>
<p class="acoes"><a href="/grafo-credito">Abrir</a><a href="https://github.com/alissondpoliveira/grafo-credito">Código</a></p>
</article>
<article class="card-num">
<div class="kicker">Qualidade contábil</div>
<h3><a href="/qualidade/">Qualidade dos Lucros</a></h3>
{f'<div class="val">{fmtn(b["acima"])}</div><p class="ctx">de {fmtn(b["empresas"])} companhias acima do limiar do M-Score</p>' if b else ""}
{b["svg"] if b else ""}
<p class="desc">M-Score de Beneish, accrual ratio e Z-Score de Altman nas companhias abertas; sete sinais inspirados no CAMELS nos bancos.</p>
<p class="meta">CVM e IF.data do Banco Central{datas_b}</p>
<p class="acoes"><a href="/qualidade/">Empresas</a><a href="/qualidade/bancos/">Bancos</a></p>
</article>
<article class="card-num">
<div class="kicker">Investimentos</div>
<h3><a href="/calculadora">Calculadora de retornos</a></h3>
{f'<div class="val">R$ {br(m["calc"])}</div><p class="ctx">R$ 10 mil a 100% do CDI nos últimos 5 anos, bruto</p>' if "calc" in m else ""}
<p class="desc">Prefixado, % do CDI, IPCA +, dólar e poupança lado a lado, do histórico desde 1995 à projeção pela curva de juros, com o dólar no funil.</p>
<p class="meta">Banco Central, ANBIMA e Focus · todo dia útil</p>
<p class="acoes"><a href="/calculadora">Abrir</a><a href="https://github.com/alissondpoliveira/grafo-credito/blob/main/site/calculadora.py">Código</a></p>
</article>
<article class="card-num">
<div class="kicker">Macro · linha de estudo</div>
<h3><a href="/regimes">Regimes de juros e inflação</a></h3>
{val_reg}<p class="ctx">{"o regime de hoje, pela LTN de 1 ano e o IPCA" if val_reg else ""}</p>
<p class="desc">O regime de hoje num mapa, o sentimento das ações da B3 e a que classes cada regime foi favorável desde 2005.</p>
<p class="meta">Banco Central, Tesouro Direto e Ibovespa · todo dia útil</p>
<p class="acoes"><a href="/regimes">Abrir</a><a href="https://github.com/alissondpoliveira/grafo-credito/blob/main/site/regimes.py">Código</a></p>
</article>
</div>
</div>
</section>

<div class="h-in">
<section class="h-secao" aria-labelledby="t-escrita">
<h2 id="t-escrita">Escrita</h2>
<div class="cartoes">
<article class="cartao leve">
<h3><a href="/artigos">Financial Syntax</a></h3>
<p>Newsletter de análises de mercado para o investidor que quer o mecanismo, não a manchete. Cada texto cita fonte e data, mostra a memória de cálculo e declara o que o modelo usado não mede.</p>
<p class="acoes"><a href="/artigos">Ler os artigos</a><a href="{SUBSTACK}">Assinar no Substack</a><a href="{NEWSLETTER}">Assinar no LinkedIn</a></p>
</article>
<article class="cartao leve">
<h3><a href="/mercado/">Mercado</a></h3>
<p>Morning Call, Fechamento de Mercado e News Digest, com áudio e as fontes de cada edição, publicados todo dia útil. O Morning Call e o Fechamento também saem como podcast no Substack.</p>
<p class="acoes"><a href="/mercado/">Abrir o Mercado</a><a href="{SUBSTACK}">Ouvir no Substack</a></p>
</article>
</div>
</section>

<section class="h-secao" aria-labelledby="t-metodo">
<h2 id="t-metodo">Como trabalho</h2>
<div class="notas">
<div><h3>O dado é conferido na fonte</h3><p>Cada número vem de base pública com data. Antes de confiar em um índice, confiro a conta no documento original: foi assim que apareceu, no M-Score, uma conta de tributos a recuperar lida como contas a receber, e empresas sem controladas que só publicam demonstração individual.</p></div>
<div><h3>Todo modelo tem um limite escrito</h3><p>As réguas de Beneish vêm de empresas americanas das décadas de 1980 e 1990; por isso o site mostra, ao lado, a posição da empresa no setor brasileiro. Nos bancos, as réguas dos sete sinais são escolhas minhas, sem pesos estimados, e a página diz isso. O spread justo do Grafo não mede o prêmio de liquidez de cada papel.</p></div>
<div><h3>Cada indicador mostra a fórmula</h3><p>Os sites têm um botão de explicação em cada número calculado, com a definição, a fórmula e como ler. O código está aberto, e as atualizações rodam sozinhas, com a data na página.</p></div>
</div>
</section>

<section class="h-secao" aria-labelledby="t-sobre">
<h2 id="t-sobre">Sobre</h2>
<p class="bio">Sou engenheiro de produção pela UFTM, onde o trabalho de conclusão foi em otimização, e trabalho no mercado financeiro desde 2019. Sou planejador financeiro CFP®, aprovado no Level I do CFA. Os projetos deste site são de estudo: uso dados abertos para entender como o crédito é precificado no Brasil e quanto a contabilidade de uma empresa merece confiança, e publico o caminho junto com o resultado.</p>
</section>
</div>
</main>
<script>{JS_HOME}</script>
{rodape()}"""
    pessoa = {"@context": "https://schema.org", "@type": "Person", "name": "Alisson Prata", "url": "https://www.alissonprata.io/",
              "description": "Análises e ferramentas sobre crédito privado, qualidade contábil e mercado brasileiro.",
              "sameAs": ["https://www.linkedin.com/in/alissonpoliveira", "https://github.com/alissondpoliveira", SUBSTACK_PERFIL]}
    desc = "Alisson Prata: ferramentas e análises sobre crédito privado, qualidade contábil e mercado brasileiro, com dados públicos."
    head = (f'<link rel="canonical" href="https://www.alissonprata.io/">'
            f'<meta property="og:type" content="profile"><meta property="og:title" content="Alisson Prata">'
            f'<meta property="og:description" content="{html.escape(desc)}"><meta property="og:url" content="https://www.alissonprata.io/">'
            f'<meta name="twitter:card" content="summary">'
            f'<script type="application/ld+json">{json.dumps(pessoa, ensure_ascii=False)}</script><style>{CSS_ARTIGOS}{CSS_HOME}</style>')
    return pagina("Alisson Prata", desc, corpo, head, caminho="/")


def sem_acento(t: str) -> str:
    return unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode()


SEGMENTOS_NOMES = {
    "transmissao": "Transmissão", "geracao": "Geração", "distribuicao": "Distribuição", "integrada_gt": "Integradas G+T",
    "energia_diversificada": "Holdings de energia", "comercializacao": "Comercialização", "saneamento": "Saneamento",
    "distribuicao_gas": "Distribuição de gás", "rodovias": "Rodovias", "ferrovias": "Ferrovias", "portos": "Portos",
    "aeroportos": "Aeroportos", "mobilidade_urbana": "Mobilidade urbana", "logistica": "Logística", "locacao": "Locação de veículos",
    "saude": "Saúde", "telecom": "Telecomunicações", "varejo": "Varejo", "agro_acucar_etanol": "Agro, açúcar e etanol",
    "oleo_gas": "Óleo, gás e combustíveis", "mineracao_siderurgia": "Mineração e siderurgia", "educacao": "Educação",
    "industria": "Indústria", "financeiro": "Financeiro", "servicos_lazer": "Serviços e lazer",
    "imobiliario_construcao": "Imobiliário e construção", "quimica": "Química", "papel_celulose": "Papel e celulose",
    "alimentos_bebidas": "Alimentos e bebidas", "tecnologia_midia": "Tecnologia e mídia", "servicos_ambientais": "Serviços ambientais",
    "outros_corporativo": "Outros corporativos",
}


PERIODO = {1: "mensal", 3: "trimestral", 6: "semestral", 12: "anual"}


def montar_ponta(snd_c: dict) -> dict:
    """Visão de mesa por série: taxa ANBIMA do dia (compra, venda, indicativa), negócios do SND com taxa
    implícita aproximada, agenda de juros e amortização e características da emissão (SND)."""
    dias = sorted((RAIZ / "dados" / "anbima" / "debentures" / "normalizado").glob("*/*.csv"))
    anbima: dict[str, dict] = {}  # codigo -> {data: linha}
    for arq in dias:
        for l in ler_csv(arq):
            if l["taxa_indicativa"]:
                anbima.setdefault(l["codigo"], {})[l["data_referencia"]] = l
    hoje = dias[-1].stem if dias else ""
    agenda: dict[str, list] = {}
    for l in ler_csv(RAIZ / "dados" / "snd" / "agenda.csv"):
        pg = l["Data do Pagamento"] or l["Data do Evento"]
        if len(pg) == 10:
            iso = pg[6:] + "-" + pg[3:5] + "-" + pg[:2]
            if iso >= hoje:
                ev_nome = "Amortização" if l["Evento"].startswith("Amortiza") else l["Evento"]
                agenda.setdefault(l["Ativo"], []).append([iso, ev_nome, l["Taxa/Percentual"].replace(".", "").replace(",", ".")])
    negocios: dict[str, list] = {}
    for l in ler_csv(RAIZ / "dados" / "snd" / "negocios.csv"):
        negocios.setdefault(l["codigo"], []).append(l)

    def num(v):
        try:
            return float(str(v).replace(",", ".")) if v not in ("", None, "-") else None
        except ValueError:
            return None

    def dmy(v):
        return v[6:] + "-" + v[3:5] + "-" + v[:2] if v and len(v) == 10 and v[2] == "/" else ""

    out = {}
    for cod, c in snd_c.items():
        hist = anbima.get(cod, {})
        ult = hist[max(hist)] if hist else None
        tipo = ult["indexador_tipo"] if ult else ""
        tx_em = num(ult["taxa_emissao"]) if ult else num(c.get("Juros Criterio Novo - Taxa"))
        dmod = num(ult["duration_anos"]) if ult else None
        # taxa implícita do negócio: âncora na ANBIMA do mesmo dia quando houver; senão na taxa de emissão (PU par)
        negs = []
        for n in sorted(negocios.get(cod, []), key=lambda x: x["data"])[-8:][::-1]:
            pct, tx = num(n["pct_pu_curva"]), None
            if pct and dmod and tipo in ("IPCA_MAIS", "DI_MAIS", "PREFIXADO"):
                a = hist.get(n["data"])
                if a and num(a["pct_pu_par"]):
                    tx = num(a["taxa_indicativa"]) - (pct / num(a["pct_pu_par"]) - 1) / dmod * 100
                elif tx_em is not None:
                    tx = tx_em - (pct / 100 - 1) / dmod * 100
            negs.append([n["data"], int(n["quantidade"]), int(n["negocios"]), num(n["pu_medio"]), pct, None if tx is None else round(tx, 4)])
        corte = (date.fromisoformat(hoje) - timedelta(days=180)).isoformat() if hoje else ""
        ult180 = [n for n in negocios.get(cod, []) if n["data"] >= corte]
        ev = sorted(agenda.get(cod, []))
        amort = [e for e in ev if e[1].startswith("Amortiza")]
        cada = num(c.get("Juros Criterio Novo - Cada"))
        un = c.get("Juros Criterio Novo - Unidade", "")
        per = (PERIODO.get(int(cada), f"a cada {int(cada)} meses") if un == "MES" else f"a cada {int(cada)} {un.lower()}") if cada else ""
        qtd_em, vne = num(c.get("Quantidade Emitida")), num(c.get("Valor Nominal na Emissao"))
        qtd_mer = num(c.get("Quantidade em Mercado"))
        out[cod] = {
            "data": max(hist) if hist else "", "tipo": tipo, "texto_emissao": ult["indexador_texto"] if ult else "",
            "tx_em": tx_em, "compra": num(ult["taxa_compra"]) if ult else None, "venda": num(ult["taxa_venda"]) if ult else None,
            "ind": num(ult["taxa_indicativa"]) if ult else None, "int_min": num(ult["intervalo_min"]) if ult else None,
            "int_max": num(ult["intervalo_max"]) if ult else None, "pct_par": num(ult["pct_pu_par"]) if ult else None,
            "dur": dmod, "ntnb": ult["ntnb_referencia"] if ult else "",
            "emissao": c.get("Emissao", "").lstrip("0"), "serie": c.get("Serie", ""), "dt_emissao": dmy(c.get("Data de Emissao", "")),
            "inicio_rent": dmy(c.get("Data do Inicio da Rentabilidade", "")), "venc": dmy(c.get("Data de Vencimento", "")),
            "juros_per": per, "carencia_juros": dmy(c.get("Juros Criterio Novo - Carencia", "")),
            "prox_juros": next((e[0] for e in ev if e[1] == "Juros"), ""),
            "amort": [[e[0], num(e[2])] for e in amort][:1], "n_amort": len(amort),
            "volume_emitido": qtd_em * vne if qtd_em and vne else None, "qtd_mercado": qtd_mer, "vne": vne,
            "vna": num(c.get("Valor Nominal Atual")), "incentivada": c.get("Deb. Incent. (Lei 12.431)", ""),
            "resgate": c.get("Resgate Antecipado", ""), "fiduciario": c.get("Agente Fiduciario", ""),
            "coordenador": c.get("Coordenador Lider", ""),
            "negocios": negs, "dias180": len({n["data"] for n in ult180}),
            "vol180": sum(int(n["quantidade"]) * (num(n["pu_medio"]) or 0) for n in ult180),
            "agenda": ev[:10],
        }
    return out


def ler_csv(p: Path) -> list[dict]:
    return list(csv.DictReader(p.open(encoding="utf-8"))) if p.exists() else []


CATEGORIA_DOC = {"fato_relevante": "oficial", "comunicado": "oficial", "aviso_debenturistas": "oficial",
                 "escritura": "escritura", "noticia": "noticia", "analise": "analise"}


def montar_grafo(series: list[dict], universo: dict, desvios: dict, clausulas: dict, documentos: dict, jev: dict) -> dict:
    revisao = {}
    for r in ler_csv(RAIZ / "dados" / "referencia" / "revisao_escrituras.csv"):
        revisao.setdefault(r["codigo"], []).append(r)
    controladores = {}
    for c in ler_csv(CONTROLADORES):
        controladores.setdefault(c["cnpj_companhia"], []).append(c)

    nos, links, vistos, pendentes_escritura = [], [], set(), []

    def no(i, **kw):
        if i not in vistos:
            vistos.add(i)
            nos.append({"id": i, **kw})

    for s in series:
        u = universo[s["codigo"]]
        seg = u.get("segmento", "transmissao")
        g = f"{seg}|{u['grupo_risco']}"
        em_id = "e:" + u["cnpj"]
        if em_id not in vistos:
            # documentos do emissor (até 4 mais recentes por categoria) entram como nós filhos
            por_cat: dict[str, int] = {}
            for i, d in enumerate(documentos.get(u["cnpj"], [])):
                cat = CATEGORIA_DOC[d["tipo"]]
                if por_cat.get(cat, 0) >= 4:
                    continue
                por_cat[cat] = por_cat.get(cat, 0) + 1
                d_id = f"d:{u['cnpj']}:{i}"
                cl = jev.get(f"{u['cnpj']}|{d['tipo']}|{d.get('data', '')}|{d['titulo'][:60]}", {})
                no(d_id, tipo="doc", categoria=cat, subtipo=d["tipo"], rotulo=d["titulo"][:90], data=d.get("data", ""),
                   fonte=d.get("fonte", ""), url=d.get("url", ""), grupo=g, segmento=seg,
                   evento=cl.get("evento"), impacto=cl.get("impacto"), confianca=cl.get("evento_confianca"), status_jev=cl.get("status"))
                links.append({"source": em_id, "target": d_id, "tipo": "doc"})
        no(em_id, tipo="emissor", rotulo=u["emissor_atual_snd"].title(), grupo=g, segmento=seg, cnpj=u["cnpj"],
           detalhe=f"CNPJ {u['cnpj']}" + (f" · nome ANBIMA: {u['emissor_anbima'].title()}" if u["emissor_anbima"] != u["emissor_atual_snd"] else ""))
        d = desvios.get(s["codigo"], {})
        no("s:" + s["codigo"], tipo="serie", rotulo=s["codigo"], grupo=g, segmento=seg,
           spread=d.get("spread"), justo=d.get("justo"), desvio=d.get("desvio"), dp=d.get("dp"), classe=d.get("classe"),
           justo_pares=d.get("justo_pares"), ajuste=d.get("ajuste"), pares=d.get("pares"), justo_reg=d.get("justo_reg"),
           faixa=d.get("faixa"), motivo_faixa=d.get("motivo_faixa"), isenta=s.get("incentivada", ""),
           status=s["status"])
        links.append({"source": em_id, "target": "s:" + s["codigo"], "tipo": "emitiu"})

        if u["fonte_grupo"] == "CVM FRE":
            for c in controladores.get(u["cnpj"], []):
                c_id = "c:" + (c["cnpj_controlador"] or c["controlador"])
                no(c_id, tipo="controlador", rotulo=c["controlador"], grupo=g, segmento=seg, detalhe="controlador declarado na CVM")
                alvo = em_id
                if c["socio_de"]:
                    alvo = "c:" + (c["cnpj_socio_de"] or c["socio_de"])
                    no(alvo, tipo="controlador", rotulo=c["socio_de"], grupo=g, segmento=seg, detalhe="controlador declarado na CVM")
                links.append({"source": c_id, "target": alvo, "tipo": "controla"})
        elif u["fonte_grupo"] == "escritura":
            pendentes_escritura.append((s, u, em_id, g))
        elif u["fonte_grupo"] == "inferido":
            g_id = "g:" + g
            no(g_id, tipo="grupo", rotulo=u["grupo_risco"], grupo=g, segmento=seg, detalhe="grupo inferido, a confirmar na escritura")
            links.append({"source": g_id, "target": em_id, "tipo": "inferido"})

        # ligações de risco lidas nas escrituras (status 'a revisar' até revisão humana)
        cl = clausulas.get(s["codigo"])
        if cl and cl.get("fiadora"):
            alvo_nome = sem_acento(cl["fiadora"]).upper()[:18]
            existente = next((n for n in nos if n["tipo"] in ("controlador", "emissor") and sem_acento(n["rotulo"]).upper().startswith(alvo_nome)), None)
            f_id = existente["id"] if existente else "f:" + cl["fiadora"].upper()
            if not existente:
                no(f_id, tipo="garantidor", rotulo=cl["fiadora"], grupo=g, segmento=seg, detalhe="fiadora citada na escritura (a revisar)")
            links.append({"source": f_id, "target": "s:" + s["codigo"], "tipo": "garante"})
        if cl and cl.get("cross_default") == "S" and any(x in cl.get("cross_default_abrange", "") for x in ("Controladora", "Fiadora", "Acionista")):
            for c in controladores.get(u["cnpj"], []):
                if not c["socio_de"]:
                    links.append({"source": "c:" + (c["cnpj_controlador"] or c["controlador"]), "target": "s:" + s["codigo"], "tipo": "cross"})

    # partes citadas nas escrituras: reaproveita o nó do controlador da CVM quando é a mesma empresa
    chave = lambda t: re.sub(r"[^A-Z]", "", sem_acento(t).upper().replace("IEB-", "").replace(" S/A", "").replace(" S.A.", ""))[:22]
    for s, u, em_id, g in pendentes_escritura:
        seg = u.get("segmento", "transmissao")
        for r in revisao.get(s["codigo"], []):
            existente = next((n for n in nos if n["tipo"] == "controlador" and chave(n["rotulo"]) == chave(r["parte"])), None)
            p_id = existente["id"] if existente else "c:" + sem_acento(r["parte"]).upper()
            if not existente:
                no(p_id, tipo="controlador" if "acionista" in r["papel"] or "interveniente" in r["papel"] else "garantidor",
                   rotulo=r["parte"].title(), grupo=g, segmento=seg, detalhe=f'{r["papel"]} na escritura (a revisar)')
            links.append({"source": p_id, "target": em_id, "tipo": "escritura"})
            if "fiador" in r["papel"] or "garantidor" in r["papel"]:
                links.append({"source": p_id, "target": "s:" + s["codigo"], "tipo": "garante"})

    for n in [n for n in nos if n["tipo"] == "grupo"]:
        for c in [c for c in nos if c["tipo"] == "controlador" and c["grupo"] == n["grupo"]]:
            links.append({"source": n["id"], "target": c["id"], "tipo": "inferido"})
    unicos = {(l["source"], l["target"], l["tipo"]): l for l in links}
    return {"nodes": nos, "links": list(unicos.values())}


JS = r"""
const D = window.DADOS;
// versão em inglês (site/public/en): datas no formato de lá; TD troca valores dos dados (window.TRD, ver i18n.py)
const EN = document.documentElement.lang === 'en', TD = v => (window.TRD && window.TRD[v]) || v;
const MESES_EN = ['','Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
let DET = null, _det = null;
const carregarDetalhe = () => _det || (_det = fetch('/grafo-credito/detalhe.json', {cache:'no-cache'}).then(r => r.json()).then(x => (DET = x)));
const fmt = (v, c=2) => v==null||isNaN(v) ? '–' : Number(v).toLocaleString('pt-BR',{minimumFractionDigits:c,maximumFractionDigits:c}).replace('-', '−');
const sinal = (v, c=0) => v==null||isNaN(v) ? '–' : (v>0?'+':'')+fmt(v,c);
// ---------- glossário: teoria por trás de cada indicador (botão "i") ----------
const GLOSS = {
  taxa: {fx:['P = \\sum_t \\frac{F_t}{(1+y)^{du_t/252}}','\\text{DI+:}\\quad \\text{fator} = (1+\\text{CDI})\\,(1+s)'], fn:'y = taxa real ao ano (IPCA+); s = spread sobre o CDI (DI+); du = dias úteis até cada fluxo F.', t:'Taxa indicativa ANBIMA', d:'Taxa que a ANBIMA divulga todo dia útil como referência de preço justo de cada debênture, a partir das taxas informadas por instituições do mercado, com filtros de consistência. Não é necessariamente um negócio fechado.', f:'IPCA+: taxa real ao ano, base 252 dias úteis. DI+: spread ao ano sobre o CDI, em composição (1 + CDI) × (1 + spread).', l:'Taxa maior significa preço menor. É a base de todos os cálculos de spread e de choque do site.'},
  compra_venda: {t:'Taxas de compra e de venda ANBIMA', d:'Médias das taxas de compra e de venda informadas pelas instituições à ANBIMA no dia.', l:'A distância entre as duas é uma medida do custo de entrar e sair do papel. Distância grande sugere pouca liquidez ou divergência entre as casas.'},
  ultimo_negocio: {fx:['y_{\\text{neg}} \\approx y_{\\text{ANBIMA}} - \\frac{\\%PU_{\\text{neg}} \\,/\\, \\%PU_{\\text{ANBIMA}} - 1}{D_{\\text{mod}}}'], fn:'Sem ANBIMA no dia, a âncora é a taxa de emissão (%PU = 100).', t:'Último negócio e taxa implícita', d:'Negócio registrado no SND (debentures.com.br): data, número de negócios, quantidade e PU médio. O SND não publica a taxa negociada, então a taxa mostrada é uma estimativa.', f:'taxa ≈ taxa ANBIMA do dia − (% do PU par do negócio ÷ % do PU par ANBIMA − 1) ÷ duration modificada. Sem ANBIMA no dia, a âncora é a taxa de emissão.', l:'Inferência de primeira ordem. Negócios pequenos podem sair longe da indicativa.'},
  pu: {fx:['PU = \\sum_t \\frac{F_t}{(1+y)^{du_t/252}}'], fn:'F = juros e amortizações futuros por título; inclui os juros já acumulados.', t:'PU (preço unitário)', d:'Valor presente, por título, do fluxo remanescente de juros e amortizações, descontado à taxa indicativa. Inclui os juros acumulados desde o último pagamento (PU cheio).', f:'PU = Σ fluxo(t) ÷ (1 + taxa)^(dias úteis ÷ 252)'},
  pct_par: {fx:['\\%\\,PU_{\\text{par}} = \\frac{PU_{\\text{mercado}}}{PU_{\\text{taxa de emissão}}} \\times 100'], t:'% do PU par', d:'PU de mercado dividido pelo PU calculado à taxa de emissão (valor do papel na curva).', l:'Acima de 100%, o mercado pede taxa menor que a de emissão (o crédito melhorou ou os juros caíram). Abaixo de 100%, pede taxa maior.'},
  dmod: {fx:['D_{\\text{mod}} = \\frac{D_{\\text{mac}}}{1+y}','\\frac{\\Delta P}{P} \\approx -\\,D_{\\text{mod}}\\,\\Delta y'], fn:'Δy em decimal: 100 bps = 0,01.', t:'Duration modificada', d:'Sensibilidade do preço a uma mudança na taxa.', f:'Dmod = duration de Macaulay ÷ (1 + taxa). Variação do preço ≈ − Dmod × Δtaxa.', l:'5,93 significa que o preço cai cerca de 5,93% se a taxa subir 100 bps (e sobe parecido se cair). Vale bem para choques pequenos; nos grandes, entra a convexidade.'},
  dmac: {fx:['D_{\\text{mac}} = \\frac{1}{P}\\sum_t t \\cdot \\frac{F_t}{(1+y)^{t}}'], fn:'t em anos (dias úteis ÷ 252).', t:'Duration de Macaulay', d:'Prazo médio dos fluxos de pagamento, ponderado pelo valor presente de cada um. Medida em anos.', f:'Dmac = Σ t × VP(fluxo t) ÷ PU', l:'Num título bullet sem cupom é igual ao prazo. Amortizações e juros intermediários puxam a duration para baixo do vencimento.'},
  convexidade: {fx:['C = \\frac{P(y+h) + P(y-h) - 2P(y)}{h^2\\,P(y)}','\\frac{\\Delta P}{P} \\approx -\\,D_{\\text{mod}}\\,\\Delta y + \\tfrac{1}{2}\\,C\\,(\\Delta y)^2'], fn:'Calculada numericamente com h = 1 bp.', t:'Convexidade', d:'Curvatura da relação entre preço e taxa. Corrige o erro que a duration comete por tratar essa relação como reta.', f:'C = [P(y + h) + P(y − h) − 2P] ÷ (h² × P), calculada numericamente com h = 1 bp. Variação ≈ − Dmod × Δ + ½ × C × Δ².', l:'É positiva em títulos sem opção: quando a taxa sobe o preço cai menos que a reta, quando a taxa cai o preço sobe mais. Cresce com o quadrado do prazo.'},
  reprec: {fx:['\\frac{\\Delta P}{P} = \\frac{\\sum_t F_t\\,/\\,(1+y+\\Delta y)^{t}}{\\sum_t F_t\\,/\\,(1+y)^{t}} - 1'], fn:'DI+: fluxo projetado pela curva prefixada ANBIMA e descontado a (1 + DI) × (1 + s + Δs).', t:'Reprecificação completa', d:'Desconta de novo cada fluxo remanescente com a taxa indicativa mais o choque e compara com o PU de hoje. É o número exato dentro do modelo, sem aproximação de Taylor.', f:'Variação = Σ fluxo ÷ (1 + y + Δ)^t ÷ Σ fluxo ÷ (1 + y)^t − 1. DI+: fluxo projetado pela curva prefixada ANBIMA e descontado a (1 + DI) × (1 + spread + Δ).', l:'O PU após o choque é o PU de hoje × (1 + variação).'},
  so_dur: {fx:['\\frac{\\Delta P}{P} \\approx -\\,D_{\\text{mod}}\\,\\Delta y'], t:'Aproximação só pela duration', d:'Aproximação de primeira ordem: usa só a inclinação da curva preço × taxa no ponto de hoje.', f:'Variação ≈ − Dmod × Δ', l:'Exagera a queda numa abertura e subestima a alta num fechamento. O erro cresce com o tamanho do choque.'},
  aprox: {fx:['\\frac{\\Delta P}{P} \\approx -\\,D_{\\text{mod}}\\,\\Delta y + \\tfrac{1}{2}\\,C\\,(\\Delta y)^2'], t:'Duration + convexidade', d:'Aproximação de segunda ordem (série de Taylor) da variação do preço.', f:'Variação ≈ − Dmod × Δ + ½ × C × Δ²', l:'A diferença para a reprecificação completa mostra o que ainda falta (termos de ordem maior).'},
  z: {fx:['PU = \\sum_t \\frac{F_t}{\\left(1 + r_{\\text{IPCA}}(t) + Z\\right)^{t}}'], fn:'r_IPCA(t) = taxa zero-cupom real da ETTJ ANBIMA no prazo t.', t:'Z-spread de mercado', d:'Prêmio constante que, somado a cada vértice da curva zero-cupom real (ETTJ IPCA da ANBIMA), faz o valor presente do fluxo igualar o PU de mercado.', f:'PU = Σ fluxo(t) ÷ (1 + r_IPCA(t) + Z)^t', l:'Mede o prêmio de crédito e de liquidez sobre o título público ao longo da curva inteira, e não só num vértice. É o spread que a carteira de fato carrega.'},
  spread_comp: {fx:['i = (1+y_{\\text{real}})(1+\\pi) - 1','i_{\\text{bruta}} = \\frac{i}{1 - 0{,}15}','y_{\\text{bruta}} = \\frac{1 + i_{\\text{bruta}}}{1+\\pi} - 1'], fn:'π = inflação implícita no prazo da duration; com y bruta, recalcula-se o Z-spread.', t:'Spread comparável (gross-up de 15%)', d:'Z-spread ajustado para pôr debêntures incentivadas (isentas de IR para pessoa física) na mesma base das tributadas. Sem ajuste, a isenta parece mais barata do que é.', f:'nominal = (1 + taxa real) × (1 + inflação implícita) − 1; nominal bruta = nominal ÷ (1 − 15%); volta para taxa real e recalcula o Z.', l:'Para as isentas, inclui o valor da isenção e não é carrego. Para comparar carrego, use o Z de mercado.'},
  spread_ntnb: {fx:['s = y_{\\text{debênture}} - y_{\\text{NTN-B ref.}}'], t:'Spread sobre a NTN-B de referência', d:'Diferença simples entre a taxa indicativa da debênture e a taxa da NTN-B que a ANBIMA indica como referência (vencimento próximo da duration).', l:'É a leitura usada na mesa. O Z-spread é mais preciso porque usa a curva inteira.'},
  spread_di: {fx:['\\text{fator} = (1+\\text{CDI})^{du/252}\\,(1+s)^{du/252}'], t:'Spread sobre o CDI', d:'Para debêntures DI+, a própria taxa indicativa ANBIMA: o prêmio ao ano acima do CDI.', f:'Fator = (1 + CDI) × (1 + spread), em base 252.', l:'O risco de juros é pequeno (o CDI acompanha a Selic); o preço reage quase só ao spread.'},
  spread_tab: {t:'Spread', d:'IPCA+: spread comparável (Z-spread com gross-up de 15% nas isentas; nas tributadas, o próprio Z-spread de mercado). DI+: spread sobre o CDI, sem gross-up (todas as DI+ do universo são tributadas).', l:'Não compare diretamente uma linha IPCA+ com uma DI+: as bases são diferentes.'},
  justo_pares: {fx:['\\text{justo} = \\operatorname{mediana}\\{\\,s_1, s_2, \\dots, s_k\\,\\},\\quad k \\le 8'], fn:'Pares escolhidos por distância ponderada: estrutura 3, fase 3, patrocinador 2, garantia, isenção, duration, folga da concessão e alavancagem 1, tamanho 0,5.', t:'Spread justo pelos pares', d:'Mediana do spread das séries mais comparáveis de outros emissores: até 8 pares, no máximo 2 por emissor, obrigatoriamente no mesmo segmento, na mesma classe (IPCA+ ou DI+) e na mesma faixa (principal ou high yield).', f:'Proximidade ponderada por estrutura (project finance ou corporativa), fase do ativo, patrocinador, garantia, isenção, duration, folga até o fim da concessão, tamanho e alavancagem. Base: spread comparável, com gross-up de 15% nas séries isentas e sem ajuste nas tributadas; DI+ sem gross-up.', l:'É o spread que o perfil do papel sugere, segundo o mercado de hoje.'},
  ajuste: {fx:['a(t) = a_0 \\cdot 2^{-\\,\\text{dias}/60}'], fn:'a₀ = +25 (crédito negativo), +8 (outro negativo), −5 (avanço operacional); janela de 180 dias; teto de ±40 bps por emissor.', t:'Ajuste por eventos', d:'Bps somados ao justo dos pares quando o emissor tem evento recente classificado pelo JEV com confiança de pelo menos 0,8.', f:'Crédito negativo +25 bps, outro impacto negativo +8, avanço operacional −5; meia-vida de 60 dias, janela de 180; tetos por tipo e de ±40 bps por emissor.', l:'Valores provisórios e conservadores, a recalibrar por estudo de evento.'},
  desvio: {fx:['d = s - \\left(\\text{justo}_{\\text{pares}} + a\\right)'], t:'Desvio em relação aos pares', d:'Spread observado menos o spread justo (mediana dos pares mais o ajuste por eventos). Base: spread comparável, com gross-up de 15% nas séries isentas e sem ajuste nas tributadas; DI+ sem gross-up.', l:'Positivo: o spread da série está acima do justo estimado pelos pares; negativo, abaixo. A diferença pode vir de risco que os pares não capturam, de liquidez ou de erro do modelo. É uma medida descritiva, não recomendação.'},
  desvio_dp: {fx:['z = \\frac{d}{\\sigma_{\\text{resíduos}}}'], fn:'|z| ≥ 1,5: fora da faixa dos pares.', t:'Desvio em desvios-padrão', d:'Desvio em bps dividido pelo desvio-padrão dos resíduos do modelo.', l:'Permite comparar segmentos com dispersões diferentes. Acima de 1,5 dp em módulo, a série está fora da faixa dos pares.'},
  mediana: {t:'Mediana do segmento e percentil', d:'Mediana do spread das séries do mesmo segmento e da mesma classe. O percentil diz quantas séries do segmento têm spread menor ou igual ao desta. Base: spread comparável, com gross-up de 15% nas séries isentas e sem ajuste nas tributadas; DI+ sem gross-up.', l:'Percentil 90: só 10% do segmento tem spread maior.'},
  justo_reg: {fx:['s_i = \\beta_0 + \\beta_1 D_i + \\beta_2\\,\\text{garantia}_i + \\beta_3\\,\\text{CVM}_i + \\beta_4 \\ln(\\text{tamanho}_i) + \\beta_5\\,\\sigma^{\\text{ANBIMA}}_i + \\gamma_{\\text{seg}} + \\varepsilon_i'], fn:'Mínimos quadrados com erros padrão robustos (HC1); justo = valor ajustado, desvio = resíduo ε.', t:'Spread justo pela regressão', d:'Segunda leitura do valor relativo: regressão cross-section do spread comparável das séries IPCA+ em duration, garantia real, controle declarado na CVM, tamanho da emissão e dispersão das contribuições ANBIMA, com efeitos de segmento.', f:'Mínimos quadrados com erros padrão robustos (HC1). O justo é o valor ajustado; o desvio é o resíduo. Base: spread comparável, com gross-up de 15% nas séries isentas e sem ajuste nas tributadas; DI+ sem gross-up.', l:'Especificação provisória. Quando discorda muito dos pares, vale olhar o porquê.'},
  be12: {fx:['\\text{BE}_{12m} \\approx \\frac{s}{D_{\\text{mod}}}'], fn:'s = spread de mercado (Z para IPCA+, spread sobre o CDI para DI+).', t:'Break-even de abertura em 12 meses', d:'Quanto o spread pode abrir em um ano até consumir o carrego do próprio spread.', f:'Break-even ≈ spread de mercado ÷ duration modificada', l:'Abertura maior que isso em 12 meses deixa o papel atrás do título público (IPCA+) ou do CDI (DI+). Aproximação: ignora o encurtamento da duration ao longo do ano.'},
  liquidez: {t:'Liquidez em 180 dias', d:'Número de dias com negócio registrado no SND nos últimos 180 dias corridos e volume financeiro (quantidade × PU médio).', l:'Poucos dias com negócio indicam que a taxa indicativa depende mais das contribuições do que de negócios.'},
  hy: {t:'Faixa high yield', d:'Séries IPCA+ com Z de mercado de pelo menos 300 bps, DI+ com spread de pelo menos 300 bps sobre o CDI, ou de emissor com evento de crédito negativo nos últimos 12 meses.', l:'Ficam fora da regressão e só se comparam com outras high yield, para não distorcer os pares da faixa principal.'},
  var_hist: {fx:['\\Delta s = s_{\\text{hoje}} - s_{\\text{1º dia}}'], t:'Variação histórica', d:'Diferença entre o spread de hoje e o do primeiro dia do histórico coletado (desde 24/09/2026). Base: spread comparável, com gross-up de 15% nas séries isentas e sem ajuste nas tributadas; DI+ sem gross-up.', l:'Ganha significado com o tempo de coleta.'},
  choque100: {fx:['\\frac{\\Delta P}{P}\\Big|_{\\Delta y \\,=\\, +100\\ \\text{bps}}'], fn:'Pela reprecificação completa do fluxo.', t:'Choque de +100 bps', d:'Variação do PU se a taxa subir 100 bps, pela reprecificação completa do fluxo.', l:'Próximo de − duration modificada %, um pouco menor em módulo por causa da convexidade.'},
  dl_ebitda: {fx:['\\frac{\\text{Dívida bruta} - \\text{Caixa}}{\\text{EBITDA}}'], t:'Dívida líquida ÷ EBITDA', d:'Dívida bruta menos caixa, dividida pelo EBITDA do último exercício (DFP na CVM).', l:'Quantos anos de geração operacional pagariam a dívida líquida. Escrituras costumam fixar um teto para esse indicador (covenant).'},
  cobertura: {fx:['\\frac{\\text{EBITDA}}{\\text{Despesa financeira}}'], t:'EBITDA ÷ despesa financeira', d:'Quantas vezes a geração operacional do ano cobre a despesa financeira.', l:'Abaixo de 1x, o EBITDA não paga os juros do período.'},
  volume: {fx:['Q_{\\text{emitida}} \\times VN_{\\text{emissão}}'], t:'Volume emitido', d:'Quantidade emitida × valor nominal na emissão, pelo SND.'},
  saldo: {fx:['Q_{\\text{em mercado}} \\times PU_{\\text{ANBIMA}}'], t:'Saldo em mercado', d:'Quantidade em mercado × PU ANBIMA de hoje. Aproximação do valor de mercado da série em circulação.'},
  lei12431: {t:'Debênture incentivada (Lei 12.431)', d:'Debênture de projeto de infraestrutura considerado prioritário. O rendimento é isento de IR para pessoa física.', l:'Por isso paga taxa menor que uma tributada de mesmo risco; o site corrige isso com o gross-up de 15% no spread comparável.'},
  garantia: {t:'Espécie da garantia', d:'Garantia registrada no SND: real (bens dados em garantia), flutuante, quirografária (sem garantia específica, concorre com os credores comuns) ou subordinada.', l:'Em caso de recuperação, a espécie define a ordem de recebimento.'},
  grupo: {t:'Grupo de risco', d:'Empresas sob o mesmo controlador final. Fontes: controle declarado no Formulário de Referência da CVM, partes citadas na escritura (acionista, fiadora, interveniente) ou regra inferida, a confirmar.', l:'Eventos de um emissor podem afetar o crédito de todo o grupo.'},
  jev: {t:'Classificação de eventos (JEV)', d:'O modelo System One da TypeSafe lê o título de cada documento e devolve o tipo de evento, o impacto para o credor e a confiança.', l:'Só classificações com confiança de pelo menos 0,8 são usadas no ajuste e exibidas como automáticas; o resto fica "a revisar".'},
  ltv: {fx:['\\text{LTV} = \\frac{\\text{Saldo da dívida}}{\\text{Valor da garantia}}'], t:'LTV (loan-to-value)', d:'Saldo da dívida dividido pelo valor da garantia, informado pela securitizadora no Informe Mensal.', l:'Quanto menor, maior a folga da garantia sobre a dívida.'},
  cruzamento: {fx:['\\Delta P_{\\text{total}} = \\Delta P_{\\text{curva}} + \\Delta P_{\\text{spread}} + \\Delta P_{\\text{cruz.}}','\\Delta P_{\\text{cruz.}} \\approx C\\,\\Delta c\\,\\Delta s'], fn:'Δc = choque na curva, Δs = choque no spread, C = convexidade, em decimal.', t:'Cruzamento curva × spread', d:'Parte da variação do preço que não aparece quando os choques são simulados um de cada vez. O preço responde à soma dos choques na taxa, e a curvatura (convexidade) faz o efeito conjunto diferir da soma dos efeitos isolados.', l:'Choques no mesmo sentido (os dois abrindo) deixam o cruzamento positivo e amortecem a queda; em sentidos opostos, ele é negativo. Costuma ser pequeno perto dos efeitos isolados.'},
  choque_curva: {fx:['y_{\\text{novo}} = y + \\Delta c + \\Delta s'], t:'Choque na curva de juros', d:'Deslocamento paralelo da curva de juros base. Nas debêntures IPCA+, a curva de juros reais (NTN-B, ETTJ IPCA da ANBIMA). O spread de crédito fica parado, e a taxa do papel muda pelo mesmo número de bps.', l:'Curva fechando (negativo) sobe o preço; abrindo, derruba. No DI+, o CDI corrige os juros e o desconto juntos e um deslocamento paralelo da curva de DI quase não muda o preço; por isso o controle fica desativado.'},
  inad: {fx:['\\frac{\\text{Créditos inadimplentes}}{\\text{Créditos vinculados}}'], t:'Inadimplência dos créditos', d:'Créditos vinculados inadimplentes divididos pelo total de créditos vinculados ao certificado.', l:'Mede a qualidade do lastro, não do certificado: subordinação e garantias absorvem parte da perda.'},
};
// fórmulas tipografadas com KaTeX (cdnjs), carregado na primeira explicação aberta; sem ele, fica o texto
let _katex = null;
function carregarKatex(){
  if (_katex) return _katex;
  _katex = new Promise(res => {
    const l = document.createElement('link'); l.rel = 'stylesheet'; l.href = 'https://cdnjs.cloudflare.com/ajax/libs/KaTeX/0.16.9/katex.min.css'; document.head.appendChild(l);
    const sc = document.createElement('script'); sc.src = 'https://cdnjs.cloudflare.com/ajax/libs/KaTeX/0.16.9/katex.min.js';
    sc.onload = () => res(true); sc.onerror = () => res(false); document.head.appendChild(sc);
  });
  _katex.then(ok => { if (ok && window._montarGlossario) window._montarGlossario(); });
  return _katex;
}
const formulaHtml = g => {
  if (g.fx && window.katex) return '<div class="eqs">' + g.fx.map(x => katex.renderToString(x, {displayMode:true, throwOnError:false})).join('') + (g.fn ? '<p class="eq-nota">'+g.fn+'</p>' : '') + '</div>';
  return g.f ? '<p class="formula">'+g.f+'</p>' : '';
};
const infoBtn = k => GLOSS[k] ? '<button type="button" class="info" data-info="'+k+'" aria-label="O que é: '+GLOSS[k].t+'">i</button>' : '';
(function(){
  const pop = document.createElement('div'); pop.className = 'info-pop'; pop.setAttribute('role','tooltip'); pop.id = 'infoPop'; document.body.appendChild(pop);
  let fixo = null, atual = null;
  function abrir(b){
    const g = GLOSS[b.dataset.info]; if (!g) return;
    pop.innerHTML = '<b>'+g.t+'</b><p>'+g.d+'</p>'+formulaHtml(g)+(g.l?'<p><span class="fraco">Como ler:</span> '+g.l+'</p>':'');
    if (g.fx && !window.katex) carregarKatex().then(ok => { if (ok && pop.style.display==='block' && atual===b) abrir(b); });
    atual = b;
    pop.style.display = 'block'; b.setAttribute('aria-describedby','infoPop');
    const r = b.getBoundingClientRect(), w = Math.min(340, innerWidth-16), h = pop.offsetHeight;
    pop.style.width = w+'px'; pop.style.left = Math.max(8, Math.min(r.left + r.width/2 - w/2, innerWidth - w - 8))+'px';
    const hh = pop.offsetHeight, embaixo = r.bottom + 8, emcima = r.top - 8 - hh;
    // abaixo do botão se couber; senão acima; senão encosta na borda e rola por dentro
    pop.style.top = (embaixo + hh <= innerHeight - 8 ? embaixo : emcima >= 8 ? emcima : Math.max(8, innerHeight - hh - 8))+'px';
  }
  function fechar(){ pop.style.display = 'none'; fixo = null; }
  document.addEventListener('mouseover', e => { const b = e.target.closest('.info'); if (b && !fixo) abrir(b); });
  document.addEventListener('mouseout', e => { const b = e.target.closest('.info'); if (b && !fixo && !b.contains(e.relatedTarget)) fechar(); });
  document.addEventListener('focusin', e => { const b = e.target.closest('.info'); if (b) abrir(b); });
  document.addEventListener('focusout', e => { if (e.target.closest('.info') && !fixo) fechar(); });
  // clique ou toque fixa a explicação (no celular não há hover); não dispara ordenação de tabela nem abertura de ficha
  document.addEventListener('click', e => { const b = e.target.closest('.info');
    if (b) { e.preventDefault(); e.stopPropagation(); if (fixo===b) fechar(); else { abrir(b); fixo = b; } return; }
    if (fixo && !e.target.closest('.info-pop')) fechar(); }, true);
  document.addEventListener('keydown', e => { if (e.key==='Escape' && pop.style.display==='block') { fechar(); e.stopPropagation(); } }, true);
  addEventListener('scroll', () => { if (!fixo) fechar(); }, true);
  document.getElementById('gaveta').addEventListener('transitionend', () => { if (fixo) abrir(fixo); });
  document.querySelectorAll('.info[data-info]').forEach(b => { const g = GLOSS[b.dataset.info]; if (g) b.setAttribute('aria-label', 'O que é: '+g.t); });
  // glossário completo na aba Método
  const gl = document.getElementById('glossario');
  const montarGlossario = () => { if (gl) gl.innerHTML = Object.values(GLOSS).sort((a,b) => a.t.localeCompare(b.t,'pt')).map(g => '<div><dt>'+g.t+'</dt><dd>'+g.d+formulaHtml(g)+(g.l?'<span class="fraco">Como ler: '+g.l+'</span>':'')+'</dd></div>').join(''); };
  window._montarGlossario = montarGlossario; montarGlossario();
  // na aba Método o glossário também ganha as fórmulas tipografadas (refeito quando o KaTeX termina de carregar)
  window.addEventListener('hashchange', () => { if (location.hash==='#metodo') carregarKatex(); });
  if (location.hash==='#metodo') carregarKatex();
  document.querySelectorAll('[data-vista="metodo"]').forEach(a => a.addEventListener('click', () => carregarKatex()));
})();
const tip = document.getElementById('tip');
const mostrar = (e, h) => { tip.innerHTML = h; tip.style.display = 'block'; mover(e); };
const mover = e => { const x = Math.min(e.clientX+14, innerWidth-tip.offsetWidth-8); tip.style.left = x+'px'; tip.style.top = (e.clientY+14)+'px'; };
const esconder = () => tip.style.display = 'none';
const linha = (a, b) => '<div class="l"><span>'+a+'</span><span>'+b+'</span></div>';
// desvio em desvios-padrão -> cinco degraus do par divergente (neutro no meio)
const corDesvio = dp => dp==null||isNaN(dp) ? 'var(--surface)' : dp<=-1.5?'var(--div-neg-2)': dp<=-.5?'var(--div-neg-1)': dp<.5?'var(--div-0)': dp<1.5?'var(--div-pos-1)':'var(--div-pos-2)';
// Base de cada spread: o comparável IPCA+ tem gross-up de 15% nas isentas; Z de mercado, NTN-B e DI+ não têm.
const baseSerie = x => !x ? '' : x.classe==='DI+' ? 'sem gross-up' : x.isenta==='S' ? 'com gross-up de 15% (isenta)' : 'sem gross-up (tributada)';
const baseGrupo = lista => { const ip = lista.filter(x => x && x.classe!=='DI+'); if (!ip.length) return 'sem gross-up';
  const k = ip.filter(x => x.isenta==='S').length; return k===ip.length ? 'todos com gross-up de 15% (isentos)' : k===0 ? 'todos sem gross-up (tributados)' : 'gross-up em '+k+' de '+ip.length+' (só nos isentos)'; };
const textoSerie = n => '<b>'+n.rotulo+'</b> <span class="fraco">'+(n.classe||'')+'</span>'+(n.faixa==='high_yield'?' <span class="selo hy">high yield</span><br><span class="fraco">'+n.motivo_faixa+'</span>':'')+'<br><span class="fraco">'+String(n.grupo||'').split('|').pop()+'</span>'
  + (n.spread!=null ? linha(n.classe==='DI+'?'Spread sobre CDI':'Spread comparável', fmt(n.spread,0)+' bps') + (n.classe!=='DI+' ? '<span class="fraco">'+(n.isenta==='S'?'com gross-up de 15% (isenta); justo, desvio e regressão na mesma base':'sem gross-up (tributada)')+'</span>' : '')
     + linha('Justo pelos pares', fmt(n.justo_pares,0)+' bps') + (n.ajuste ? linha('Ajuste por eventos', sinal(n.ajuste,1)+' bps') : '')
     + linha('Desvio', sinal(n.desvio)+' bps ('+sinal(n.dp,1)+' dp)') + linha('Justo pela regressão', fmt(n.justo_reg,0)+' bps')
     + (n.pares ? '<br><span class="fraco">pares: '+n.pares+'</span>' : '') : '<br>'+n.status);

// ---------- mapa: segmento -> grupos -> empresas -> emissões e documentos ----------
(function(){
  const svg = d3.select('#grafo'); const estreito = innerWidth < 700;
  // em tela estreita o mapa fica em retrato e as fontes crescem, para continuarem legíveis depois da escala
  const W = estreito ? 820 : 1120, H = estreito ? 1040 : 700, FS = estreito ? 1.5 : 1;
  svg.style('aspect-ratio', W+' / '+H);
  svg.attr('viewBox', `0 0 ${W} ${H}`).attr('preserveAspectRatio','xMidYMid meet');
  const g = svg.append('g');
  const zoom = d3.zoom().scaleExtent([.4, 5]).on('zoom', e => g.attr('transform', e.transform));
  svg.call(zoom).on('dblclick.zoom', null);
  const camHull = g.append('g'), camLink = g.append('g'), camNo = g.append('g'), camRot = g.append('g');

  const todos = D.grafo.nodes, porId = new Map(todos.map(n => [n.id, n]));
  const ISOL = 'Isolada (a identificar)';
  const nomeSeg = s => (D.segmentos[s] || s.replace(/_/g,' '));
  const nomeGrupo = k => { const x = k.split('|')[1] || k; return x===ISOL ? 'Isoladas' : x; };
  const segDe = k => k.split('|')[0];
  const paiSerie = new Map(); D.grafo.links.forEach(l => { if (l.tipo==='emitiu' || l.tipo==='doc') paiSerie.set(l.target, l.source); });
  const filho = n => n.tipo==='serie' || n.tipo==='doc';
  const segmentos = [...new Set(todos.map(n => n.segmento))];
  const gruposDe = s => [...new Set(todos.filter(n => n.segmento===s).map(n => n.grupo))];
  const resumoDe = filtro => { const ss = todos.filter(n => n.tipo==='serie' && filtro(n)); const ds = ss.map(n=>n.desvio).filter(v=>v!=null).sort((a,b)=>a-b);
    return {series: ss.length, emissores: todos.filter(n => n.tipo==='emissor' && filtro(n)).length, grupos: new Set(ss.map(n=>n.grupo)).size, mediana: ds.length ? ds[Math.floor(ds.length/2)] : null}; };
  const resumo = {}; segmentos.forEach(s => resumo['S:'+s] = resumoDe(n => n.segmento===s));
  [...new Set(todos.map(n=>n.grupo))].forEach(k => resumo['G:'+k] = resumoDe(n => n.grupo===k));
  segmentos.sort((a,b) => resumo['S:'+b].series - resumo['S:'+a].series);

  // macrossetor de cada segmento: só cor de contexto (bolhas, contornos de grupo, emissores); séries seguem o desvio
  const MACRO = {energia:['transmissao','geracao','distribuicao','integrada_gt','energia_diversificada','comercializacao'],
    infra:['saneamento','distribuicao_gas','servicos_ambientais','rodovias','ferrovias','portos','aeroportos','mobilidade_urbana','logistica','locacao'],
    commod:['agro_acucar_etanol','oleo_gas','mineracao_siderurgia','industria','quimica','papel_celulose']};
  const macroDe = seg => Object.keys(MACRO).find(k => MACRO[k].includes(seg)) || 'consumo';
  const corM = seg => 'var(--m-'+macroDe(seg)+')';
  const tinta = (seg, p) => 'color-mix(in srgb, '+corM(seg)+' '+p+'%, var(--surface))';
  const corDoc = c => ({oficial:'var(--doc-oficial)', escritura:'var(--doc-oficial)', noticia:'var(--doc-noticia)', analise:'var(--doc-analise)'})[c];
  const formaDoc = c => ({oficial:d3.symbolTriangle, escritura:d3.symbolSquare, noticia:d3.symbolDiamond, analise:d3.symbolStar})[c];
  const nomeDoc = {fato_relevante:'Fato relevante', comunicado:'Comunicado ao mercado', aviso_debenturistas:'Aviso aos debenturistas', escritura:'Escritura', noticia:'Notícia', analise:'Análise'};
  const raioBolha = id => (id.startsWith('S:') ? 16 : 11) + (id.startsWith('S:') ? 3.2 : 4.5) * Math.sqrt(resumo[id].series);
  const raio = n => n.tipo==='bolha' ? raioBolha(n.id) : ({controlador:6, grupo:7, garantidor:6, emissor:6.5, serie:4.4, doc:5})[n.tipo];

  const abertosS = new Set(), abertosG = new Set(), abertosE = new Set();
  const rep = id => { const n = porId.get(id); if (!n) return id;
    if (!abertosS.has(n.segmento)) return 'S:'+n.segmento;
    if (!abertosG.has(n.grupo)) return 'G:'+n.grupo;
    if (filho(n) && !abertosE.has(paiSerie.get(id))) return paiSerie.get(id);
    return id; };

  function visiveis(){
    const nos = [];
    if (!abertosS.size) segmentos.forEach(s => nos.push({id:'S:'+s, tipo:'bolha', nivel:'segmento', segmento:s, grupo:'', rotulo:nomeSeg(s)}));
    else { const s = [...abertosS][0]; gruposDe(s).forEach(k => { if (!abertosG.has(k)) nos.push({id:'G:'+k, tipo:'bolha', nivel:'grupo', segmento:s, grupo:k, rotulo:nomeGrupo(k)}); }); }
    todos.forEach(n => { if (!abertosS.has(n.segmento) || !abertosG.has(n.grupo)) return; if (filho(n) && !abertosE.has(paiSerie.get(n.id))) return; nos.push(n); });
    const ids = new Set(nos.map(n=>n.id)), vistos = new Map();
    D.grafo.links.forEach(l => { const s = rep(l.source.id||l.source), t = rep(l.target.id||l.target);
      if (s===t || !ids.has(s) || !ids.has(t)) return;
      const k = s<t ? s+'|'+t : t+'|'+s, bolha = s.startsWith('S:')||s.startsWith('G:')||t.startsWith('S:')||t.startsWith('G:');
      if (!vistos.has(k)) vistos.set(k, {source:s, target:t, tipo: bolha ? 'ponte' : l.tipo}); });
    return {nos, links:[...vistos.values()]};
  }

  // âncoras: grupos abertos no centro; bolhas de grupo dos segmentos abertos num anel interno; segmentos fechados no anel externo
  const ancora = {};
  function posicionarAncoras(nos){
    const abertos = [...abertosG], bolhasG = nos.filter(n => n.nivel==='grupo'), bolhasS = nos.filter(n => n.nivel==='segmento');
    abertos.forEach((k,i) => { const a = 2*Math.PI*i/abertos.length, d = abertos.length>1 ? W*.125 : 0; ancora[k] = [W/2+d*Math.cos(a), H/2+d*.7*Math.sin(a)]; });
    const anel = (lista, rx, ry, desloc) => lista.forEach((n,i) => { const a = -Math.PI/2 + desloc + 2*Math.PI*i/Math.max(lista.length,1); ancora[n.id] = [W/2+rx*Math.cos(a), H/2+ry*Math.sin(a)]; });
    // segmentos do mesmo macrossetor ficam vizinhos no anel (arcos de cor contínua)
    const ordemM = ['energia','infra','commod','consumo'];
    if (!abertosS.size) anel([...bolhasS].sort((x,y) => ordemM.indexOf(macroDe(x.segmento)) - ordemM.indexOf(macroDe(y.segmento)) || resumo['S:'+y.segmento].series - resumo['S:'+x.segmento].series), W*.35, H*.365, 0);
    else anel(bolhasG, abertos.length ? W*.357 : W*.268, abertos.length ? H*.379 : H*.307, 0);
  }
  const alvo = n => n.tipo==='bolha' ? (ancora[n.id] || [W/2,H/2]) : (ancora[n.grupo] || ancora['G:'+n.grupo] || [W/2,H/2]);

  const sim = d3.forceSimulation().alphaDecay(.03).velocityDecay(.35)
    .force('link', d3.forceLink().id(d=>d.id).distance(l => l.tipo==='ponte'?170 : l.tipo==='emitiu'?30 : l.tipo==='doc'?44 : 46).strength(l => l.tipo==='ponte'?.015 : l.tipo==='emitiu'?.9 : .35))
    .force('charge', d3.forceManyBody().strength(n => n.tipo==='bolha'?-260 : n.tipo==='serie'?-40 : -110).distanceMax(280))
    .force('x', d3.forceX(n => alvo(n)[0]).strength(n => n.tipo==='bolha'?.35:.2))
    .force('y', d3.forceY(n => alvo(n)[1]).strength(n => n.tipo==='bolha'?.35:.2))
    .force('colide', d3.forceCollide().radius(n => raio(n)+(n.tipo==='bolha'?24:2.5)));

  let no = camNo.selectAll('g'), link = camLink.selectAll('line'), rot = camRot.selectAll('text'), hull = camHull.selectAll('path'), hullRot = camHull.selectAll('text');
  let rotulos = 'controle';
  const visRot = n => n.tipo==='bolha' || n.tipo==='serie' || n.tipo==='doc' ? false : rotulos==='todos' || (rotulos==='controle' && n.tipo!=='emissor') || (n.tipo==='emissor' && abertosE.has(n.id));
  const pos = new Map();

  function desenhar(){
    hull.attr('d', k => { const pts = sim.nodes().filter(n=>n.grupo===k && n.tipo!=='bolha').flatMap(n => { const r=raio(n)+12; return [[n.x-r,n.y],[n.x+r,n.y],[n.x,n.y-r],[n.x,n.y+r]]; }); const h = d3.polygonHull(pts); return h ? 'M'+h.join('L')+'Z' : null; });
    hullRot.each(function(k){ const ns = sim.nodes().filter(n=>n.grupo===k && n.tipo!=='bolha'); if (!ns.length) return; d3.select(this).attr('x', d3.mean(ns,n=>n.x)).attr('y', d3.min(ns,n=>n.y)-16); });
    link.attr('x1',l=>l.source.x).attr('y1',l=>l.source.y).attr('x2',l=>l.target.x).attr('y2',l=>l.target.y);
    no.attr('transform', n => `translate(${n.x},${n.y})`);
    rot.attr('x', n => n.x).attr('y', n => n.y);
  }

  function atualizar(origem){
    const {nos, links} = visiveis();
    posicionarAncoras(nos);
    nos.forEach(n => { if (n.x==null || !pos.has(n.id)) { const p = pos.get(origem) || {x:alvo(n)[0], y:alvo(n)[1]};
      n.x = p.x + (Math.random()-.5)*24; n.y = p.y + (Math.random()-.5)*24; } });
    sim.nodes(nos); sim.force('link').links(links);
    sim.force('x').x(n => alvo(n)[0]); sim.force('y').y(n => alvo(n)[1]);

    const abertos = [...abertosG];
    hull = camHull.selectAll('path').data(abertos, k=>k).join('path').attr('fill', k => tinta(segDe(k), 9)).attr('stroke', k => tinta(segDe(k), 70)).attr('stroke-width',1.4).attr('stroke-linejoin','round')
      .attr('stroke-dasharray', k => k.endsWith(ISOL)?'3 3':null).style('cursor','pointer').on('click', (e,k) => { e.stopPropagation(); fecharGrupo(k); });
    hullRot = camHull.selectAll('text').data(abertos, k=>k).join('text').text(k => (nomeGrupo(k)+' · '+nomeSeg(segDe(k))).toUpperCase()+'  ×')
      .attr('font-size',10.5*FS).attr('font-weight',700).attr('letter-spacing','.06em').attr('fill','var(--ink-2)').attr('text-anchor','middle').style('cursor','pointer')
      .on('click', (e,k) => { e.stopPropagation(); fecharGrupo(k); });

    link = camLink.selectAll('line').data(links, l => (l.source.id||l.source)+'|'+(l.target.id||l.target)).join('line')
      .attr('stroke', l => l.tipo==='cross'?'var(--div-pos-2)':'var(--edge)')
      .attr('stroke-width', l => l.tipo==='ponte'?1.8 : l.tipo==='emitiu'?.8 : 1.3)
      .attr('stroke-dasharray', l => l.tipo==='inferido'?'4 3' : l.tipo==='garante'?'1 2.5' : l.tipo==='escritura'?'8 2 2 2' : l.tipo==='ponte'?'2 4' : null);

    no = camNo.selectAll('g.no').data(nos, n=>n.id).join(enter => {
      const ge = enter.append('g').attr('class','no').style('cursor','pointer');
      const b = ge.filter(n=>n.tipo==='bolha');
      b.append('circle').attr('r', 0).attr('fill', n => tinta(n.segmento, n.nivel==='segmento' ? 30 : 16))
        .attr('stroke', n => corM(n.segmento)).attr('stroke-width', n => n.nivel==='segmento' ? 2 : 1.4)
        .transition().duration(350).attr('r', n => raio(n));
      b.append('text').attr('text-anchor','middle').attr('dy', n => raio(n)+15*FS).attr('font-size', n => (n.nivel==='segmento'?12:10.5)*FS).attr('font-weight',600).attr('fill','var(--ink)').text(n=>n.rotulo);
      b.append('text').attr('text-anchor','middle').attr('dy', n => raio(n)+28*FS).attr('font-size',9.5*FS).attr('fill','var(--ink-3)')
        .text(n => { const r = resumo[n.id]; return n.nivel==='segmento' ? r.grupos+' grupos · '+r.series+' séries' : r.emissores+' emissores · '+r.series+' séries'; });
      ge.filter(n=>n.tipo==='controlador'||n.tipo==='grupo').append('rect').attr('x',n=>-raio(n)).attr('y',n=>-raio(n)).attr('width',n=>2*raio(n)).attr('height',n=>2*raio(n)).attr('rx',2)
        .attr('fill', n => n.tipo==='grupo'?'var(--surface)':'var(--ink-2)').attr('stroke','var(--ink-2)').attr('stroke-width',1.2).attr('stroke-dasharray', n=>n.tipo==='grupo'?'2 2':null);
      ge.filter(n=>n.tipo==='garantidor').append('path').attr('d', d3.symbol(d3.symbolDiamond, 90)()).attr('fill','var(--ink-2)');
      ge.filter(n=>n.tipo==='emissor').append('circle').attr('r',raio).attr('fill', n => tinta(n.segmento, 25)).attr('stroke', n => corM(n.segmento)).attr('stroke-width',2);
      ge.filter(n=>n.tipo==='emissor').append('text').attr('class','mais').attr('text-anchor','middle').attr('dy',3).attr('font-size',8).attr('font-weight',700).attr('fill','var(--ink)').text('+');
      ge.filter(n=>n.tipo==='doc').append('path').attr('d', n => d3.symbol(formaDoc(n.categoria), n.categoria==='analise'?70:58)()).attr('fill', n => corDoc(n.categoria))
        .attr('stroke', n => n.status_jev==='automatico' && n.impacto==='negativo' ? 'var(--div-pos-2)' : n.status_jev==='automatico' && n.impacto==='positivo' ? 'var(--div-neg-2)' : 'var(--surface)')
        .attr('stroke-width', n => n.status_jev==='automatico' && n.impacto!=='neutro' ? 2.2 : 1);
      ge.filter(n=>n.tipo==='serie').append('circle').attr('class','pt').attr('r',0).attr('fill', n => corDesvio(n.dp)).attr('stroke','var(--surface)').attr('stroke-width',1.2).transition().duration(300).attr('r', raio);
      return ge;
    });
    no.select('text.mais').text(n => abertosE.has(n.id) ? '−' : '+');
    rot = camRot.selectAll('text').data(nos.filter(n => n.tipo!=='bolha' && n.tipo!=='serie' && n.tipo!=='doc'), n=>n.id).join('text')
      .text(n => n.rotulo.length>30 ? n.rotulo.slice(0,29)+'…' : n.rotulo).attr('font-size',8.5*FS).attr('fill','var(--ink-2)')
      .attr('dx', n=>raio(n)+3).attr('dy',3).style('pointer-events','none').attr('paint-order','stroke').attr('stroke','var(--surface)').attr('stroke-width',3);
    aplicarRot(); ligarEventos(); sim.alpha(1).restart();
    precisaEnquadrar = true; clearTimeout(enquadrar.t); enquadrar.t = setTimeout(enquadrar, 2500);
  }
  const aplicarRot = () => rot.attr('display', n => visRot(n)?null:'none');
  let precisaEnquadrar = false;
  sim.on('tick', () => { sim.nodes().forEach(n => pos.set(n.id, {x:n.x, y:n.y})); desenhar(); if (precisaEnquadrar && sim.alpha() < .08) enquadrar(); });

  function enquadrar(){
    if (!precisaEnquadrar) return; precisaEnquadrar = false; clearTimeout(enquadrar.t);
    // com grupo aberto aproxima nas empresas; na visão geral encaixa todas as bolhas sem ampliar
    const aberto = abertosG.size > 0, foco = sim.nodes().filter(n => !aberto || n.tipo!=='bolha');
    if (!foco.length) { svg.transition().duration(600).call(zoom.transform, d3.zoomIdentity); return; }
    let x0, x1, y0, y1;
    if (aberto) { x0 = d3.min(foco,n=>n.x)-70; x1 = d3.max(foco,n=>n.x)+170; y0 = d3.min(foco,n=>n.y)-50; y1 = d3.max(foco,n=>n.y)+50; }
    else { x0 = d3.min(foco,n=>n.x-raio(n))-60*FS; x1 = d3.max(foco,n=>n.x+raio(n))+60*FS; y0 = d3.min(foco,n=>n.y-raio(n))-12; y1 = d3.max(foco,n=>n.y+raio(n))+36*FS; }
    const kk = .94*Math.min(W/(x1-x0), H/(y1-y0)), k = aberto ? Math.max(1, Math.min(2.2, kk)) : Math.min(1, kk);
    svg.transition().duration(700).call(zoom.transform, d3.zoomIdentity.translate(W/2 - k*(x0+x1)/2, H/2 - k*(y0+y1)/2).scale(k));
  }
  function recentrar(){ precisaEnquadrar = true; enquadrar(); }
  document.getElementById('mapaCentro').onclick = recentrar;
  function abrirSegmento(s){ abertosS.clear(); abertosS.add(s); [...abertosG].filter(k=>segDe(k)!==s).forEach(k=>abertosG.delete(k)); pos.clear(); atualizar(); trilha(); }
  function abrirGrupo(k){ if (!abertosS.has(segDe(k))) abrirSegmento(segDe(k)); abertosG.add(k); atualizar('G:'+k); trilha(); }
  function voltarGeral(){ abertosS.clear(); abertosG.clear(); abertosE.clear(); pos.clear(); atualizar(); trilha(); svg.transition().duration(400).call(zoom.transform, d3.zoomIdentity); }
  function trilha(){
    const el = document.getElementById('trilha'), s = [...abertosS][0], gs = [...abertosG];
    let h = '<a href="#" data-nav="geral">Todos os segmentos</a>';
    if (s) h += ' › <a href="#" data-nav="seg">'+nomeSeg(s)+'</a>';
    gs.forEach(k => h += ' › <span>'+nomeGrupo(k)+'</span>');
    el.innerHTML = h;
    el.querySelector('[data-nav="geral"]').onclick = e => { e.preventDefault(); voltarGeral(); };
    const a = el.querySelector('[data-nav="seg"]'); if (a) a.onclick = e => { e.preventDefault(); abertosG.clear(); abertosE.clear(); pos.clear(); atualizar(); trilha(); };
  }
  function fecharGrupo(k){ abertosG.delete(k); todos.filter(n=>n.grupo===k && n.tipo==='emissor').forEach(n=>abertosE.delete(n.id)); atualizar(); trilha(); }
  function fecharSegmento(s){ abertosS.delete(s); [...abertosG].filter(k=>segDe(k)===s).forEach(fecharGrupo); atualizar(); }
  function alternarEmissor(id){ abertosE.has(id) ? abertosE.delete(id) : abertosE.add(id); atualizar(id); }

  const viz = () => { const m = new Map(); sim.force('link').links().forEach(l => [[l.source.id,l.target.id],[l.target.id,l.source.id]].forEach(([a,b]) => { if(!m.has(a)) m.set(a,new Set()); m.get(a).add(b); })); return m; };
  function realcar(ids){ no.attr('opacity', n => !ids||ids.has(n.id)?1:.15); rot.attr('opacity', n => !ids||ids.has(n.id)?1:.15); link.attr('opacity', l => !ids||(ids.has(l.source.id)&&ids.has(l.target.id))?1:.08); }
  function ligarEventos(){
    no.on('mouseenter', (e,n) => { const v = viz(); realcar(new Set([n.id, ...(v.get(n.id)||[])]));
        if (n.tipo==='bolha') { const r = resumo[n.id]; mostrar(e, '<b>'+(n.nivel==='segmento'?nomeSeg(n.segmento):nomeGrupo(n.grupo)+' · '+nomeSeg(n.segmento))+'</b>'
          + (n.nivel==='segmento'?linha('Grupos', r.grupos):'') + linha('Emissores', r.emissores)+linha('Séries', r.series)+linha('Desvio mediano', r.mediana==null?'–':sinal(r.mediana)+' bps')
          + (n.nivel==='grupo' && !n.grupo.endsWith(ISOL) ? (() => { const outros = segmentos.filter(x => x!==n.segmento && gruposDe(x).includes(x+'|'+n.grupo.split('|')[1])).map(nomeSeg); return outros.length ? '<br><span class="fraco">também atua em: '+outros.join(', ')+'</span><br>' : ''; })() : '')
          + '<span class="fraco">clique para abrir'+(n.nivel==='segmento' && abertosS.has(n.segmento)?'':'')+'</span>'); }
        else if (n.tipo==='serie') mostrar(e, textoSerie(n));
        else if (n.tipo==='doc') mostrar(e, '<b>'+nomeDoc[n.subtipo]+'</b> <span class="fraco">'+(n.data||'')+' · '+n.fonte+'</span><br>'+n.rotulo
          + (n.evento ? linha('Evento (JEV)', n.evento.replace(/_/g,' ')) + linha('Impacto para o credor', n.impacto) + linha('Confiança', fmt(n.confianca,2) + (n.status_jev==='a_revisar'?' · a revisar':'')) : '')
          + '<br><span class="fraco">clique para abrir o original</span>');
        else mostrar(e, '<b>'+n.rotulo+'</b><br><span class="fraco">'+nomeGrupo(n.grupo)+' · '+nomeSeg(n.segmento)+'</span><br>'+(n.detalhe||'')+(n.tipo==='emissor'?'<br><span class="fraco">clique para '+(abertosE.has(n.id)?'recolher':'ver emissões e documentos')+'</span>':'')); })
      .on('mousemove', mover).on('mouseleave', () => { realcar(null); esconder(); })
      .on('click', (e,n) => { e.stopPropagation(); esconder();
        if (n.tipo==='bolha') n.nivel==='segmento' ? abrirSegmento(n.segmento) : abrirGrupo(n.grupo);
        else if (n.tipo==='emissor') { const abre = !abertosE.has(n.id); alternarEmissor(n.id); if (abre && window.abrirEmissor) window.abrirEmissor(n.cnpj, 'mapa'); }
        else if (n.tipo==='doc') { if (n.url) window.open(n.url, '_blank', 'noopener'); }
        else if (n.tipo==='serie') { abrirAtivo(n.rotulo, 'mapa'); } })
      .call(d3.drag().on('start',(e,d)=>{if(!e.active)sim.alphaTarget(.2).restart();d.fx=d.x;d.fy=d.y}).on('drag',(e,d)=>{d.fx=e.x;d.fy=e.y}).on('end',(e,d)=>{if(!e.active)sim.alphaTarget(0);d.fx=null;d.fy=null}));
  }


  // controles
  const selG = document.getElementById('filtroGrupo');
  const op = (v, t) => { const o = document.createElement('option'); o.value = v; o.textContent = t; selG.appendChild(o); };
  op('', 'Abrir segmento ou grupo…');
  segmentos.forEach(s => { op('S:'+s, nomeSeg(s)); gruposDe(s).filter(k => !k.endsWith(ISOL)).sort((a,b)=>resumo['G:'+b].series-resumo['G:'+a].series).forEach(k => op('G:'+k, '   '+nomeGrupo(k))); });
  selG.addEventListener('change', () => { const v = selG.value; if (!v) return; v.startsWith('S:') ? abrirSegmento(v.slice(2)) : abrirGrupo(v.slice(2)); });
  document.querySelectorAll('[data-rot]').forEach(b => b.addEventListener('click', () => { rotulos = b.dataset.rot; document.querySelectorAll('[data-rot]').forEach(x=>x.classList.toggle('ativo', x===b)); aplicarRot(); }));
  // seleção vinda de qualquer lugar: abre segmento, grupo e emissor da série e destaca o ponto
  function marcar(){ no.select('circle.pt').attr('stroke', n => n.rotulo===window.ativoSel ? 'var(--ink)' : 'var(--surface)').attr('stroke-width', n => n.rotulo===window.ativoSel ? 3 : 1.2)
    .attr('r', n => n.rotulo===window.ativoSel ? raio(n)+2.5 : raio(n)); }
  function focar(cod){
    const n = porId.get('s:'+cod); if (!n) return;
    const pai = paiSerie.get(n.id); let mudou = false;
    if (!abertosS.has(n.segmento)) { abertosS.clear(); abertosS.add(n.segmento); [...abertosG].filter(k=>segDe(k)!==n.segmento).forEach(k=>abertosG.delete(k)); pos.clear(); mudou = true; }
    if (!abertosG.has(n.grupo)) { abertosG.add(n.grupo); mudou = true; }
    if (pai && !abertosE.has(pai)) { abertosE.add(pai); mudou = true; }
    if (mudou) { atualizar(pai); trilha(); }
    marcar();
  }
  sim.on('end.marcar', marcar);
  window.mapa = { abrirGrupo, abrirSegmento, emissor: cnpj => porId.get('e:'+cnpj), focar, marcar, recentrar };
  atualizar(); trilha();
})();

// ---------- desvio em relação aos pares (barras divergentes) ----------
let classeAtual = 'IPCA+', modoDesvio = 'extremos';
function desenharDesvio(classe){
  classeAtual = classe;
  const svgEl = document.getElementById('desvio'), larg = svgEl.parentNode.clientWidth;
  if (!larg) return;  // aba escondida: redesenha ao abrir
  const segSel = document.getElementById('segDesvio').value;
  const dados = D.desvios.filter(d => d.classe===classe && d.desvio!=null && (!segSel || d.segmento===segSel)).sort((a,b)=>b.desvio-a.desvio);
  const total = dados.length;
  let linhas = dados.map((d,i) => ({...d, _i:i}));
  if (modoDesvio==='extremos' && total > 40) {
    linhas = linhas.filter(d => d._i < 20 || d._i >= total-20 || d.codigo===window.ativoSel);
    const comVao = []; linhas.forEach((d,j) => { if (j && d._i - linhas[j-1]._i > 1) comVao.push({vao:true, n: d._i - linhas[j-1]._i - 1}); comVao.push(d); });
    linhas = comVao;
  }
  document.getElementById('desvioInfo').textContent = total + ' séries' + (linhas.length < total ? ', mostrando os extremos' : '');
  const svg = d3.select(svgEl); svg.selectAll('*').remove();
  const W = Math.max(320, larg - 8), estreito = W < 640, lin = estreito ? 20 : 16, M = {t:24, r: estreito?46:70, b:8, l: estreito?82:150}, H = M.t + linhas.length*lin + M.b;
  svg.attr('viewBox', `0 0 ${W} ${H}`);
  const lim = Math.max(30, d3.max(dados, d => Math.abs(d.desvio)) || 30);
  const x = d3.scaleLinear().domain([-lim, lim]).range([M.l, W-M.r]).nice();
  x.ticks(estreito ? 4 : 6).forEach(t => { svg.append('line').attr('x1',x(t)).attr('x2',x(t)).attr('y1',M.t-6).attr('y2',H-M.b).attr('stroke','var(--line)').attr('stroke-width', t===0?1.2:1);
    svg.append('text').attr('x',x(t)).attr('y',M.t-10).attr('text-anchor','middle').attr('font-size',10).attr('fill','var(--ink-3)').text(sinal(t)); });
  const gr = svg.append('g').selectAll('g').data(linhas).join('g').attr('transform',(d,i)=>`translate(0,${M.t+i*lin})`);
  gr.filter(d => d.vao).append('text').attr('x', (M.l+W-M.r)/2).attr('y', lin/2+3.5).attr('text-anchor','middle').attr('font-size',10).attr('fill','var(--ink-3)').text(d => '⋯ '+d.n+' séries no meio ⋯');
  const gs = gr.filter(d => !d.vao);
  gs.append('rect').attr('class','barra').attr('x', d => Math.min(x(0), x(d.desvio))).attr('y', 2).attr('height', lin-4).attr('width', d => Math.max(1, Math.abs(x(d.desvio)-x(0)))).attr('rx', 2).attr('fill', d => corDesvio(d.dp))
    .attr('stroke', d => d.codigo===window.ativoSel ? 'var(--ink)' : 'none').attr('stroke-width', 2);
  gs.filter(d => d.codigo===window.ativoSel).append('text').attr('x', 2).attr('y', lin/2+3.5).attr('font-size',10).attr('font-weight',700).attr('fill','var(--ink)').text('▶');
  gs.append('text').attr('x', M.l-8).attr('y', lin/2+3.5).attr('text-anchor','end').attr('font-size',10.5).attr('font-weight', d => d.codigo===window.ativoSel ? 700 : 400).attr('fill','var(--ink)').text(d => d.codigo);
  if (!estreito) gs.append('text').attr('x', M.l-62).attr('y', lin/2+3.5).attr('text-anchor','end').attr('font-size',9.5).attr('fill','var(--ink-3)').text(d => d.grupo.startsWith('Isolada')?'isolada':d.grupo.split(' ')[0]);
  gs.append('text').attr('x', d => d.desvio>=0 ? x(d.desvio)+5 : x(d.desvio)-5).attr('y', lin/2+3.5).attr('text-anchor', d=>d.desvio>=0?'start':'end').attr('font-size',9.5).attr('fill','var(--ink-2)').text(d => sinal(d.desvio));
  gs.append('rect').attr('x',0).attr('width',W).attr('height',lin).attr('fill','transparent').style('cursor','pointer')
    .on('mouseenter', (e,d) => mostrar(e, '<b>'+d.codigo+'</b> · '+d.emissor+'<br><span class="fraco">'+d.grupo+'</span>' + linha(classe==='DI+'?'Spread sobre CDI':'Spread comparável', fmt(d.spread,0)+' bps') + (classe!=='DI+' ? '<span class="fraco">'+baseSerie(D.ativos[d.codigo]||{classe:classe})+'</span>' : '') + linha(classe==='DI+'?'Mediana DI+':'Spread justo', fmt(d.justo,0)+' bps') + linha('Desvio', sinal(d.desvio)+' bps ('+sinal(d.dp,1)+' dp)') + linha('Variação no histórico', d.var_hist==null?'–':sinal(d.var_hist)+' bps ('+d.n_hist+' dias)') + '<br><span class="fraco">clique para abrir a ficha</span>'))
    .on('mousemove', mover).on('mouseleave', esconder).on('click', (e,d) => { esconder(); abrirAtivo(d.codigo); });
}
document.querySelectorAll('[data-ndesvio]').forEach(b => b.addEventListener('click', () => { modoDesvio = b.dataset.ndesvio; document.querySelectorAll('[data-ndesvio]').forEach(x=>x.classList.toggle('ativo', x===b)); desenharDesvio(classeAtual); }));
let _redim; addEventListener('resize', () => { clearTimeout(_redim); _redim = setTimeout(() => desenharDesvio(classeAtual), 150); });
document.querySelectorAll('[data-classe]').forEach(b => b.addEventListener('click', () => { document.querySelectorAll('[data-classe]').forEach(x=>x.classList.toggle('ativo', x===b)); desenharDesvio(b.dataset.classe); }));
(function(){ const sd = document.getElementById('segDesvio'), st = document.getElementById('segTabela');
  const segs = [...new Set(D.desvios.map(d => d.segmento))].sort((a,b) => D.desvios.filter(d=>d.segmento===b).length - D.desvios.filter(d=>d.segmento===a).length);
  [sd, st].forEach(sel => { const o = document.createElement('option'); o.value=''; o.textContent='Todos os segmentos'; sel.appendChild(o);
    segs.forEach(x => { const o = document.createElement('option'); o.value = x; o.textContent = D.segmentos[x] || x; sel.appendChild(o); }); });
  sd.addEventListener('change', () => desenharDesvio(classeAtual));
})();

// ---------- simulador ----------
const sel = document.getElementById('serie'), choque = document.getElementById('choque');
D.series.forEach(s => { const o=document.createElement('option'); o.value=s.codigo; o.textContent=s.codigo+' · '+s.emissor+(s.classe==='DI+'?' (DI+)':''); sel.appendChild(o); });
const preco = (f, y) => f.t.reduce((p,t,i) => p + f.cf[i]/Math.pow(1+y, t), 0);
const txtTaxa = (s, v) => v==null ? '' : (s.classe==='DI+' ? 'DI + ' : 'IPCA + ')+fmt(v,2)+'%';
// dupla simulação: choque na curva de juros (dc) e no spread de crédito (ds), em bps. A taxa do papel muda pela soma.
const ehDI = x => x.classe==='DI+';
const serieAtual = () => D.series.find(x => x.codigo===sel.value);
const fmtBps = b => (b>0?'+':'')+fmt(b,0)+' bps';
let choqueC = 0;
const reguaC = document.getElementById('reguaCurva'), campoC = document.getElementById('choqueCurva');
function calcular(){
  const s = serieAtual(); if(!s) return;
  const di = ehDI(s), dc = di ? 0 : choqueC, sb = parseFloat(choque.value)||0, tot = dc + sb, dy = tot/1e4;
  const f = D.fluxos[s.codigo];
  const vT = variacao2(s, dc, sb), vC = variacao2(s, dc, 0), vS = variacao2(s, 0, sb), vX = vT - vC - vS;
  const soDur = -s.dmod*dy*100, conv = s.convex ? .5*s.convex*dy*dy*100 : null, aprox = soDur + (conv||0);
  const $ = id => document.getElementById(id);
  $('r_pu').textContent = s.pu ? 'R$ '+fmt(s.pu,2) : '–';
  $('r_taxa').textContent = s.taxa!=null ? 'a '+txtTaxa(s, s.taxa) : '';
  $('r_pu_novo').textContent = s.pu ? 'R$ '+fmt(s.pu*(1+vT/100),2) : '–';
  $('r_taxa_nova').textContent = s.taxa!=null ? 'a '+txtTaxa(s, s.taxa+tot/100)+(di ? '' : ' (curva '+fmtBps(dc)+', spread '+fmtBps(sb)+')') : '';
  $('r_var').textContent = sinal(vT,2)+'%' + (f ? '' : ' (aproximação)');
  $('r_var_rs').textContent = s.pu ? (vT<0?'− ':'+ ')+'R$ '+fmt(Math.abs(s.pu*vT/100),2)+' por título' : '';
  $('r_so_dur').textContent = sinal(soDur,2)+'%';
  $('r_conv').textContent = conv==null ? '–' : sinal(conv,2)+'%';
  $('r_conv_info').textContent = s.convex ? 'convexidade '+fmt(s.convex,1)+'; sempre a favor do investidor' : '';
  $('r_aprox').textContent = sinal(aprox,2)+'%';
  $('r_resid').textContent = f ? 'diferença para o fluxo: '+fmt(Math.abs(vT-aprox)*100,1)+' bps de preço' : '';
  $('r_dur').textContent = fmt(s.dmod,2);
  $('r_dur_info').textContent = '≈ '+fmt(s.dmod,2)+'% do preço a cada 100 bps' + (s.taxa!=null ? ' · Macaulay '+fmt(s.dmod*(1+s.taxa/100),2)+' anos' : '');
  $('r_z').textContent = di ? fmt(s.spread,0)+' → '+fmt(s.spread+sb,0)+' bps' : fmt(s.z,0)+' → '+fmt(s.z+sb,0)+' bps';
  $('r_z_info').textContent = di ? 'sobre o CDI, sem gross-up' : 'Z de mercado, sem gross-up (o choque age sobre ele); comparável hoje '+fmt(s.spread,0)+' bps'+(s.isenta==='S'?', com gross-up de 15% (isenta)':', sem gross-up (tributada)');
  $('r_desvio').textContent = s.desvio==null?'–':sinal(s.desvio)+' bps ('+sinal(s.dp,1)+' dp)';
  $('r_desvio_info').textContent = s.desvio==null ? '' : di ? 'sem gross-up' : 'base comparável, gross-up nas isentas';
  $('r_be12_info').textContent = s.be12==null ? '' : 'sobre o spread de mercado, sem gross-up';
  $('r_be12').textContent = s.be12==null?'–':fmt(s.be12,1)+' bps';
  desenharCascata(s, vC, vS, vX, vT, di);
}
// cascata: PU hoje -> curva -> spread -> cruzamento -> PU final (soma exata)
function desenharCascata(s, vC, vS, vX, vT, di){
  const el = document.getElementById('cascata'), larg = el.parentNode.clientWidth; const svg = d3.select(el); svg.selectAll('*').remove();
  if (!larg || !s.pu) return;
  const pu0 = s.pu, W = Math.max(300, larg - 24), estreito = W < 460, lin = 26, M = {t:4, r: estreito?118:150, b:4, l: estreito?84:118};
  let acc = pu0;
  const efeitos = [[di ? 'Curva (sem efeito no DI+)' : 'Curva de juros', vC], ['Spread de crédito', vS], ['Cruzamento', vX]].map(([r, v]) => { const d = pu0*v/100, o = {r, a:acc, b:acc+d, d, v}; acc += d; return o; });
  const linhas = [{r:'PU hoje', tot:true, b:pu0}, ...efeitos, {r:'PU final', tot:true, b:acc, v:vT}];
  const vals = [pu0, ...efeitos.map(e => e.b)], lo = d3.min(vals), hi = d3.max(vals), pad = Math.max((hi-lo)*.2, pu0*.004);
  const x = d3.scaleLinear().domain([lo-pad, hi+pad]).range([M.l, W-M.r]);
  const H = M.t + linhas.length*lin + M.b; svg.attr('viewBox', `0 0 ${W} ${H}`);
  linhas.forEach((l, i) => {
    const y = M.t + i*lin, g = svg.append('g');
    g.append('text').attr('x', 0).attr('y', y+lin/2+4).attr('font-size', 11).attr('fill', l.tot ? 'var(--ink)' : 'var(--ink-2)').attr('font-weight', l.tot ? 600 : 400).text(estreito ? l.r.replace(' (sem efeito no DI+)','').replace('Spread de crédito','Spread').replace('Curva de juros','Curva') : l.r);
    if (l.tot) g.append('rect').attr('x', M.l).attr('y', y+5).attr('width', Math.max(2, x(l.b)-M.l)).attr('height', lin-10).attr('rx', 3).attr('fill', 'var(--line-2)');
    else g.append('rect').attr('x', x(Math.min(l.a, l.b))).attr('y', y+5).attr('width', Math.max(1.5, Math.abs(x(l.b)-x(l.a)))).attr('height', lin-10).attr('rx', 3)
      .attr('fill', Math.abs(l.d) < 1e-9 ? 'var(--div-0)' : l.d < 0 ? 'var(--div-pos-2)' : 'var(--div-neg-2)');
    if (i < linhas.length-1) g.append('line').attr('x1', x(l.tot ? l.b : l.b)).attr('x2', x(l.tot ? l.b : l.b)).attr('y1', y+lin-5).attr('y2', y+lin+5).attr('stroke', 'var(--ink-3)').attr('stroke-dasharray', '2 2');
    g.append('text').attr('x', W-M.r+8).attr('y', y+lin/2+4).attr('font-size', 11).attr('fill', 'var(--ink)').attr('font-weight', l.tot ? 600 : 400).style('font-variant-numeric','tabular-nums')
      .text(l.tot ? 'R$ '+fmt(l.b,2)+(l.v!=null?'  '+sinal(l.v,2)+'%':'') : sinal(l.v,2)+'%  '+(l.d<0?'−':'+')+'R$ '+fmt(Math.abs(l.d),2));
  });
  svg.append('text').attr('x', M.l).attr('y', H-1).attr('font-size', 0).text('');
}
// régua e curva preço x choque de spread; o choque de curva desloca a curva inteira
const regua = document.getElementById('regua'), reguaValor = document.getElementById('regua_valor');
const variacao = (s, bps) => { const f = D.fluxos[s.codigo], ds = bps/1e4;
  return f ? (preco(f, f.y+ds)/preco(f, f.y)-1)*100 : (-s.dmod*ds + (s.convex? .5*s.convex*ds*ds : 0))*100; };
// DI+: a curva de DI corrige juros e desconto na mesma medida, então só o spread mexe no preço
const variacao2 = (s, dc, ds) => variacao(s, (ehDI(s) ? 0 : dc) + ds);
const lim = b => Math.max(-300, Math.min(300, Math.round(b/5)*5));
function atualizarSim(){ calcular(); desenharCurva(); desenharMapaChoques(); }
function definir(bps, origem){
  bps = lim(bps);
  if (origem!=='campo') choque.value = bps; if (origem!=='regua') regua.value = bps;
  reguaValor.textContent = fmtBps(bps); atualizarSim();
}
function definirCurva(bps, origem){
  choqueC = lim(bps);
  if (origem!=='campo') campoC.value = choqueC; if (origem!=='regua') reguaC.value = choqueC;
  document.getElementById('curva_valor').textContent = fmtBps(choqueC); atualizarSim();
}
function definirDuplo(dc, ds){
  choqueC = lim(dc); campoC.value = choqueC; reguaC.value = choqueC; document.getElementById('curva_valor').textContent = fmtBps(choqueC);
  definir(ds, 'botao');
}
function estadoDI(){
  const s = serieAtual(); if (!s) return; const di = ehDI(s);
  reguaC.disabled = di; campoC.disabled = di; document.querySelectorAll('.passo[data-alvo="curva"]').forEach(b => b.disabled = di); document.getElementById('blocoCurva').classList.toggle('desativado', di);
  document.getElementById('curvaRot').textContent = di ? 'curva de DI' : 'juros reais (NTN-B)';
  document.getElementById('curvaNota').textContent = di ? 'pós-fixado: sem efeito relevante no preço' : '';
}
function desenharCurva(){
  const s = serieAtual(); if(!s) return;
  const svg = d3.select('#curva'); svg.selectAll('*').remove();
  const W = 440, H = 210, M = {t:14, r:12, b:22, l:58}; svg.attr('viewBox', `0 0 ${W} ${H}`);
  const di = ehDI(s), dc = di ? 0 : choqueC;
  const pu0 = s.pu || 100, puDe = v => pu0*(1+v/100);
  const pts = d3.range(-300, 301, 10).map(b => [b, puDe(variacao2(s, dc, b))]);
  const hoje = d3.range(-300, 301, 10).map(b => [b, puDe(variacao(s, b))]);
  const reta = [[-300, puDe(-s.dmod*(dc-300)/100)], [300, puDe(-s.dmod*(dc+300)/100)]];
  const x = d3.scaleLinear().domain([-300, 300]).range([M.l, W-M.r]);
  const y = d3.scaleLinear().domain(d3.extent([...pts, ...reta, ...(dc ? hoje : [])], p=>p[1])).nice().range([H-M.b, M.t]);
  y.ticks(4).forEach(t => { svg.append('line').attr('x1',M.l).attr('x2',W-M.r).attr('y1',y(t)).attr('y2',y(t)).attr('stroke','var(--line)');
    svg.append('text').attr('x',M.l-6).attr('y',y(t)+3).attr('text-anchor','end').attr('font-size',9.5).attr('fill','var(--ink-3)').text('R$ '+fmt(t,0)); });
  [-300,-150,0,150,300].forEach(t => svg.append('text').attr('x',x(t)).attr('y',H-6).attr('text-anchor','middle').attr('font-size',9.5).attr('fill','var(--ink-3)').text((t>0?'+':'')+t));
  svg.append('line').attr('x1',x(0)).attr('x2',x(0)).attr('y1',M.t).attr('y2',H-M.b).attr('stroke','var(--line-2)');
  svg.append('path').attr('d', d3.line().x(p=>x(p[0])).y(p=>y(p[1]))(reta)).attr('fill','none').attr('stroke','var(--ink-3)').attr('stroke-width',1.2).attr('stroke-dasharray','4 3');
  if (dc) { svg.append('path').attr('d', d3.line().x(p=>x(p[0])).y(p=>y(p[1]))(hoje)).attr('fill','none').attr('stroke','var(--line-2)').attr('stroke-width',2);
    svg.append('text').attr('x', x(-300)+4).attr('y', y(hoje[0][1]) + (dc<0 ? 14 : -6)).attr('font-size',9).attr('fill','var(--ink-3)').text('curva de hoje'); }
  svg.append('path').attr('d', d3.line().x(p=>x(p[0])).y(p=>y(p[1]))(pts)).attr('fill','none').attr('stroke','var(--ink)').attr('stroke-width',2);
  const b = +choque.value || 0, vp = variacao2(s, dc, b), v = puDe(vp);
  svg.append('line').attr('x1',x(b)).attr('x2',x(b)).attr('y1',y(v)).attr('y2',H-M.b).attr('stroke','var(--ink-3)').attr('stroke-dasharray','3 3');
  svg.append('line').attr('x1',M.l).attr('x2',x(b)).attr('y1',y(v)).attr('y2',y(v)).attr('stroke','var(--ink-3)').attr('stroke-dasharray','3 3');
  svg.append('circle').attr('cx',x(b)).attr('cy',y(v)).attr('r',7).attr('fill', vp>0?'var(--div-neg-2)':vp<0?'var(--div-pos-2)':'var(--div-0)').attr('stroke','var(--surface)').attr('stroke-width',2);
  svg.append('text').attr('x', x(b) + (b>150?-10:10)).attr('y', y(v)-10).attr('text-anchor', b>150?'end':'start').attr('font-size',11).attr('font-weight',600).attr('fill','var(--ink)').text('R$ '+fmt(v,2)+' ('+sinal(vp,2)+'%)');
  svg.append('rect').attr('x',M.l).attr('y',0).attr('width',W-M.l-M.r).attr('height',H).attr('fill','transparent').style('cursor','ew-resize')
    .call(d3.drag().on('start drag', e => definir(x.invert(e.x), 'curva')))
    .on('click', e => definir(x.invert(d3.pointer(e)[0]), 'curva'));
}
// mapa de calor: variação do PU por choque de curva (colunas) e de spread (linhas); clique aplica os dois
function desenharMapaChoques(){
  const s = serieAtual(), el = document.getElementById('mapaChoques'); if (!s) return;
  const larg = el.parentNode.clientWidth; const svg = d3.select(el); svg.selectAll('*').remove(); if (!larg) return;
  const di = ehDI(s), passos = d3.range(-200, 201, 50), n = passos.length;
  const W = Math.min(760, Math.max(320, larg - 32)), estreito = W < 520, M = {t:30, r:6, b:6, l: estreito ? 46 : 70};
  const cw = (W-M.l-M.r)/n, ch = Math.max(24, Math.min(34, cw*.72)), H = M.t + n*ch + M.b;
  svg.attr('viewBox', `0 0 ${W} ${H}`);
  const cel = passos.flatMap(sb => passos.map(dc => ({dc, sb, v: variacao2(s, dc, sb)})));
  const m = d3.max(cel, d => Math.abs(d.v)) || 1;
  const cor = v => v <= -.6*m ? 'var(--div-pos-2)' : v <= -.2*m ? 'var(--div-pos-1)' : v < .2*m ? 'var(--div-0)' : v < .6*m ? 'var(--div-neg-1)' : 'var(--div-neg-2)';
  const xi = dc => M.l + (dc+200)/50*cw, yi = sb => M.t + (200-sb)/50*ch;
  svg.append('text').attr('x', M.l + (W-M.l-M.r)/2).attr('y', 10).attr('text-anchor','middle').attr('font-size', 10.5).attr('fill','var(--ink-2)').text(di ? 'curva de DI (bps): sem efeito no pós-fixado' : 'curva de juros (bps): fecha ← → abre');
  passos.forEach(dc => svg.append('text').attr('x', xi(dc)+cw/2).attr('y', M.t-6).attr('text-anchor','middle').attr('font-size', 10).attr('fill','var(--ink-3)').text((dc>0?'+':'')+dc));
  passos.forEach(sb => svg.append('text').attr('x', M.l-6).attr('y', yi(sb)+ch/2+3.5).attr('text-anchor','end').attr('font-size', 10).attr('fill','var(--ink-3)').text((estreito ? '' : 'spread ')+(sb>0?'+':'')+sb));
  const g = svg.append('g').selectAll('g').data(cel).join('g').attr('transform', d => `translate(${xi(d.dc)},${yi(d.sb)})`).style('cursor','pointer');
  g.append('rect').attr('x', 1).attr('y', 1).attr('width', cw-2).attr('height', ch-2).attr('rx', 3).attr('fill', d => cor(d.v));
  g.append('text').attr('x', cw/2).attr('y', ch/2+3.5).attr('text-anchor','middle').attr('font-size', estreito ? 9 : 10).style('font-variant-numeric','tabular-nums')
    .attr('fill', d => Math.abs(d.v) >= .6*m ? '#fff' : 'var(--ink)').text(d => sinal(d.v, 1));
  g.on('mouseenter', (e,d) => mostrar(e, '<b>Curva '+fmtBps(d.dc)+' · spread '+fmtBps(d.sb)+'</b>'+linha('Variação do PU', sinal(d.v,2)+'%')+linha('PU', 'R$ '+fmt(s.pu*(1+d.v/100),2))+'<br><span class="fraco">clique para aplicar</span>'))
   .on('mousemove', mover).on('mouseleave', esconder).on('click', (e,d) => { esconder(); definirDuplo(d.dc, d.sb); });
  // marcador da combinação escolhida (posição contínua, mesmo fora da grade de 50 bps)
  const dcA = di ? 0 : choqueC, sbA = +choque.value || 0;
  if (Math.abs(dcA) <= 225 && Math.abs(sbA) <= 225) svg.append('rect').attr('x', xi(dcA)+1).attr('y', yi(sbA)+1).attr('width', cw-2).attr('height', ch-2).attr('rx', 3)
    .attr('fill','none').attr('stroke','var(--ink)').attr('stroke-width', 2.5).style('pointer-events','none');
  document.getElementById('mapaNota').textContent = di ? 'No DI+ as colunas são iguais: o choque de curva não altera o preço.' :
    'Leitura: a diagonal que desce da esquerda para a direita junta combinações com o mesmo choque total na taxa (por exemplo, curva −200 com spread +200); ao longo dela o preço quase não muda, e a pequena diferença é o cruzamento.';
}
function selecionar(c){ if (![...sel.options].some(o => o.value===c)) return false; sel.value=c; estadoDI(); atualizarSim(); return true; }
sel.addEventListener('change', () => { estadoDI(); atualizarSim(); if (window.abrirAtivo) abrirAtivo(sel.value, 'simulador'); });
document.getElementById('simFicha').onclick = () => abrirAtivo(sel.value);
regua.addEventListener('input', () => definir(+regua.value, 'regua'));
choque.addEventListener('input', () => definir(+choque.value || 0, 'campo'));
reguaC.addEventListener('input', () => definirCurva(+reguaC.value, 'regua'));
campoC.addEventListener('input', () => definirCurva(+campoC.value || 0, 'campo'));
// − e +: 25 bps por clique na curva ou no spread
document.querySelectorAll('.choque-exato .passo').forEach(b => b.addEventListener('click', () => { const d = +b.dataset.d; if (b.dataset.alvo==='curva') definirCurva(choqueC + d, 'botao'); else definir((+choque.value||0) + d, 'botao'); }));
addEventListener('resize', () => { clearTimeout(window._rsim); window._rsim = setTimeout(() => { calcular(); desenharMapaChoques(); }, 150); });
if (sel.options.length) { sel.value = sel.options[0].value; estadoDI(); definir(100, 'inicio'); }

// ---------- tabela: ordenar e abrir no simulador ----------
(function(){
  const tab = document.getElementById('tab'), linhas = [...tab.tBodies[0].rows];
  const fq = document.getElementById('fBusca'), fs = document.getElementById('segTabela'), fc = document.getElementById('fClasse'), ff = document.getElementById('fFaixa'), fx = document.getElementById('fFora'), info = document.getElementById('fInfo');
  const semA = t => String(t||'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
  function filtrar(){
    const q = semA(fq.value).trim(); let n = 0;
    linhas.forEach(tr => { const dp = tr.dataset.dp;
      const ok = (!fs.value || tr.dataset.segmento===fs.value) && (!fc.value || tr.dataset.cls===fc.value) && (!ff.value || tr.dataset.faixa===ff.value)
        && (!fx.checked || (dp!=='' && Math.abs(+dp) >= 1.5)) && (!q || semA(tr.dataset.busca).includes(q));
      tr.hidden = !ok; if (ok) n++; });
    info.textContent = n===linhas.length ? n+' séries' : n+' de '+linhas.length+' séries';
    document.getElementById('tabVazia').hidden = n > 0;
    document.getElementById('fLimpar').hidden = !(fq.value || fs.value || fc.value || ff.value || fx.checked);
  }
  const limpar = () => { fq.value = ''; fs.value = ''; fc.value = ''; ff.value = ''; fx.checked = false; filtrar(); };
  document.getElementById('fLimpar').onclick = limpar; document.getElementById('fLimpar2').onclick = limpar;
  tab.tBodies[0].addEventListener('keydown', e => { const tr = e.target.closest('tr[data-codigo]'); if (tr && e.key==='Enter') abrirAtivo(tr.dataset.codigo); });
  [fs, fc, ff, fx].forEach(e => e.addEventListener('change', filtrar)); fq.addEventListener('input', filtrar); filtrar();
  const bc = document.getElementById('fColunas');
  bc.onclick = () => { const on = tab.classList.toggle('mostrar-extra'); bc.textContent = on ? 'Menos colunas' : 'Mais colunas'; bc.setAttribute('aria-pressed', on); };
})();
document.querySelectorAll('#tab th').forEach((th, i) => th.addEventListener('click', () => {
  const corpo = document.querySelector('#tab tbody'), linhas = [...corpo.rows], asc = th.dataset.asc !== '1'; th.dataset.asc = asc?'1':'0';
  const val = r => { const t = r.cells[i].dataset.v ?? r.cells[i].textContent; const n = parseFloat(t); return isNaN(n) ? t : n; };
  linhas.sort((a,b) => { const x=val(a), y=val(b); return (x>y?1:x<y?-1:0)*(asc?1:-1); }).forEach(r => corpo.appendChild(r));
}));

// ---------- CRI e CRA (carregados sob demanda) ----------
let _cri = null;
window.carregarCri = () => _cri || (_cri = fetch('/grafo-credito/cri_cra.json', {cache:'no-cache'}).then(r => r.json()));
(function(){
  const sec = document.getElementById('crisec'); if (!sec) return;
  const fT = document.getElementById('criTipo'), fS = document.getElementById('criSit'), fL = document.getElementById('criLastro'), fQ = document.getElementById('criBusca'), corpo = document.getElementById('criCorpo'), info = document.getElementById('criInfo');
  let dados = [];
  const semA = t => String(t||'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
  function render(){
    const q = semA(fQ.value);
    const r = dados.filter(x => (!fT.value || x.t===fT.value) && (!fS.value || x.st===fS.value) && (!fL.value || x.lg===fL.value)
      && (!q || semA([x.c,x.i,x.s,x.lg,x.tl,x.dv.map(d=>(D.nomes_cnpj[d[0]]||d[0])).join(' ')].join(' ')).includes(q)));
    info.textContent = r.length+' séries/classes · '+r.filter(x=>x.st==='Em atraso').length+' em atraso';
    corpo.innerHTML = r.slice(0, 300).map(x => '<tr><td class="t">'+x.t+'</td><td class="t">'+x.c+'</td><td class="t">'+x.s+'</td><td class="t">'+x.cl+'</td><td class="t">'+(x.st==='Em atraso'?'<span class="selo hy">em atraso</span>':x.st)+'</td><td class="t">'+(x.r||'–')+'</td><td class="t">'+(x.v||'')+'</td><td class="t">'+(x.lg||'–')+'</td><td>'+(x.ltv==null?'–':fmt(x.ltv,0)+'%')+'</td><td>'+(x.in==null?'–':fmt(x.in,1)+'%')+'</td><td class="t">'+(x.rt||'–')+'</td><td class="t pequeno">'+x.dv.map(d => (D.nomes_cnpj[d[0]] ? '<b>'+D.nomes_cnpj[d[0]]+'</b>' : d[0])+' ('+d[1]+')').join('; ')+'</td></tr>').join('');
  }
  carregarCri().then(cc => { dados = cc;
    [...new Set(cc.map(x=>x.lg).filter(Boolean))].sort().forEach(v => { const o = document.createElement('option'); o.value=v; o.textContent=v; fL.appendChild(o); });
    [fT,fS,fL].forEach(e => e.onchange = render); fQ.oninput = render; render(); });
})();

// ---------- navegação: abas, ficha lateral, tema, atalhos e vistos recentemente ----------
const VISTAS = ['inicio','mapa','valor','ativos','simulador','cri','metodo'];
const ALIAS = {desvios:'valor', tabela:'ativos', crisec:'cri', busca:'inicio', ativo:'inicio'};
let vistaAtual = null;
function irPara(v, o={}){
  v = ALIAS[v] || v; if (!VISTAS.includes(v)) v = 'inicio';
  const mudou = v !== vistaAtual; vistaAtual = v;
  document.querySelectorAll('.vista').forEach(sec => sec.hidden = sec.id !== 'v-'+v);
  document.querySelectorAll('.abas a').forEach(a => a.setAttribute('aria-current', a.dataset.vista===v ? 'page' : 'false'));
  if (location.hash !== '#'+v) history[o.substituir ? 'replaceState' : 'pushState'](o.substituir ? history.state : null, '', location.pathname + location.search + '#' + v);
  if (v==='valor') desenharDesvio(classeAtual);
  if (v==='simulador') { calcular(); desenharMapaChoques(); }
  if (mudou && !o.manterRolagem) window.scrollTo({top:0});
  const ab = document.querySelector('.abas a[data-vista="'+v+'"]'); if (ab && ab.scrollIntoView) ab.scrollIntoView({block:'nearest', inline:'nearest'});
}
window.irPara = irPara;
document.addEventListener('click', e => { const a = e.target.closest('[data-vista]'); if (!a) return; e.preventDefault(); irPara(a.dataset.vista); });

// ficha lateral: abre por cima em telas estreitas e encaixada ao lado a partir de 1280 px; Voltar do navegador fecha
const gav = document.getElementById('gaveta'), gavCab = document.getElementById('gavCab'), gavAbas = document.getElementById('gavAbas'), gavCorpo = document.getElementById('gavCorpo');
const preferida = {ativo:'resumo', emissor:'series'};
let gavFoco = null, gavEmpilhou = false;
const gavAberta = () => document.body.classList.contains('gaveta-aberta');
function definirParam(k, v, origem){
  const u = new URL(location.href), tinha = u.searchParams.has('ativo') || u.searchParams.has('emissor');
  u.searchParams.delete('ativo'); u.searchParams.delete('emissor'); u.searchParams.set(k, v);
  const url = u.pathname + u.search + u.hash;
  if (tinha || origem==='url') history.replaceState(history.state, '', url);
  else { history.pushState({gaveta:1}, '', url); gavEmpilhou = true; }
}
function abrirGaveta(tipo, cab, abas){
  if (!gavAberta()) gavFoco = document.activeElement;
  gavCab.innerHTML = cab;
  gavAbas.innerHTML = abas.map(a => '<button role="tab" data-aba="'+a.id+'">'+a.rotulo+'</button>').join('');
  gavCorpo.innerHTML = abas.map(a => '<div role="tabpanel" data-painel="'+a.id+'">'+a.html+'</div>').join('');
  const mostrarAba = id => { preferida[tipo] = id;
    gavAbas.querySelectorAll('button').forEach(b => b.setAttribute('aria-selected', b.dataset.aba===id));
    gavCorpo.querySelectorAll('[data-painel]').forEach(pn => pn.hidden = pn.dataset.painel!==id); gavCorpo.scrollTop = 0;
    const b = gavAbas.querySelector('[data-aba="'+id+'"]'); if (b) b.scrollIntoView({block:'nearest', inline:'nearest'}); };
  gavAbas.querySelectorAll('button').forEach(b => b.onclick = () => mostrarAba(b.dataset.aba));
  mostrarAba(abas.some(a => a.id===preferida[tipo]) ? preferida[tipo] : abas[0].id);
  gav.hidden = false; gav.setAttribute('aria-modal', innerWidth < 1280 ? 'true' : 'false');
  requestAnimationFrame(() => document.body.classList.add('gaveta-aberta'));
  document.getElementById('gavFechar').focus({preventScroll:true});
  return mostrarAba;
}
function fecharGaveta(viaHistorico){
  if (!gavAberta()) return;
  if (!viaHistorico && gavEmpilhou && history.state && history.state.gaveta) { gavEmpilhou = false; history.back(); return; }
  document.body.classList.remove('gaveta-aberta'); gavEmpilhou = false;
  setTimeout(() => { if (!gavAberta()) gav.hidden = true; }, 280);
  const u = new URL(location.href);
  if (u.searchParams.has('ativo') || u.searchParams.has('emissor')) { u.searchParams.delete('ativo'); u.searchParams.delete('emissor'); history.replaceState(null, '', u.pathname + u.search + u.hash); }
  if (gavFoco && gavFoco.focus && document.contains(gavFoco)) gavFoco.focus({preventScroll:true});
}
window.fecharGaveta = fecharGaveta;
document.getElementById('gavFechar').onclick = () => fecharGaveta();
document.getElementById('fundo').onclick = () => fecharGaveta();
function sincronizarUrl(){
  const q = new URLSearchParams(location.search);
  if (q.get('ativo') && D.ativos[q.get('ativo')]) abrirAtivo(q.get('ativo'), 'url');
  else if (q.get('emissor')) abrirEmissor(q.get('emissor'), 'url');
  else fecharGaveta(true);
}
addEventListener('popstate', () => { irPara(location.hash.slice(1), {substituir:true}); sincronizarUrl(); });
document.addEventListener('keydown', e => {
  const digitando = /INPUT|TEXTAREA|SELECT/.test((document.activeElement||{}).tagName||'');
  if (e.key==='Escape' && gavAberta() && !(digitando && document.activeElement.id==='busca' && document.getElementById('resultados').style.display==='block')) fecharGaveta();
  else if (e.key==='/' && !digitando) { e.preventDefault(); document.getElementById('busca').focus(); }
});

// tema claro ou escuro: botão do cabeçalho do site (topo())

// vistos recentemente: ponto de retorno na visão geral
const CHAVE_RECENTES = 'gc_recentes';
function lerRecentes(){ try { return JSON.parse(localStorage.getItem(CHAVE_RECENTES) || '[]').filter(c => D.ativos[c]); } catch(e) { return []; } }
function lembrar(cod){ try { localStorage.setItem(CHAVE_RECENTES, JSON.stringify([cod, ...lerRecentes().filter(c => c!==cod)].slice(0, 6))); } catch(e) {} mostrarRecentes(); }
function mostrarRecentes(){
  const r = lerRecentes(), box = document.getElementById('recentes'); if (!box) return;
  box.hidden = !r.length;
  document.getElementById('recentesLista').innerHTML = r.map(c => '<button class="chip" data-cod="'+c+'"><b>'+c+'</b> <span class="fraco">'+D.ativos[c].emissor.split(' ').slice(0,2).join(' ')+'</span></button>').join(' ');
  box.querySelectorAll('[data-cod]').forEach(b => b.onclick = () => abrirAtivo(b.dataset.cod));
}

// ---------- busca e ficha do ativo ----------
(function(){
  const sem = t => String(t||'').normalize('NFD').replace(/[̀-ͯ]/g,'').toLowerCase();
  const A = D.ativos;
  // índice: séries, emissores e grupos, com texto normalizado para busca tolerante (código, nome, grupo, segmento, ISIN)
  const idx = [];
  Object.values(A).forEach(a => idx.push({tipo:'serie', chave:a.codigo, rotulo:a.codigo, sub:a.emissor+' · '+(D.segmentos[a.segmento]||a.segmento), texto:sem([a.codigo,a.isin,a.emissor,a.grupo,a.segmento,a.indexador].join(' '))}));
  const emis = {}; Object.values(A).forEach(a => { (emis[a.cnpj] = emis[a.cnpj] || {cnpj:a.cnpj, nome:a.emissor, grupo:a.grupo, segmento:a.segmento, n:0}).n++; });
  Object.values(emis).forEach(e => idx.push({tipo:'emissor', chave:e.cnpj, rotulo:e.nome, sub:e.n+' séries · '+e.grupo, texto:sem([e.nome,e.cnpj,e.grupo].join(' '))}));
  const grs = {}; Object.values(A).forEach(a => { const k = a.segmento+'|'+a.grupo; (grs[k] = grs[k] || {k, grupo:a.grupo, segmento:a.segmento, n:0}).n++; });
  Object.values(grs).filter(g => !g.grupo.startsWith('Isolada')).forEach(g => idx.push({tipo:'grupo', chave:g.k, rotulo:g.grupo, sub:(D.segmentos[g.segmento]||g.segmento)+' · '+g.n+' séries', texto:sem([g.grupo,g.segmento].join(' '))}));

  const caixa = document.getElementById('busca'), lista = document.getElementById('resultados');
  let atual = [], foco = -1;
  function buscar(q){
    const toks = sem(q).split(/\s+/).filter(Boolean); if (!toks.length) return [];
    const peso = {serie:0, emissor:1, grupo:2, cri:3};
    return idx.filter(i => toks.every(t => i.texto.includes(t)))
      .map(i => ({...i, s: (sem(i.rotulo).startsWith(toks[0]) ? 0 : 1)*10 + peso[i.tipo] + (sem(i.chave)===toks.join('') ? -20 : 0)}))
      .sort((a,b) => a.s-b.s || a.rotulo.localeCompare(b.rotulo)).slice(0, 12);
  }
  function mostrarLista(){
    lista.innerHTML = atual.map((r,i) => '<li class="'+(i===foco?'foco':'')+'" data-i="'+i+'"><span class="selo">'+({serie:'série',emissor:'emissor',grupo:'grupo',cri:'CRI/CRA'})[r.tipo]+'</span> <b>'+r.rotulo+'</b> <span class="fraco">'+r.sub+'</span></li>').join('');
    lista.style.display = atual.length ? 'block' : 'none';
    lista.querySelectorAll('li').forEach(li => li.onmousedown = e => { e.preventDefault(); escolher(atual[+li.dataset.i]); });
  }
  function escolher(r){
    lista.style.display = 'none'; caixa.value = ''; caixa.blur();
    if (r.tipo==='serie') abrirAtivo(r.chave);
    else if (r.tipo==='emissor') abrirEmissor(r.chave);
    else if (r.tipo==='cri') { irPara('cri'); const q = document.getElementById('criBusca'); q.value = r.chave; q.dispatchEvent(new Event('input')); }
    else { irPara('mapa'); window.mapa && window.mapa.abrirGrupo(r.chave); }
  }
  carregarCri().then(cc => cc.forEach(x => idx.push({tipo:'cri', chave:x.c, rotulo:x.c, sub:x.t+' · '+x.s+' · '+(x.lg||''), texto:sem([x.c,x.i,x.s,x.t,x.lg].join(' '))})));
  caixa.addEventListener('input', () => { atual = buscar(caixa.value); foco = -1; mostrarLista(); });
  caixa.addEventListener('keydown', e => {
    if (e.key==='ArrowDown') { foco = Math.min(foco+1, atual.length-1); mostrarLista(); e.preventDefault(); }
    else if (e.key==='ArrowUp') { foco = Math.max(foco-1, 0); mostrarLista(); e.preventDefault(); }
    else if (e.key==='Enter' && atual.length) { escolher(atual[Math.max(foco,0)]); }
    else if (e.key==='Escape') { lista.style.display='none'; }
  });
  caixa.addEventListener('blur', () => setTimeout(() => lista.style.display='none', 150));

  // ficha do ativo
  const fmtv = (v,c=0,suf='') => v==null||isNaN(v) ? '–' : fmt(v,c)+suf;
  const cel = (rot, val, nota, k) => '<div><small>'+rot+(k?infoBtn(k):'')+'</small><b>'+val+'</b>'+(nota?'<em>'+nota+'</em>':'')+'</div>';
  const dtBR = v => v ? v.slice(8,10)+'/'+v.slice(5,7)+'/'+v.slice(0,4) : '–';
  const esc = t => String(t ?? '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/"/g,'&quot;');
  const nomeSegA = x => D.segmentos[x] || x;
  const liSerie = x => '<li tabindex="0" data-cod="'+x.codigo+'"><span><span class="marca" style="background:'+corDesvio(x.dp)+'"></span><b>'+x.codigo+'</b> <span class="fraco">'+esc(x.indexador||'')+' · vence '+dtBR(x.vencimento)+'</span></span><b>'+(x.desvio==null?'–':sinal(x.desvio)+' bps')+'</b></li>';
  function htmlDocs(docs){
    const selo = j => !j ? '' : ' <span class="selo" title="classificação JEV, confiança '+j.confianca+'">'+(j.impacto==='negativo'?'▼ ':j.impacto==='positivo'?'▲ ':'')+j.evento.replace(/_/g,' ')+(j.status==='a_revisar'?' · a revisar':'')+'</span>';
    const item = d => '<li><span>'+(d.data||'')+'</span><a href="'+esc(d.url)+'" target="_blank" rel="noopener">'+esc(d.titulo)+'</a> <span class="fraco">'+esc(d.fonte)+'</span>'+selo(d.jev)+'</li>';
    const bloco = (titulo, tipos) => { const it = docs.filter(d => tipos.includes(d.tipo)).map(item); return it.length ? '<div><h4>'+titulo+'</h4><ul>'+it.join('')+'</ul></div>' : ''; };
    return docs.length ? '<div class="ficha-grade">'+bloco('Fatos relevantes',['fato_relevante'])+bloco('Comunicados e avisos',['comunicado','aviso_debenturistas'])+bloco('Escrituras',['escritura'])+bloco('Notícias',['noticia'])+bloco('Análises',['analise'])+'</div>'
      : '<p class="fraco pequeno">Sem documentos públicos indexados ainda para este emissor.</p>';
  }
  function htmlFund(cnpj){
    const fu = D.fundamentos[cnpj]; if (!fu) return '<p class="fraco pequeno">Emissor sem demonstrações na CVM (não registrado ou sem DFP recente).</p>';
    const bi = v => v==null ? '–' : 'R$ '+fmt(v/1e9,2)+' bi';
    return '<p class="pequeno muted" style="margin:0">CVM, exercício '+fu.exercicio.slice(0,4)+'</p><div class="ativo-grade">'
      + cel('Dívida líquida / EBITDA', fu.dl_ebitda==null?'–':fmt(fu.dl_ebitda,2)+'x', '', 'dl_ebitda') + cel('EBITDA / despesa financeira', fu.cobertura_juros==null?'–':fmt(fu.cobertura_juros,2)+'x', '', 'cobertura')
      + cel('Receita', bi(fu.receita)) + cel('EBITDA', bi(fu.ebitda)) + cel('Dívida líquida', bi(fu.divida_liquida)) + cel('Lucro líquido', bi(fu.lucro_liquido)) + '</div>';
  }
  function preencherCri(cnpj){
    carregarCri().then(cc => { const meus = cc.filter(x => x.dv.some(d => d[0]===cnpj)); const box = gavCorpo.querySelector('.criBox'); if (!box || !meus.length) return;
      box.innerHTML = '<h3>Exposição em CRI e CRA (devedor ou cedente)</h3><div class="tabela"><table><thead><tr><th class="t">Tipo</th><th class="t">Código</th><th class="t">Securitizadora</th><th class="t">Situação</th><th class="t">Remuneração</th><th class="t">Vencimento</th><th>Inadimplência</th></tr></thead><tbody>'
        + meus.map(x => '<tr><td class="t">'+x.t+'</td><td class="t">'+x.c+'</td><td class="t">'+x.s+'</td><td class="t">'+x.st+'</td><td class="t">'+(x.r||'–')+'</td><td class="t">'+(x.v||'')+'</td><td>'+(x.in==null?'–':fmt(x.in,1)+'%')+'</td></tr>').join('') + '</tbody></table></div>'; });
  }
  const ligarCods = () => gavCorpo.querySelectorAll('[data-cod]').forEach(el => { el.onclick = () => abrirAtivo(el.dataset.cod); el.onkeydown = e => { if (e.key==='Enter') abrirAtivo(el.dataset.cod); }; });
  const estreita = () => innerWidth < 1280;

  // a seleção de uma série vale para o site inteiro: simulador, tabela, desvios e mapa
  function sincronizar(cod, origem){
    const a = A[cod]; window.ativoSel = cod;
    if (origem !== 'simulador') selecionar(cod);
    document.querySelectorAll('#tab tbody tr').forEach(tr => tr.classList.toggle('sel', tr.dataset.codigo===cod));
    const cls = a.classe==='DI+' ? 'DI+' : 'IPCA+';
    if (cls !== classeAtual) document.querySelectorAll('[data-classe]').forEach(b => b.classList.toggle('ativo', b.dataset.classe===cls));
    desenharDesvio(cls);
    if (window.mapa) { if (origem !== 'mapa') window.mapa.focar(cod); else window.mapa.marcar(); }
  }

  window.abrirAtivo = function(cod, origem){
    const a = A[cod]; if (!a) return;
    sincronizar(cod, origem);
    if (origem === 'simulador') return;
    if (!DET) {  // detalhe ainda chegando: abre a ficha com aviso e completa quando o arquivo chega
      abrirGaveta('ativo', '<div class="kicker">'+esc(nomeSegA(a.segmento))+'</div><h2 id="gavTitulo">'+a.codigo+'<small>'+esc(a.emissor)+'</small></h2>', [{id:'resumo', rotulo:'Resumo', html:'<p class="carregando">Carregando negócios, agenda e documentos…</p>'}]);
      carregarDetalhe().then(() => abrirAtivo(cod, origem==='url' ? 'url' : 'detalhe'));
      return;
    }
    definirParam('ativo', cod, origem); lembrar(cod);
    const mesmos = Object.values(A).filter(x => x.segmento===a.segmento && x.classe===a.classe && x.spread!=null);
    const ord = mesmos.map(x=>x.spread).sort((x,y)=>x-y);
    const med = ord.length ? ord[Math.floor(ord.length/2)] : null;
    const pct = ord.length && a.spread!=null ? Math.round(100*ord.filter(v=>v<=a.spread).length/ord.length) : null;
    const pares = (a.pares||'').split(' ').filter(Boolean).map(c => A[c]).filter(Boolean);
    const rotSpread = a.classe==='DI+' ? 'Spread sobre o CDI' : 'Spread comparável';
    const bA = baseSerie(a), bPares = baseGrupo(pares), bSeg = baseGrupo(mesmos);
    const docs = (DET.docs[a.cnpj]||[]).slice(0, 8);
    const hist = a.hist || [];
    const P = DET.ponta[cod] || {};
    const dt = v => !v ? '–' : EN ? MESES_EN[+v.slice(5,7)]+' '+(+v.slice(8,10))+', '+v.slice(0,4) : v.slice(8,10)+'/'+v.slice(5,7)+'/'+v.slice(0,4);
    const txt = v => { if (v==null) return '–'; const k = P.tipo || ''; return k==='IPCA_MAIS' ? 'IPCA + '+fmt(v,2)+'%' : k==='DI_MAIS' ? 'DI + '+fmt(v,2)+'%' : k==='PCT_DI' ? fmt(v,2)+'% do DI' : fmt(v,2)+'%'; };
    const anosAte = v => v ? (new Date(v) - new Date(P.data||Date.now()))/(365.25*864e5) : null;
    const mi = v => v==null ? '–' : v>=1e9 ? 'R$ '+fmt(v/1e9,2)+' bi' : 'R$ '+fmt(v/1e6,1)+' mi';
    const ultNeg = (P.negocios||[])[0];
    const tit = v => !v ? '–' : v.toLowerCase().replace(/(^|[\s(])([a-zà-ú])/g, (m,p1,p2) => p1+p2.toUpperCase()).replace(/(S\/A|S\.A\.?|Dtvm|Ltda\.?|Cv|Btg)/gi, m => m.toUpperCase());
    const amortTxt = !P.n_amort ? 'no vencimento (bullet)' : P.n_amort===1 ? 'parcela única em '+dt(P.amort[0][0]) : P.n_amort+' parcelas, a próxima em '+dt(P.amort[0][0])+(P.amort[0][1]!=null?' ('+fmt(P.amort[0][1],2)+'%)':'');
    const boleta = !P.data && !P.venc ? '' : '<div class="boleta">'
      + '<div class="linha"><b>'+a.codigo+'</b> '+(P.ind!=null?'a <b>'+txt(P.ind)+'</b> na indicativa ANBIMA de '+dt(P.data):'sem taxa indicativa ANBIMA')
      + (ultNeg ? ', último negócio em '+dt(ultNeg[0])+(ultNeg[5]!=null?' a ~<b>'+txt(ultNeg[5])+'</b>':'') : ', sem negócio registrado no SND')
      + '. Emitida a '+(P.texto_emissao||a.indexador||'–')+', vence em <b>'+dt(P.venc)+'</b>'+(anosAte(P.venc)!=null?' ('+fmt(anosAte(P.venc),1)+' anos)':'')
      + ', juros '+(P.juros_per ? (EN ? TD(P.juros_per) : P.juros_per.replace(/al$/,'ais')) : '–')+(P.prox_juros?' (próximo em '+dt(P.prox_juros)+')':'')+', amortização '+amortTxt+'. '
      + (P.incentivada==='S'?'Incentivada (Lei 12.431, isenta para PF).':'Tributada.')+'</div>'
      + '<div class="kpis">'
      + '<div class="kpi"><div class="r">Indicativa ANBIMA'+infoBtn('taxa')+'</div><div class="v">'+txt(P.ind)+'</div><div class="s">'+(P.int_min!=null?'intervalo '+fmt(P.int_min,2)+' a '+fmt(P.int_max,2):'')+'</div></div>'
      + '<div class="kpi"><div class="r">Compra / venda ANBIMA'+infoBtn('compra_venda')+'</div><div class="v">'+(P.compra!=null?fmt(P.compra,2)+' / '+fmt(P.venda,2):'–')+'</div><div class="s">média das taxas informadas</div></div>'
      + '<div class="kpi"><div class="r">Último negócio (SND)'+infoBtn('ultimo_negocio')+'</div><div class="v">'+(ultNeg&&ultNeg[5]!=null?'~'+txt(ultNeg[5]):ultNeg?'R$ '+fmt(ultNeg[3],2):'–')+'</div><div class="s">'+(ultNeg?dt(ultNeg[0])+' · '+ultNeg[2]+' negócios · '+fmt(ultNeg[1],0)+' títulos':'')+'</div></div>'
      + '<div class="kpi"><div class="r">PU indicativo'+infoBtn('pu')+'</div><div class="v">'+(a.pu==null?'–':'R$ '+fmt(a.pu,2))+'</div><div class="s">'+(P.pct_par!=null?fmt(P.pct_par,2)+'% do PU par':'')+'</div></div>'
      + '<div class="kpi"><div class="r">Duration modificada'+infoBtn('dmod')+'</div><div class="v">'+fmtv(a.dmod,2)+'</div><div class="s">'+(a.dmod!=null?'≈ '+fmt(a.dmod,2)+'% do preço por 100 bps':'')+(P.dur!=null?' · Macaulay '+fmt(P.dur,2)+' anos':'')+(P.ntnb?' · NTN-B '+P.ntnb:'')+'</div></div>'
      + '<div class="kpi"><div class="r">Liquidez 180 dias'+infoBtn('liquidez')+'</div><div class="v">'+(P.dias180||0)+' dias</div><div class="s">'+(P.vol180?'volume '+mi(P.vol180):'sem negócios')+'</div></div>'
      + '</div></div>';
    const carac = !P.venc ? '' : '<h3>Características</h3><div class="carac">'
      + [['Emissão / série', (P.emissao||'–')+'ª / '+(P.serie||'–')], ['Data de emissão', dt(P.dt_emissao)], ['Início da rentabilidade', dt(P.inicio_rent)], ['Vencimento', dt(P.venc)],
         ['Remuneração de emissão', P.texto_emissao||a.indexador||'–'], ['Pagamento de juros', (TD(P.juros_per)||'–')+(P.carencia_juros?', desde '+dt(P.carencia_juros):'')], ['Próximo juros', dt(P.prox_juros)],
         ['Amortização', amortTxt], ['Volume emitido'+infoBtn('volume'), mi(P.volume_emitido)], ['Saldo em mercado (aprox.)'+infoBtn('saldo'), P.qtd_mercado&&a.pu?mi(P.qtd_mercado*a.pu):'–'],
         ['Valor nominal (emissão / atual)', P.vne?'R$ '+fmt(P.vne,2)+' / R$ '+fmt(P.vna,2):'–'], ['Garantia'+infoBtn('garantia'), a.garantia||'–'], ['Lei 12.431'+infoBtn('lei12431'), P.incentivada==='S'?'sim':'não'],
         ['Resgate antecipado', P.resgate==='S'?'previsto':P.resgate==='N'?'não previsto':'–'], ['Agente fiduciário', tit(P.fiduciario)], ['Coordenador líder', tit(P.coordenador)], ['ISIN', a.isin||'–']]
        .map(x => '<div><span>'+x[0]+'</span><span>'+x[1]+'</span></div>').join('') + '</div>';
    const negs = ((P.negocios||[]).length ? '<h3>Negócios recentes (SND)</h3><div class="tabela" style="max-height:260px"><table><thead><tr><th class="t">Data</th><th>Negócios</th><th>Títulos</th><th>PU médio (R$)</th><th>% do PU par'+infoBtn('pct_par')+'</th><th>Taxa implícita aprox.'+infoBtn('ultimo_negocio')+'</th></tr></thead><tbody>'
          + P.negocios.map(n => '<tr><td class="t">'+dt(n[0])+'</td><td>'+n[2]+'</td><td>'+fmt(n[1],0)+'</td><td>'+fmtv(n[3],2)+'</td><td>'+fmtv(n[4],2)+'</td><td>'+(n[5]==null?'–':txt(n[5]))+'</td></tr>').join('')
          + '</tbody></table></div><p class="fraco pequeno">Taxa implícita: aproximação pela duration a partir do % do PU par do negócio, ancorada na taxa ANBIMA do mesmo dia quando disponível, senão na taxa de emissão. Inferência, não taxa registrada.</p>' : '');
    const agenda = ((P.agenda||[]).length ? '<h3>Próximos eventos (agenda SND)</h3><div class="tabela" style="max-height:220px"><table><thead><tr><th class="t">Pagamento</th><th class="t">Evento</th><th>Taxa / percentual</th></tr></thead><tbody>'
          + P.agenda.map(e => '<tr><td class="t">'+dt(e[0])+'</td><td class="t">'+e[1]+'</td><td>'+(e[2]&&e[2]!=='-'?fmt(+e[2],4):'–')+'</td></tr>').join('') + '</tbody></table></div>' : '');
    const s = D.series.find(x => x.codigo===cod);
    const outras = Object.values(A).filter(x => x.cnpj===a.cnpj && x.codigo!==cod);
    const valor = '<div class="ativo-grade" style="margin-top:4px">'
      + cel(rotSpread, fmtv(a.spread,0,' bps'), bA, a.classe==='DI+' ? 'spread_di' : 'spread_comp')
      + (a.classe==='IPCA+' ? cel('Z-spread de mercado', fmtv(a.z_mercado,0,' bps'), 'sem gross-up', 'z') + cel('Spread sobre a NTN-B', fmtv(a.spread_ntnb,0,' bps'), 'sem gross-up'+(a.ntnb_ref ? ' · NTN-B '+a.ntnb_ref : ''), 'spread_ntnb') : '')
      + cel('Justo pelos pares', fmtv(a.justo_pares,0,' bps'), pares.length+' pares · '+bPares, 'justo_pares')
      + cel('Ajuste por eventos', a.ajuste ? (a.ajuste>0?'+':'')+fmt(a.ajuste,1)+' bps' : '–', '', 'ajuste')
      + cel('Desvio em relação aos pares', a.desvio==null?'–':sinal(a.desvio)+' bps', (a.dp==null?'':sinal(a.dp,1)+' dp · ')+(a.classe==='DI+'?'sem gross-up':'base comparável, gross-up nas isentas'), 'desvio')
      + cel('Mediana do segmento', fmtv(med,0,' bps'), (pct==null?'':'esta série está no percentil '+pct+' · ')+bSeg, 'mediana')
      + cel('Justo pela regressão', fmtv(a.justo_reg,0,' bps'), a.classe==='DI+' ? 'sem gross-up' : 'regressão sobre o comparável (gross-up nas isentas)', 'justo_reg')
      + '</div>'
      + (a.classe==='IPCA+' ? '<p class="fraco pequeno">'+(a.isenta==='S' ? 'Esta série é isenta: o spread comparável, os pares, a mediana, a regressão e o desvio estão na base com gross-up de 15%, que põe isentas e tributadas na mesma base antes do IR. O Z-spread de mercado e o spread sobre a NTN-B são de mercado, sem gross-up.' : 'Esta série é tributada: o spread comparável dela é o próprio Z-spread de mercado, sem gross-up; os pares isentos entram na comparação com gross-up de 15%.')+'</p>' : '')
      + (hist.length > 1 ? '<h3>Histórico do spread'+(a.classe==='DI+' ? ' sobre o CDI' : ' comparável')+infoBtn('var_hist')+'</h3><p class="fraco pequeno" style="margin-top:-.3rem">'+bA+'</p><svg id="ativoHist" style="width:100%;height:auto;aspect-ratio:4/1"></svg>' : '')
      + '<h3>Pares comparáveis'+infoBtn('justo_pares')+'</h3>'
      + (pares.length ? '<ol class="lista-clicavel">'+pares.map(x => liSerie(x).replace(' · vence ', (x.classe==='DI+' ? '' : x.isenta==='S' ? ' · isenta, com gross-up' : ' · tributada, sem gross-up')+' · vence ')).join('')+'</ol><p class="fraco pequeno">Mesmo segmento, classe e faixa; à direita, o desvio de cada par. O justo é a mediana do spread comparável dos pares: '+bPares+'. Clique para abrir.</p>' : '<p class="fraco pequeno">Sem pares suficientes no mesmo segmento, classe e faixa.</p>')
      + (a.motivos ? '<h3>Eventos que ajustam o justo</h3><p class="pequeno muted">'+a.motivos.split(' | ').join('<br>')+'</p>' : '');
    const mini = !s ? '<p class="fraco pequeno">Série sem preço validado; simulação indisponível.</p>'
      : '<div class="mini-sim"><label for="msR">Choque no spread: <b id="msV"></b></label><input id="msR" type="range" min="-300" max="300" step="5" value="'+(+choque.value||100)+'" aria-label="Choque no spread em bps"><div class="regua-marcas"><span>−300</span><span>0</span><span>+300</span></div>'
        + '<div class="ativo-grade" id="msRes"></div>'
        + '<h3>Choques padrão'+infoBtn('reprec')+'</h3><div class="tabela"><table><thead><tr><th class="t">Choque</th><th>PU (R$)</th><th>Variação</th><th>R$ por título</th></tr></thead><tbody>'
        + [-200,-100,-50,50,100,200].map(b => { const vp = variacao(s,b); return '<tr><td class="t">'+(b>0?'+':'')+b+' bps</td><td>'+fmt(s.pu*(1+vp/100),2)+'</td><td>'+sinal(vp,2)+'%</td><td>'+sinal(s.pu*vp/100,2)+'</td></tr>'; }).join('')
        + '</tbody></table></div><p class="fraco pequeno">Fluxo remanescente reprecificado com a taxa indicativa mais o choque. Duration modificada '+fmt(s.dmod,2)+' (≈ '+fmt(s.dmod,2)+'% do preço por 100 bps)'+(s.convex?', convexidade '+fmt(s.convex,1):'')+'.</p></div>';
    const passos = '<div class="passos"><h3>Próximos passos</h3><ol class="lista-clicavel">'
      + (s ? '<li tabindex="0" data-passo="simular"><span>Simular abertura ou fechamento do spread</span><span>→</span></li>' : '')
      + (pares.length ? '<li tabindex="0" data-passo="par"><span>Comparar com o par mais próximo: '+pares[0].codigo+' ('+esc(pares[0].emissor)+')</span><span>→</span></li>' : '')
      + '<li tabindex="0" data-passo="emissor"><span>Ver o emissor: '+(outras.length ? outras.length+' outras séries, ' : '')+'documentos e fundamentos</span><span>→</span></li>'
      + '<li tabindex="0" data-passo="segmento"><span>Comparar com o segmento '+esc(nomeSegA(a.segmento))+' em Valor relativo</span><span>→</span></li>'
      + '<li tabindex="0" data-passo="mapa"><span>Ver no mapa, dentro do grupo de risco</span><span>→</span></li>'
      + '</ol></div>';
    const emissorHtml = '<h3>'+esc(a.emissor)+'</h3>'+htmlFund(a.cnpj)+'<div class="criBox"></div>'
      + (a.clausulas ? '<h3>Escritura</h3><p class="pequeno muted">'+a.clausulas+'</p>' : '')
      + (outras.length ? '<h3>Outras séries do emissor</h3><ol class="lista-clicavel">'+outras.map(liSerie).join('')+'</ol>' : '')
      + '<h3>Documentos do emissor</h3>'+htmlDocs(DET.docs[a.cnpj]||[]);
    const cab = '<div class="kicker">'+esc(nomeSegA(a.segmento))+' · '+esc(a.grupo)+'</div>'
      + '<h2 id="gavTitulo">'+a.codigo+(a.faixa==='high_yield'?' <span class="selo hy">high yield</span>'+infoBtn('hy'):'')+'<small>'+esc(a.emissor)+'</small></h2>'
      + '<p class="linha-info">'+[a.indexador, 'vence '+dtBR(a.vencimento), a.isenta==='S'?'incentivada (isenta)':'tributada', 'garantia '+(a.garantia||'–')].filter(Boolean).join(' · ')+(a.motivo_faixa?'<br>'+esc(a.motivo_faixa):'')+'</p>'
      + '<div class="gav-acoes">'+(s?'<button data-acao="sim">Simular no painel</button>':'')+'<button data-acao="mapa">Ver no mapa</button><button data-acao="link">Copiar link</button></div>';
    const mostrarAba = abrirGaveta('ativo', cab, [
      {id:'resumo', rotulo:'Resumo', html: (boleta || '<p class="fraco pequeno">Sem dados de mercado para esta série.</p>') + carac + passos},
      {id:'valor', rotulo:'Valor relativo', html: valor + passos},
      {id:'simular', rotulo:'Simulação', html: mini + passos},
      {id:'mercado', rotulo:'Negócios e agenda', html: (negs + agenda) || '<p class="fraco pequeno">Sem negócios nem eventos futuros registrados no SND.</p>'},
      {id:'emissor', rotulo:'Emissor', html: emissorHtml}]);
    ligarCods(); preencherCri(a.cnpj);
    const acoes = {
      simular: () => mostrarAba('simular'),
      par: () => abrirAtivo(pares[0].codigo),
      emissor: () => mostrarAba('emissor'),
      segmento: () => { const sd = document.getElementById('segDesvio'); if ([...sd.options].some(o => o.value===a.segmento)) sd.value = a.segmento; if (estreita()) fecharGaveta(); irPara('valor'); },
      mapa: () => { if (estreita()) fecharGaveta(); irPara('mapa'); window.mapa && window.mapa.focar(cod); },
      sim: () => { if (estreita()) fecharGaveta(); irPara('simulador'); selecionar(cod); },
      link: b => { if (navigator.clipboard) navigator.clipboard.writeText(location.href).then(() => { b.textContent = 'Link copiado'; setTimeout(() => b.textContent = 'Copiar link', 1600); }); }
    };
    gavCorpo.querySelectorAll('[data-passo]').forEach(li => { const f = () => acoes[li.dataset.passo](li); li.onclick = f; li.onkeydown = e => { if (e.key==='Enter') f(); }; });
    gavCab.querySelectorAll('[data-acao]').forEach(b => b.onclick = () => acoes[b.dataset.acao](b));
    if (s) { const r = document.getElementById('msR'), v = document.getElementById('msV'), res = document.getElementById('msRes');
      const upd = () => { const b = +r.value, vp = variacao(s, b); v.textContent = (b>0?'+':'')+b+' bps';
        res.innerHTML = cel('PU hoje', 'R$ '+fmt(s.pu,2), 'a '+txtTaxa(s, s.taxa), 'pu') + cel('PU após o choque', 'R$ '+fmt(s.pu*(1+vp/100),2), 'a '+txtTaxa(s, s.taxa+b/100), 'reprec')
          + cel('Variação do preço', sinal(vp,2)+'%', (vp<0?'− ':'+ ')+'R$ '+fmt(Math.abs(s.pu*vp/100),2)+' por título', 'reprec') + cel('Só duration', sinal(-s.dmod*b/100,2)+'%', 'a diferença é a convexidade', 'so_dur'); };
      r.oninput = upd; upd(); }
    if (hist.length > 1) {
      const sv = d3.select('#ativoHist'), W = 480, H = 120, M = {t:10,r:14,b:22,l:40}; sv.attr('viewBox', `0 0 ${W} ${H}`);
      const x = d3.scalePoint().domain(hist.map(h=>h[0])).range([M.l, W-M.r]), y = d3.scaleLinear().domain(d3.extent(hist, h=>h[1])).nice().range([H-M.b, M.t]);
      y.ticks(3).forEach(t => { sv.append('line').attr('x1',M.l).attr('x2',W-M.r).attr('y1',y(t)).attr('y2',y(t)).attr('stroke','var(--line)'); sv.append('text').attr('x',M.l-6).attr('y',y(t)+3).attr('text-anchor','end').attr('font-size',10).attr('fill','var(--ink-3)').text(fmt(t,0)); });
      const passo = Math.ceil(hist.length/6);
      hist.forEach((h,i) => { if (i % passo === 0 || i===hist.length-1) sv.append('text').attr('x',x(h[0])).attr('y',H-6).attr('text-anchor','middle').attr('font-size',10).attr('fill','var(--ink-3)').text(h[0].slice(8,10)+'/'+h[0].slice(5,7)); });
      sv.append('path').attr('d', d3.line().x(h=>x(h[0])).y(h=>y(h[1]))(hist)).attr('fill','none').attr('stroke','var(--ink)').attr('stroke-width',2);
      sv.selectAll('circle').data(hist).join('circle').attr('cx',h=>x(h[0])).attr('cy',h=>y(h[1])).attr('r',3.5).attr('fill','var(--ink)')
        .on('mouseenter',(e,h)=>mostrar(e,'<b>'+dtBR(h[0])+'</b>'+linha('Spread',fmt(h[1],0)+' bps'))).on('mousemove',mover).on('mouseleave',esconder);
    }
  };

  window.abrirEmissor = function(cnpj, origem){
    const minhas = Object.values(A).filter(a => a.cnpj===cnpj); if (!minhas.length) return;
    if (!DET) { carregarDetalhe().then(() => abrirEmissor(cnpj, origem)); return; }
    const e0 = minhas[0], n = window.mapa && window.mapa.emissor(cnpj);
    if (origem !== 'mapa' && origem !== 'url' && n) window.mapa.abrirGrupo(n.grupo);
    definirParam('emissor', cnpj, origem);
    const cab = '<div class="kicker">'+esc(nomeSegA(e0.segmento))+' · '+esc(e0.grupo)+'</div>'
      + '<h2 id="gavTitulo">'+esc(e0.emissor)+'<small>CNPJ '+cnpj.replace(/^(\d{2})(\d{3})(\d{3})(\d{4})(\d{2})$/,'$1.$2.$3/$4-$5')+'</small></h2>'
      + (n && n.detalhe ? '<p class="linha-info">'+esc(n.detalhe)+'</p>' : '')
      + '<div class="gav-acoes"><button data-acao="mapa">Ver no mapa</button></div>';
    const ordem = [...minhas].sort((x,y) => (y.dp ?? -99) - (x.dp ?? -99));
    abrirGaveta('emissor', cab, [
      {id:'series', rotulo:'Emissões ('+minhas.length+')', html: '<p class="pequeno muted" style="margin-top:0">Ordenadas pelo desvio em relação aos pares. Clique numa série para abrir a ficha.</p><ol class="lista-clicavel">'+ordem.map(liSerie).join('')+'</ol>'},
      {id:'docs', rotulo:'Documentos', html: htmlDocs(DET.docs[cnpj]||[])},
      {id:'fund', rotulo:'Fundamentos', html: htmlFund(cnpj)+'<div class="criBox"></div>'}]);
    ligarCods(); preencherCri(cnpj);
    gavCab.querySelector('[data-acao="mapa"]').onclick = () => { if (estreita()) fecharGaveta(); irPara('mapa'); if (n) window.mapa.abrirGrupo(n.grupo); };
  };
  // cliques nas linhas da tabela abrem a ficha
  document.querySelectorAll('tbody tr[data-codigo]').forEach(tr => tr.onclick = () => abrirAtivo(tr.dataset.codigo));
})();

// ---------- visão geral: maiores desvios (faixa principal) ----------
(function(){
  const base = D.desvios.filter(d => d.dp!=null && (D.ativos[d.codigo]||{}).faixa!=='high_yield');
  const li = d => '<li tabindex="0" data-cod="'+d.codigo+'"><span><span class="marca" style="background:'+corDesvio(d.dp)+'"></span><b>'+d.codigo+'</b> <span class="fraco">'+d.emissor+' · '+d.classe+'</span></span><b>'+sinal(d.desvio)+' bps · '+sinal(d.dp,1)+' dp</b></li>';
  document.getElementById('rkAcima').innerHTML = [...base].sort((a,b) => b.dp-a.dp).slice(0,6).map(li).join('');
  document.getElementById('rkAbaixo').innerHTML = [...base].sort((a,b) => a.dp-b.dp).slice(0,6).map(li).join('');
  document.querySelectorAll('#rkAcima, #rkAbaixo').forEach(ol => { ol.className = 'lista-clicavel'; ol.querySelectorAll('li').forEach(x => { x.onclick = () => abrirAtivo(x.dataset.cod); x.onkeydown = e => { if (e.key==='Enter') abrirAtivo(x.dataset.cod); }; }); });
})();
mostrarRecentes();
setTimeout(carregarDetalhe, 600);
irPara(location.hash.slice(1) || 'inicio', {substituir:true});
sincronizarUrl();
"""


def gerar_projeto() -> str:
    arq = sorted(PREC.glob("????-??-??.csv"))[-1]
    data_ref = arq.stem
    series = ler_csv(arq)
    fluxos = json.loads((PREC / f"{data_ref}_fluxos.json").read_text(encoding="utf-8"))
    universo = {u["codigo"]: u for u in ler_csv(UNIVERSO)}
    justos = {j["codigo"]: j for j in ler_csv(JUSTO / f"{data_ref}.csv")}
    modelo = json.loads((JUSTO / f"{data_ref}_modelo.json").read_text(encoding="utf-8")) if (JUSTO / f"{data_ref}_modelo.json").exists() else None
    clausulas = {c["codigo"]: c for c in ler_csv(CLAUSULAS)}

    f = lambda v: float(v) if v not in ("", None) else None
    pasta_pares = RAIZ / "dados" / "derivados" / "pares"
    pares = {x["codigo"]: x for x in ler_csv(pasta_pares / f"{data_ref}.csv")}
    param_pares = json.loads((pasta_pares / "parametros.json").read_text(encoding="utf-8")) if (pasta_pares / "parametros.json").exists() else None
    desvios = {}
    for s in series:
        j = justos.get(s["codigo"])
        if j:
            pr = pares.get(s["codigo"])
            desvios[s["codigo"]] = {"classe": j["classe"], "spread": f(j["spread_bps"]),
                                    "justo": f(pr["justo_ajustado_bps"]) if pr else f(j["spread_justo_bps"]),
                                    "justo_pares": f(pr["justo_pares_bps"]) if pr else None,
                                    "ajuste": f(pr["ajuste_eventos_bps"]) if pr else 0.0,
                                    "motivos": pr["motivos_ajuste"] if pr else "",
                                    "pares": pr["pares"] if pr else "",
                                    "justo_reg": f(j["spread_justo_bps"]),
                                    "desvio": f(pr["desvio_bps"]) if pr else f(j["desvio_bps"]),
                                    "dp": f(pr["desvio_em_dp"]) if pr else f(j["desvio_em_dp"]),
                                    "var_hist": f(j["variacao_hist_bps"]), "n_hist": int(j["n_dias_hist"] or 0),
                                    "faixa": j.get("faixa", "principal"), "motivo_faixa": j.get("motivo_faixa", "")}
    arq_docs = RAIZ / "dados" / "derivados" / "documentos.json"
    documentos = json.loads(arq_docs.read_text(encoding="utf-8"))["emissores"] if arq_docs.exists() else {}
    # análises da XP (empregador do autor) não entram no site
    documentos = {c: [d for d in ls if not (d["tipo"] == "analise" and d.get("fonte") == "XP")] for c, ls in documentos.items()}
    arq_jev = RAIZ / "dados" / "derivados" / "jev" / "classificacao.json"
    jev = json.loads(arq_jev.read_text(encoding="utf-8")) if arq_jev.exists() else {}
    # a ficha também mostra a classificação: anexa ao próprio documento
    for cnpj, ls in documentos.items():
        for d in ls:
            cl = jev.get(f"{cnpj}|{d['tipo']}|{d.get('data', '')}|{d['titulo'][:60]}")
            if cl and cl.get("evento"):
                d["jev"] = {"evento": cl["evento"], "impacto": cl["impacto"], "confianca": round(cl["evento_confianca"], 2), "status": cl["status"]}
    grafo = montar_grafo(series, universo, desvios, clausulas, documentos, jev)

    validas = [s for s in series if s["status"] in ("ok", "ok DI+")]
    dados_series, di = [], {}
    for s in validas:
        d = desvios.get(s["codigo"], {})
        dados_series.append({
            "codigo": s["codigo"], "emissor": s["emissor_atual"].title(), "classe": d.get("classe"),
            "pu": f(s["pu_anbima"]), "dmod": f(s["duration_mod_anos"]), "convex": f(s.get("convexidade")),
            "spread": d.get("spread"), "desvio": d.get("desvio"), "dp": d.get("dp"), "be12": f(s.get("breakeven_12m_bps")),
            "taxa": f(s["taxa_indicativa"]), "z": f(s.get("zspread_bps")), "isenta": s.get("incentivada", ""),
        })
        if s["status"] == "ok DI+":
            di[s["codigo"]] = True
    historico: dict[str, list] = {}
    for a_csv in sorted(PREC.glob("????-??-??.csv")):
        for h in ler_csv(a_csv):
            v = h.get("zspread_comparavel_bps") if h["status"] == "ok" else h.get("spread_di_bps") if h["status"] == "ok DI+" else ""
            if v:
                historico.setdefault(h["codigo"], []).append([a_csv.stem, round(float(v), 1)])
    snd_c = {c["Codigo do Ativo"]: c for c in ler_csv(RAIZ / "dados" / "snd" / "caracteristicas.csv")}
    ponta = montar_ponta(snd_c)
    ativos = {}
    for s_ in series:
        c, u, d = s_["codigo"], universo[s_["codigo"]], desvios.get(s_["codigo"], {})
        cl = clausulas.get(c, {})
        ativos[c] = {
            "codigo": c, "isin": snd_c.get(c, {}).get("ISIN", ""), "emissor": u["emissor_atual_snd"].title(), "cnpj": u["cnpj"],
            "grupo": u["grupo_risco"], "segmento": u.get("segmento", ""), "faixa": d.get("faixa", "principal"), "motivo_faixa": d.get("motivo_faixa", ""),
            "classe": d.get("classe") or s_["indexador_tipo"], "indexador": snd_c.get(c, {}).get("indice", "") + (" + " + snd_c.get(c, {}).get("Juros Criterio Novo - Taxa", "") + "%" if snd_c.get(c, {}).get("Juros Criterio Novo - Taxa") else ""),
            "isenta": s_["incentivada"], "garantia": s_["garantia"], "vencimento": s_.get("vencimento", ""),
            "taxa": f(s_["taxa_indicativa"]), "pu": f(s_["pu_anbima"]), "dmod": f(s_.get("duration_mod_anos")),
            "z_mercado": f(s_.get("zspread_bps")), "spread_ntnb": f(s_.get("spread_ntnb_bps")), "ntnb_ref": s_.get("ntnb_referencia", ""),
            "spread": d.get("spread"), "justo_pares": d.get("justo_pares"), "ajuste": d.get("ajuste"), "motivos": d.get("motivos", ""),
            "justo_reg": d.get("justo_reg"), "desvio": d.get("desvio"), "dp": d.get("dp"), "pares": d.get("pares", ""),
            "choque100": f(s_.get("choque_100_pct")), "clausulas": cl.get("resumo", ""), "hist": historico.get(c, []),
            "ponta": ponta.get(c),
        }
    # fundamentos (CVM DFP) por emissor e exposição como devedor/cedente em CRI e CRA
    fundamentos = {}
    for x in ler_csv(RAIZ / "dados" / "cvm" / "fundamentos.csv"):
        fundamentos[x["cnpj"]] = {k: (f(x[k]) if k not in ("cnpj", "nome", "exercicio", "demonstracao") else x[k])
                                  for k in ("exercicio", "receita", "ebitda", "divida_liquida", "dl_ebitda", "cobertura_juros", "lucro_liquido")}
    certs = ler_csv(RAIZ / "dados" / "cri_cra" / "certificados.csv")
    devs = ler_csv(RAIZ / "dados" / "cri_cra" / "devedores.csv")
    por_cert = {}
    for d_ in devs:
        por_cert.setdefault(d_["certificado"], []).append(d_)
    cri_cra = []
    for c_ in certs:
        cri_cra.append({"t": c_["tipo"], "c": c_["codigo_cetip"], "i": c_["isin"], "s": c_["securitizadora"].title()[:40], "cl": c_["classe"],
                        "st": c_["situacao"], "v": c_["vencimento"], "r": c_["remuneracao"], "vl": f(c_["valor_certificados"]),
                        "rt": c_["rating"], "lg": c_["segmento_lastro"], "tl": c_["tipo_lastro"][:60], "ltv": f(c_["ltv"]),
                        "in": f(c_["inadimplencia_pct"]), "dv": [[x["cnpj"], x["papel"], f(x["percentual"])] for x in por_cert.get(c_["certificado"], [])][:6],
                        "ref": c_["data_referencia"]})
    nomes_cnpj = {u["cnpj"]: u["emissor_atual_snd"].title() for u in universo.values()}
    lista_desvios = [{"codigo": c, "emissor": universo[c]["emissor_atual_snd"].title(), "grupo": universo[c]["grupo_risco"],
                      "segmento": universo[c].get("segmento", ""), **v}
                     for c, v in desvios.items()]

    ipca = [d for d in desvios.values() if d["classe"] == "IPCA+"]
    n_emissores = len({universo[s["codigo"]]["cnpj"] for s in series})
    n_cvm = len({universo[s["codigo"]]["cnpj"] for s in series if universo[s["codigo"]]["fonte_grupo"] == "CVM FRE"})
    n_grupos = len({universo[s["codigo"]]["grupo_risco"] for s in series} - {"Isolada (a identificar)"})
    mediana = statistics.median(d["spread"] for d in ipca) if ipca else None
    fora = sum(1 for d in ipca if d["dp"] is not None and abs(d["dp"]) >= 1.5)

    trs = []
    ordem = sorted(series, key=lambda s: (desvios.get(s["codigo"], {}).get("desvio") is None, -(desvios.get(s["codigo"], {}).get("desvio") or 0)))
    EX = ' class="extra"'
    for s in ordem:
        u, d = universo[s["codigo"]], desvios.get(s["codigo"], {})
        valida = s["status"] in ("ok", "ok DI+")
        cl = clausulas.get(s["codigo"], {})
        fonte = {"CVM FRE": "CVM", "inferido": "inferido", "escritura": "escritura"}.get(u["fonte_grupo"], "")
        dp = d.get("dp")
        cor = "var(--surface)" if dp is None else "var(--div-neg-2)" if dp <= -1.5 else "var(--div-neg-1)" if dp <= -.5 else "var(--div-0)" if dp < .5 else "var(--div-pos-1)" if dp < 1.5 else "var(--div-pos-2)"
        segm = u.get("segmento", "")
        classe = d.get("classe") or s["indexador_tipo"]
        selo_hy = (' <span class="selo hy" title="' + html.escape(d.get("motivo_faixa", "")) + '">HY</span>') if d.get("faixa") == "high_yield" else ""
        busca_txt = html.escape(" ".join([s["codigo"], u["emissor_atual_snd"], u["grupo_risco"]]).lower())
        attrs = (f' data-segmento="{segm}" data-cls="{html.escape(classe)}" data-faixa="{d.get("faixa", "principal")}"'
                 f' data-dp="{"" if dp is None else dp}" data-busca="{busca_txt}"')
        abre = f'<tr data-codigo="{html.escape(s["codigo"])}" tabindex="0"{attrs}>' if valida else f'<tr{attrs}>'

        def celula(v, c=0, sinal=False, extra=False):
            txt = ("+" if sinal and v is not None and v > 0 else "") + num(v, c)
            return f'<td{EX if extra else ""} data-v="{"" if v is None else v}">{txt}</td>'
        selo_fonte = f' <span class="selo">{fonte}</span>' if fonte else ""
        trs.append(
            abre
            + f'<td class="t"><span class="marca" style="background:{cor}"></span><span data-i18n-skip>{html.escape(s["codigo"])}</span>{selo_hy}</td>'
            + f'<td class="t" data-i18n-skip>{html.escape(u["emissor_atual_snd"].title())}</td>'
            + f'<td class="t extra"><span data-i18n-skip>{html.escape(u["grupo_risco"])}</span>{selo_fonte}</td>'
            + f'<td class="t">{SEGMENTOS_NOMES.get(segm, segm)}</td>'
            + f'<td class="t">{classe}</td>'
            + f'<td class="t extra">{ {"S": "sim", "N": "não"}.get(s["incentivada"], "–") }</td>'
            + f'<td class="t extra">{html.escape(s["garantia"] or "–")}</td>'
            + celula(d.get("spread"))
            + celula(d.get("justo_pares"))
            + celula(d.get("ajuste"), 1, True, True)
            + celula(d.get("desvio"), 0, True)
            + celula(dp, 1, True)
            + celula(d.get("var_hist"), 0, True, True)
            + celula(f(s.get("duration_mod_anos")), 2)
            + celula(f(s.get("choque_100_pct")), 2)
            + f'<td class="t pequeno fraco extra">{html.escape(cl.get("resumo", "")) if cl else ""}{"" if valida else html.escape(s["status"])}</td>'
            + "</tr>"
        )

    coef_html = ""
    if modelo:
        linhas = "".join(
            f'<tr><td>{html.escape(c["descricao"])}</td><td>{num(c["coef"], 2)}</td><td>{num(c["erro_padrao_hc1"], 2)}</td>'
            f'<td>{num(c["coef"] / c["erro_padrao_hc1"], 2) if c["erro_padrao_hc1"] else "–"}</td><td>{num(c["vif"], 2) if c["vif"] else "–"}</td></tr>'
            for c in modelo["coeficientes"]
        )
        coef_html = f"""<div class="painel tabela" style="max-height:none"><table class="coef">
<thead><tr><th class="t">Variável</th><th>Coeficiente (bps)</th><th>Erro padrão (HC1)</th><th>t</th><th>VIF</th></tr></thead>
<tbody>{linhas}</tbody></table></div>
<p class="pequeno" style="margin-top:.75rem"><b>Efeito da isenção medido no mercado:</b> no Z-spread sem ajuste, as debêntures incentivadas pagam {num(modelo.get("isencao", {}).get("coef_bps"), 0)} bps em relação às tributadas com o mesmo perfil (erro padrão {num(modelo.get("isencao", {}).get("erro_padrao_hc1"), 0)} bps; {modelo.get("isencao", {}).get("n_tributadas", "–")} tributadas e {modelo.get("isencao", {}).get("n_isentas", "–")} isentas). O gross-up de 15% aplicado no spread comparável equivale a cerca de 240 bps.</p>
<p class="fraco pequeno">IPCA+: n = {modelo["n"]}, R² = {num(modelo["r2"], 2)}, desvio padrão dos resíduos = {num(modelo["dp_residuos_bps"], 0)} bps. DI+: desvio medido contra a mediana das {modelo["di"]["n"]} séries ({num(modelo["di"]["mediana_bps"], 0)} bps). Especificação provisória.</p>"""

    dia = date.fromisoformat(data_ref).strftime("%d/%m/%Y")
    dia_semana = ["seg.", "ter.", "qua.", "qui.", "sex.", "sáb.", "dom."][date.fromisoformat(data_ref).weekday()] + " " + dia
    # hora da geração do site, em Brasília (UTC-3, sem horário de verão desde 2019)
    from datetime import datetime, timezone, timedelta as _td
    gerado = datetime.now(timezone(_td(hours=-3)))
    gerado_curto = gerado.strftime("%d/%m, %H:%M")
    gerado_longo = gerado.strftime("%d/%m/%Y às %H:%M")
    # a ficha usa negócios, agenda e documentos; vão num arquivo à parte para a página abrir mais rápido
    detalhe = {"docs": documentos, "ponta": {c: a.pop("ponta", None) for c, a in ativos.items()}}
    (PUBLICO / "grafo-credito").mkdir(parents=True, exist_ok=True)
    (PUBLICO / "grafo-credito" / "detalhe.json").write_text(json.dumps(detalhe, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    dados_js = json.dumps({"grafo": grafo, "series": dados_series, "fluxos": fluxos, "di": di, "desvios": lista_desvios,
                           "segmentos": SEGMENTOS_NOMES, "ativos": ativos, "fundamentos": fundamentos, "nomes_cnpj": nomes_cnpj},
                          ensure_ascii=False, separators=(",", ":"))
    (PUBLICO / "grafo-credito" / "cri_cra.json").write_text(json.dumps(cri_cra, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (PUBLICO / "grafo-credito").mkdir(parents=True, exist_ok=True)
    (PUBLICO / "grafo-credito" / "dados.json").write_text(dados_js, encoding="utf-8")
    escala = '<span class="escala">abaixo dos pares <b><i style="background:var(--div-neg-2)"></i><i style="background:var(--div-neg-1)"></i><i style="background:var(--div-0)"></i><i style="background:var(--div-pos-1)"></i><i style="background:var(--div-pos-2)"></i></b> acima dos pares</span>'

    n_seg = len({u.get("segmento") for u in universo.values()})
    n_hy = sum(1 for d in desvios.values() if d.get("faixa") == "high_yield")
    corpo = f"""<a class="pular" href="#conteudo">Pular para o conteúdo</a>
{topo("grafo", tema=True)}
<header class="barra">
<div class="barra-in">
<a class="marca-site" href="#inicio" data-vista="inicio" title="Taxas ANBIMA do último dia útil coletado ({dia_semana}); site atualizado em {gerado_longo} (horário de Brasília). Atualização automática todo dia útil à noite."><b>Grafo de Crédito</b><span>mercado de {dia_semana} · atualizado {gerado_curto} <em id="statusDados" class="status-dados">carregando…</em></span></a>
<div class="busca-caixa"><input id="busca" type="search" autocomplete="off" placeholder="Buscar código, ISIN, empresa ou grupo" aria-label="Buscar ativo, emissor ou grupo"><kbd class="atalho" aria-hidden="true">/</kbd>
<ul id="resultados" role="listbox"></ul></div>
</div>
<nav class="abas" aria-label="Seções">
<a href="#inicio" data-vista="inicio">Visão geral</a><a href="#mapa" data-vista="mapa">Mapa</a><a href="#valor" data-vista="valor">Valor relativo</a><a href="#ativos" data-vista="ativos">Ativos</a><a href="#simulador" data-vista="simulador">Simulador</a><a href="#cri" data-vista="cri">CRI e CRA</a><a href="#metodo" data-vista="metodo">Método</a>
</nav>
</header>

<main class="app" id="conteudo">
{aviso.aviso('Projeto educacional e pessoal. Nada aqui é recomendação de investimento.', '<p>Projeto educacional e pessoal, sem fim comercial, feito com dados públicos. Os modelos são simplificados e podem conter erros. Nada aqui é recomendação de investimento.</p>')}

<section class="vista" id="v-inicio">
<div class="heroi">
<div class="kicker">Crédito privado · debêntures, CRI e CRA</div>
<h1>Grafo de Crédito</h1>
<p class="dek">Quem controla quem, quem emitiu o quê e como o spread de cada debênture se compara ao de pares comparáveis. {num(len(series), 0)} séries de {n_emissores} emissores em {n_seg} segmentos, atualizado todo dia útil com dados públicos da ANBIMA, do SND, da CVM e da ANEEL.</p>
</div>

<div id="recentes" class="recentes" hidden><span class="fraco pequeno">Continuar de onde parou:</span> <span id="recentesLista"></span></div>

<h2 class="sec">Por onde começar</h2>
<ol class="jornada">
<li><a href="#mapa" data-vista="mapa"><span class="passo">Onde está o risco?</span><b>Mapa de controle</b><span>Do segmento ao grupo de risco, à empresa e a cada emissão, com fatos relevantes e escrituras.</span><em>Abrir o mapa →</em></a></li>
<li><a href="#valor" data-vista="valor"><span class="passo">Como o spread se compara aos pares?</span><b>Valor relativo</b><span>Desvio de cada série em relação aos pares comparáveis, em bps e em desvios-padrão.</span><em>Ver os desvios →</em></a></li>
<li><a href="#simulador" data-vista="simulador"><span class="passo">E se o spread mudar?</span><b>Simulador</b><span>Quanto o preço muda numa abertura ou num fechamento, com o fluxo reprecificado.</span><em>Simular →</em></a></li>
</ol>
<p class="pequeno muted">Já sabe o que procura? Use a busca no topo (atalho <kbd>/</kbd>) ou a <a href="#ativos" data-vista="ativos">tabela de ativos</a>. Todo caminho termina na ficha do papel: preço de hoje, características, pares, simulação e documentos do emissor.</p>

<h2 class="sec">Maiores diferenças em relação aos pares</h2>
<p class="pequeno muted" style="margin-top:-.4rem">Faixa principal, sem high yield, ordenados em desvios-padrão dos resíduos. IPCA+ na base comparável, com gross-up de 15% nas isentas; DI+ sem gross-up. Clique para abrir a ficha.</p>
<div class="ranking">
<div class="painel"><h3>Acima dos pares{I('desvio_dp')} <span class="fraco">spread acima do justo pelos pares</span></h3><ol id="rkAcima"></ol></div>
<div class="painel"><h3>Abaixo dos pares{I('desvio_dp')} <span class="fraco">spread abaixo do justo pelos pares</span></h3><ol id="rkAbaixo"></ol></div>
</div>

<h2 class="sec">O universo</h2>
<div class="tiles">
<div class="tile"><span>Séries no universo</span><b>{num(len(series), 0)}</b><small>{num(len(validas), 0)} precificadas</small></div>
<div class="tile"><span>Emissores</span><b>{n_emissores}</b><small>{n_cvm} com controle na CVM</small></div>
<div class="tile"><span>Grupos de risco{I('grupo')}</span><b>{n_grupos}</b><small>mais as isoladas</small></div>
<div class="tile"><span>Segmentos</span><b>{n_seg}</b><small>pares só dentro do segmento</small></div>
<div class="tile"><span>Spread comparável mediano{I('spread_comp')}</span><b>{num(mediana, 0)} bps</b><small>IPCA+, gross-up 15% nas isentas</small></div>
<div class="tile"><span>Faixa high yield{I('hy')}</span><b>{n_hy}</b><small>Z ≥ 300 bps ou evento de crédito</small></div>
<div class="tile"><span>Fora da faixa dos pares{I('desvio_dp')}</span><b>{fora}</b><small>|desvio| ≥ 1,5 dp</small></div>
</div>
</section>

<section class="vista" id="v-mapa" hidden>
<div class="vista-cab"><div><h2>Mapa de controle e risco</h2><p>Clique num segmento, depois num grupo de risco e numa empresa. A ficha abre ao lado; clique numa emissão para ver o papel.</p></div>
<details class="ajuda"><summary>Como ler o mapa</summary><p>Cada bola grande é um segmento; dentro dele, cada bola é um grupo de risco, do tamanho do número de séries. A cor das bolhas, grupos e emissores é o macrossetor; a cor de cada emissão é o desvio de spread em relação aos pares. Ao abrir uma empresa aparecem as emissões e os documentos (fatos relevantes, escrituras, notícias e análises); clique num documento para abrir o original. Clique no nome do grupo para recolher. Linhas pontilhadas entre bolas são empresas compartilhadas entre grupos. Arraste para mover e use a roda do mouse ou dois dedos para aproximar.</p></details></div>
<div class="painel">
<div class="controles"><nav id="trilha" class="pequeno" aria-label="Caminho no mapa"></nav><span class="espaco"></span>
<select id="filtroGrupo" aria-label="Abrir segmento ou grupo"></select>
<span class="pequeno muted rotulo-ctrl">Rótulos</span><span class="seg" role="group" aria-label="Rótulos"><button data-rot="controle" class="ativo">controladores</button><button data-rot="todos">todos</button><button data-rot="nenhum">nenhum</button></span>
<button id="mapaCentro" aria-label="Recentrar o mapa" title="Recentrar o mapa"><span aria-hidden="true">⟲</span><span class="so-largo"> Recentrar</span></button></div>
<svg id="grafo" role="img" aria-label="Grafo de controladores, emissores e séries de debêntures agrupados por grupo de risco"></svg>
<div class="legenda legenda-macro"><span><i style="background:var(--m-energia)"></i>energia</span><span><i style="background:var(--m-infra)"></i>saneamento, transporte e logística</span><span><i style="background:var(--m-commod)"></i>commodities e indústria</span><span><i style="background:var(--m-consumo)"></i>consumo, serviços, telecom e financeiro</span>{escala}</div>
<details class="legenda-det"><summary>Legenda completa: documentos e ligações</summary>
<div class="legenda"><span><i style="background:var(--doc-oficial);border-radius:0;clip-path:polygon(50% 0,100% 100%,0 100%)"></i>fato relevante, comunicado, aviso (CVM)</span><span><i style="background:var(--doc-oficial);border-radius:1px"></i>escritura</span><span><i style="background:var(--doc-noticia);transform:rotate(45deg);border-radius:1px"></i>notícia</span><span><i style="background:var(--doc-analise);clip-path:polygon(50% 0,61% 35%,98% 35%,68% 57%,79% 91%,50% 70%,21% 91%,32% 57%,2% 35%,39% 35%)"></i>análise (casas de research)</span><span><i style="background:var(--surface);border:2px solid var(--div-pos-2)"></i>impacto negativo (JEV){I('jev')}</span><span><i style="background:var(--surface);border:2px solid var(--div-neg-2)"></i>impacto positivo (JEV)</span></div>
<div class="legenda" style="border-top:0;padding-top:0"><span>■ controlador (CVM)</span><span>⬚ grupo inferido</span><span>○ emissor</span><span>· · ponte entre grupos</span><span>── controle declarado (CVM)</span><span>—·— parte citada na escritura</span><span>- - grupo inferido</span><span>··· fiança (escritura)</span><span style="color:var(--div-pos-2)">— — cross-default alcança a controladora (escritura)</span></div>
</details>
</div>
<p class="proximo">Encontrou um papel? A ficha ao lado leva à simulação e aos pares. Para comparar o segmento inteiro, vá para <a href="#valor" data-vista="valor">Valor relativo →</a></p>
</section>

<section class="vista" id="v-valor" hidden>
<div class="vista-cab"><div><h2>Valor relativo{I('desvio')}</h2><p>Spread observado menos o spread justo dos pares, já com o ajuste por eventos. À direita, o spread da série está acima do justo estimado pelos pares; à esquerda, abaixo. Clique numa barra para abrir a ficha.</p></div>
<details class="ajuda"><summary>Como é calculado</summary><p>Spread justo = mediana das 8 séries mais comparáveis de outros emissores, no mesmo segmento, na mesma classe (IPCA+ ou DI+) e na mesma faixa (principal ou high yield). A cor marca o tamanho do desvio em desvios-padrão dos resíduos. Desvio não é recomendação: parte dele é prêmio de liquidez que o modelo não mede.</p></details></div>
<div class="painel">
<div class="barra-filtros"><select id="segDesvio" aria-label="Segmento"></select>
<span class="seg" role="group" aria-label="Indexador"><button data-classe="IPCA+" class="ativo">IPCA+</button><button data-classe="DI+">DI+</button></span>
<span class="seg" role="group" aria-label="Quantidade"><button data-ndesvio="extremos" class="ativo">20 maiores de cada lado</button><button data-ndesvio="todos">todas</button></span>
<span class="espaco"></span><span id="desvioInfo" class="pequeno fraco"></span></div>
<div class="grafico-desvio"><svg id="desvio" role="img" aria-label="Barras divergentes do desvio de spread de cada série"></svg></div>
<div class="legenda">{escala}<span class="fraco">No site inteiro, vermelho = spread ou taxa maior (preço menor) e azul = menor.</span></div>
</div>
<p class="proximo">Escolheu uma série? Na ficha, a aba Simulação mostra o efeito de uma abertura ou de um fechamento. Para filtrar e ordenar com mais critérios, use <a href="#ativos" data-vista="ativos">Ativos →</a></p>
</section>

<section class="vista" id="v-ativos" hidden>
<div class="vista-cab"><div><h2>Ativos</h2><p>Todas as séries do universo. Clique numa linha para abrir a ficha; clique no cabeçalho para ordenar.</p></div></div>
<div class="painel">
<div class="barra-filtros">
<input id="fBusca" type="search" placeholder="Filtrar por código, emissor ou grupo" aria-label="Filtrar a tabela">
<select id="segTabela" aria-label="Segmento"></select>
<select id="fClasse" aria-label="Indexador"><option value="">IPCA+ e DI+</option><option>IPCA+</option><option>DI+</option></select>
<select id="fFaixa" aria-label="Faixa"><option value="">Todas as faixas</option><option value="principal">Principal</option><option value="high_yield">High yield</option></select>
<label class="chk"><input type="checkbox" id="fFora"> só fora da faixa dos pares</label>
<span class="espaco"></span><span id="fInfo" class="pequeno fraco" aria-live="polite"></span><button id="fLimpar" hidden>Limpar filtros</button><button id="fColunas" aria-pressed="false">Mais colunas</button>
</div>
<div class="tabela"><table id="tab">
<thead><tr><th class="t">Série</th><th class="t">Emissor atual (SND)</th><th class="t extra">Grupo de risco{I('grupo')}</th><th class="t">Segmento</th><th class="t">Classe</th><th class="t extra">Isenta{I('lei12431')}</th><th class="t extra">Garantia{I('garantia')}</th><th>Spread (bps)<br><span class="fraco" style="font-weight:400">gross-up nas isentas</span>{I('spread_tab')}</th><th>Justo pares (bps)<br><span class="fraco" style="font-weight:400">mesma base</span>{I('justo_pares')}</th><th class="extra">Ajuste eventos{I('ajuste')}</th><th>Desvio (bps){I('desvio')}</th><th>Desvio (dp){I('desvio_dp')}</th><th class="extra">Variação hist. (bps){I('var_hist')}</th><th>Duration mod.{I('dmod')}</th><th>Choque +100 (%){I('choque100')}</th><th class="t extra">Escritura / status</th></tr></thead>
<tbody>
{chr(10).join(trs)}
</tbody></table>
<p id="tabVazia" class="vazio" hidden>Nenhuma série com esses filtros. <button id="fLimpar2">Limpar filtros</button></p></div>
</div>
</section>

<section class="vista" id="v-simulador" hidden>
<div class="vista-cab"><div><h2>Simulador de curva e spread</h2><p>Combine um choque na curva de juros com um choque no spread de crédito e veja o efeito no preço. Os dois se somam na taxa do papel; o preço responde à soma, com um pequeno termo de cruzamento pela convexidade.</p></div>
<details class="ajuda"><summary>Como é calculado</summary><p>IPCA+: o fluxo real da agenda SND é descontado de novo à taxa indicativa mais o choque na curva de juros reais (NTN-B) mais o choque no spread. DI+: fluxo projetado pela curva prefixada ANBIMA e descontado a (1 + DI) × (1 + spread). Um deslocamento paralelo da curva de DI muda os juros projetados e o desconto na mesma medida, e o efeito no preço é desprezível; por isso o choque de curva fica desativado no DI+.</p></details></div>
<div class="painel sim">
<div>
<label for="serie">Série</label><select id="serie"></select>
<div class="choque-bloco" id="blocoCurva">
<div class="choque-cab"><label for="reguaCurva">Curva de juros{I('choque_curva')} <span class="fraco" id="curvaRot">juros reais (NTN-B)</span></label><b id="curva_valor">0 bps</b></div>
<input id="reguaCurva" type="range" min="-300" max="300" step="5" value="0" aria-label="Choque na curva de juros em bps">
<div class="regua-marcas"><span>−300 fecha</span><span>0</span><span>abre +300</span></div>
<div class="choque-exato"><button type="button" class="passo" data-alvo="curva" data-d="-25" aria-label="Fechar a curva em 25 bps">−</button><input id="choqueCurva" type="number" step="5" value="0" aria-label="Choque na curva, valor exato em bps"><button type="button" class="passo" data-alvo="curva" data-d="25" aria-label="Abrir a curva em 25 bps">+</button><span class="fraco pequeno">bps</span><span class="pequeno muted" id="curvaNota"></span></div>
</div>
<div class="choque-bloco">
<div class="choque-cab"><label for="regua">Spread de crédito{I('spread_tab')}</label><b id="regua_valor">+100 bps</b></div>
<input id="regua" type="range" min="-300" max="300" step="5" value="100" aria-label="Choque no spread de crédito em bps">
<div class="regua-marcas"><span>−300 fecha</span><span>0</span><span>abre +300</span></div>
<div class="choque-exato"><button type="button" class="passo" data-alvo="spread" data-d="-25" aria-label="Fechar o spread em 25 bps">−</button><input id="choque" type="number" step="5" value="100" aria-label="Choque no spread, valor exato em bps"><button type="button" class="passo" data-alvo="spread" data-d="25" aria-label="Abrir o spread em 25 bps">+</button><span class="fraco pequeno">bps, botões de 25 em 25</span></div>
</div>
<svg id="curva" role="img" aria-label="PU em função do choque de spread, com e sem o choque de curva; arraste para ajustar o spread"></svg>
<p class="pequeno fraco" style="margin:.2rem 0 0">Eixo horizontal: choque no spread. Linha cheia: com o choque de curva escolhido; cinza: curva de hoje; tracejada: só duration.</p>
</div>
<div><div class="res">
<div><small>PU ANBIMA (hoje){I('pu')}</small><b id="r_pu">–</b><span class="pequeno muted" id="r_taxa"></span></div>
<div><small>PU após os choques{I('reprec')}</small><b id="r_pu_novo">–</b><span class="pequeno muted" id="r_taxa_nova"></span></div>
<div class="res-largo"><small>Variação do preço (fluxo reprecificado){I('reprec')}</small><b id="r_var">–</b><span class="pequeno muted" id="r_var_rs"></span>
<svg id="cascata" role="img" aria-label="Decomposição da variação do PU entre curva, spread e cruzamento"></svg></div>
<div><small>Só duration: − duration × choque total{I('so_dur')}</small><b id="r_so_dur">–</b><span class="pequeno muted">erra porque trata a curva preço × taxa como reta</span></div>
<div><small>Ajuste de convexidade: + ½ × convexidade × choque²{I('convexidade')}</small><b id="r_conv">–</b><span class="pequeno muted" id="r_conv_info"></span></div>
<div><small>Duration + convexidade (aproximação){I('aprox')}</small><b id="r_aprox">–</b><span class="pequeno muted" id="r_resid"></span></div>
<div><small>Duration modificada{I('dmod')}</small><b id="r_dur">–</b><span class="pequeno muted" id="r_dur_info"></span></div>
<div><small>Spread{I('spread_tab')}</small><b id="r_z">–</b><span class="pequeno muted" id="r_z_info"></span></div>
<div><small>Desvio em relação aos pares{I('desvio')}</small><b id="r_desvio">–</b><span class="pequeno muted" id="r_desvio_info"></span></div>
<div><small>Break-even de abertura em 12 meses{I('be12')}</small><b id="r_be12">–</b><span class="pequeno muted" id="r_be12_info"></span></div>
</div>
<p class="pequeno" style="margin:.8rem 0 0"><button id="simFicha">Abrir a ficha desta série</button></p></div>
</div>
<div class="painel mapa-choques">
<div class="cab-mini"><h3>Mapa de cenários{I('cruzamento')}</h3><span class="pequeno muted">Variação do PU, em %, para cada combinação de choque na curva (colunas) e no spread (linhas). Clique numa célula para aplicar os dois choques.</span></div>
<svg id="mapaChoques" role="img" aria-label="Mapa de calor da variação do PU por choque de curva e de spread"></svg>
<p class="pequeno fraco" id="mapaNota" style="margin:.3rem 0 0"></p>
</div>
</section>

<section class="vista" id="v-cri" hidden>
<div id="crisec">
<div class="vista-cab"><div><h2>CRI e CRA</h2><p>Certificados de recebíveis imobiliários e do agronegócio, pelo Informe Mensal das securitizadoras à CVM. Devedores que também emitem debêntures aparecem em negrito e na ficha do emissor.</p></div>
<details class="ajuda"><summary>Limites</summary><p>Sem preço diário de mercado: a ANBIMA não publica taxas de CRI e CRA em arquivo aberto. A tabela traz situação, remuneração, lastro, LTV, inadimplência dos créditos, rating e devedores.</p></details></div>
<div class="painel">
<div class="barra-filtros"><input id="criBusca" type="search" placeholder="Filtrar por código, ISIN, securitizadora ou devedor" aria-label="Filtrar CRI e CRA">
<select id="criTipo" aria-label="Tipo"><option value="">CRI e CRA</option><option>CRI</option><option>CRA</option></select> <select id="criSit" aria-label="Situação"><option value="">Toda situação</option><option>Adimplente</option><option>Em atraso</option></select> <select id="criLastro" aria-label="Lastro"><option value="">Todo lastro</option></select>
<span class="espaco"></span><span id="criInfo" class="pequeno fraco" aria-live="polite"></span></div>
<div class="tabela"><table><thead><tr><th class="t">Tipo</th><th class="t">Código</th><th class="t">Securitizadora</th><th class="t">Classe</th><th class="t">Situação</th><th class="t">Remuneração</th><th class="t">Vencimento</th><th class="t">Lastro</th><th>LTV{I('ltv')}</th><th>Inadimplência{I('inad')}</th><th class="t">Rating</th><th class="t">Devedores / cedentes</th></tr></thead><tbody id="criCorpo"></tbody></table></div>
</div>
</div>
</section>

<section class="vista" id="v-metodo" hidden>
<div class="vista-cab"><div><h2>Método e limites</h2><p>Como cada número é calculado e o que o modelo não mede. Código e dados em <a href="https://github.com/alissondpoliveira/grafo-credito">github.com/alissondpoliveira/grafo-credito</a>.</p></div></div>
<h3>Modelo de spread justo</h3>
<p class="muted pequeno">Regressão cross-section do spread comparável das séries IPCA+ validadas, com erros padrão robustos. O spread justo de cada série é o valor ajustado; o desvio é o resíduo.</p>
{coef_html}
<h3>Glossário dos indicadores</h3>
<p class="muted pequeno">A mesma explicação aparece no botão "i" ao lado de cada número do site.</p>
<dl id="glossario" class="glossario"></dl>
<h3>Regras</h3>
<ul class="metodo pequeno">
<li><b>Fluxo de pagamentos</b> da agenda de eventos do SND; validação contra a duration ANBIMA. Séries que não batem ficam fora e aparecem marcadas.</li>
<li><b>Spread comparável</b>: Z-spread sobre a curva zero-cupom real (ETTJ IPCA, ANBIMA), com gross-up de 15% na taxa nominal das debêntures incentivadas (isentas para pessoa física), usando a inflação implícita na duration de cada série.</li>
<li><b>Faixa high yield</b>: séries IPCA+ com Z-spread de mercado ≥ 300 bps, DI+ com spread ≥ 300 bps sobre o CDI, ou emissor com evento de crédito negativo (JEV, confiança ≥ 0,8) nos últimos 12 meses. Ficam fora da regressão e só se comparam com outras high yield.</li>
<li><b>Pares comparáveis</b>: filtros obrigatórios de mesmo segmento, mesma classe (IPCA+ ou DI+) e mesma faixa (principal ou high yield; high yield com menos de 3 pares no segmento compara entre segmentos); entre os candidatos de outros emissores, os 8 mais próximos por estrutura (project finance ou corporativa), fase do ativo (construção, transição, operacional; regra pela idade da concessão na ANEEL, refinada pelo JEV), patrocinador, garantia, isenção, duration, folga até o fim da concessão e tamanho. Pesos explícitos em <code>analises/pares.py</code>. O spread justo é a mediana dos pares.</li>
<li><b>Ajuste por eventos</b> (provisório, conservador): crédito negativo +25 bps, outro impacto negativo +8, avanço operacional −5, só com classificação JEV de confiança ≥ 0,8; meia-vida de 60 dias, janela de 180, tetos por tipo (−10 / +20 / +40) e de ±40 por emissor. Será recalibrado por estudo de evento quando houver histórico.</li>
<li><b>Spread justo pela regressão</b> (segunda leitura): modelo provisório com duration, garantia real, controle declarado na CVM, tamanho da emissão e dispersão das contribuições ANBIMA. Desvio não é recomendação: parte dele é prêmio de liquidez que o modelo não mede.</li>
<li><b>DI+</b>: a taxa indicativa ANBIMA já é o spread sobre o CDI; desvio contra a mediana das DI+ do piloto (amostra pequena).</li>
<li><b>Variação histórica</b>: diferença entre o spread de hoje e o do primeiro dia do histórico coletado (desde 24/09/2026). Ganha significado com o tempo.</li>
<li><b>Grupo de risco</b>: "CVM" = controlador pessoa jurídica declarado no Formulário de Referência; "escritura" = acionista, fiadora ou interveniente citada no preâmbulo da escritura (lida e a revisar); "inferido" = regra explícita, a confirmar. Emissor identificado pelo CNPJ do SND.</li>
<li><b>Documentos</b>: só título, data, fonte e link, de fontes públicas (CVM IPE, agentes fiduciários, Google Notícias e páginas públicas de casas de análise). O conteúdo fica na fonte original. Análises filtradas por termos de crédito (debênture, rating, dívida, resultado).</li>
<li><b>Classificação de eventos (JEV)</b>: o modelo System One da TypeSafe lê o título de cada fato relevante, comunicado, aviso, notícia e análise e devolve tipo de evento, impacto para o credor e relevância, com confiança. Validação em 50 documentos (02/10/2026): 89% de acerto no tipo de evento quando a confiança é ≥ 0,8 e 36% abaixo disso; só o primeiro grupo é exibido como classificação, o resto aparece "a revisar". Títulos sem conteúdo não são enviados. O critério de impacto segue o do JEV (pagamento em dia, captação e leilão vencido tendem a positivo) e está em calibração.</li>
<li><b>Cláusulas</b> (coluna "Escritura"): presença de fiança, cessão fiduciária, cross-default e covenant de dívida líquida/EBITDA, localizada por regras de texto nas escrituras públicas (Pentágono e CVM IPE). Evidência a revisar, não leitura jurídica.</li>
</ul>
</section>

<footer><p class="atualizacao">Dados de mercado de {dia_semana}. Site atualizado em {gerado_longo} (horário de Brasília); a coleta roda automaticamente todo dia útil à noite.</p>Fontes: ANBIMA (taxas de debêntures e títulos públicos, ETTJ), SND/debentures.com.br (características e agenda), CVM (Formulário de Referência e IPE), agentes fiduciários (escrituras). Data de referência {dia}. A taxa indicativa é referência de preço justo, não necessariamente negócio fechado. Conteúdo de pesquisa e educacional. Não constitui recomendação de investimento.</footer>
</main>
{rodape()}
<div id="fundo" class="fundo"></div>
<aside id="gaveta" class="gaveta" role="dialog" aria-labelledby="gavTitulo" hidden>
<div class="gav-topo"><div id="gavCab" class="gav-cab"></div><button id="gavFechar" class="icone" aria-label="Fechar a ficha" title="Fechar (Esc)">✕</button></div>
<div id="gavAbas" class="gav-abas" role="tablist"></div>
<div id="gavCorpo" class="gav-corpo"></div>
</aside>
<div id="tip" class="tip"></div>
<script src="https://cdnjs.cloudflare.com/ajax/libs/d3/7.9.0/d3.min.js"></script>
<script>function iniciar(){{""" + JS + """}
fetch('/grafo-credito/dados.json', {cache: 'no-cache'}).then(r => r.json()).then(d => { if (window.TRD) for (const k in d.segmentos) d.segmentos[k] = window.TRD[d.segmentos[k]] || d.segmentos[k]; window.DADOS = d; iniciar(); document.getElementById('statusDados').hidden = true; })
  .catch(() => { const st = document.getElementById('statusDados'); st.textContent = 'falha ao carregar os dados; recarregue a página'; st.classList.add('erro'); });</script>"""
    return pagina("Grafo de Crédito", "Grafo de Crédito: controle, grupos de risco e desvio de spread das debêntures de transmissão de energia.", corpo,
                  caminho="/grafo-credito", estilo="terminal")


# ---------------------------------------------------------------- artigos (Financial Syntax)

MESES = ("janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro")

CSS_ARTIGOS = """
.lista-artigos{list-style:none;padding:0;margin:8px 0 0}
.lista-artigos li{padding:18px 0;border-bottom:1px solid var(--line)}
.lista-artigos li:first-child{padding:6px 0 26px;border-bottom:2px solid var(--ink)}.lista-artigos li:first-child h2{font-size:2rem;line-height:1.15;margin:.3rem 0 .5rem}.lista-artigos li:first-child p{font-size:1.05rem}
.lista-artigos h2{font-size:1.3rem;margin:.15rem 0 .3rem}.lista-artigos h2 a{color:var(--ink);text-decoration:none}.lista-artigos h2 a:hover{color:var(--accent)}
.lista-artigos p{color:var(--ink-2);margin:0}
.meta-artigo{font-size:.875rem;color:var(--ink-3);margin:0 0 28px;padding-bottom:18px;border-bottom:1px solid var(--line)}
.texto{font-family:Newsreader,Georgia,serif;font-size:1.22rem;line-height:1.65;color:var(--ink)}
.texto h2,.texto h3{font-family:Newsreader,Georgia,serif}.texto table,.texto figcaption,.texto code{font-family:Inter,system-ui,sans-serif;font-size:.9rem}
.texto h2{font-size:1.35rem;line-height:1.3;margin:2.2rem 0 .6rem}
.texto p{margin:0 0 1.1rem}.texto li{margin:.3rem 0}.texto li p{margin:0}
.texto figure{margin:1.6rem 0}.texto img{max-width:100%;height:auto;border-radius:8px;border:1px solid var(--line);background:#fff}
.texto blockquote{margin:1.4rem 0;padding:.2rem 0 .2rem 1.1rem;border-left:3px solid var(--line-2);color:var(--ink-2)}
.texto hr{border:0;border-top:1px solid var(--line);margin:2rem 0}
.texto a{overflow-wrap:anywhere}
.origem{margin-top:40px;padding:14px 16px;background:var(--surface-2);border-radius:10px;font-size:.875rem;color:var(--ink-2)}
"""


EM_INGLES = False  # main() liga ao montar a versão em inglês: os artigos saem da tradução em site/artigos/en/


def _artigos() -> list[dict]:
    if not ARTIGOS.exists():
        return []
    artigos = [json.loads(p.read_text(encoding="utf-8")) for p in ARTIGOS.glob("*.json")]
    if EM_INGLES:
        traduzidos = []
        for a in artigos:
            arq = ARTIGOS / "en" / f"{a['slug']}.json"
            if arq.exists():
                en = json.loads(arq.read_text(encoding="utf-8"))
                traduzidos.append({**a, "titulo": en["titulo"], "resumo": en["resumo"], "corpo": en["corpo"]})
            else:
                print(f"artigo sem tradução, fora da versão em inglês: {a['slug']}")
        artigos = traduzidos
    return sorted(artigos, key=lambda a: a["publicado"], reverse=True)


def _data_br(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d.day} de {MESES[d.month - 1]} de {d.year}"


MENU = [("artigos", "/artigos", "Artigos"), ("grafo", "/grafo-credito", "Grafo de Crédito"),
        ("qualidade", "/qualidade/", "Qualidade dos Lucros"), ("calculadora", "/calculadora", "Calculadora"),
        ("regimes", "/regimes", "Regimes"), ("mercado", "/mercado/", "Mercado")]


def topo(ativo: str = "", tema: bool = False) -> str:
    """Cabeçalho único do site. tema: botão claro/escuro (nas ferramentas, que abrem no escuro)."""
    atual = ' aria-current="page"'
    links = "".join(f'<a href="{href}"{atual if k == ativo else ""}>{nome}</a>' for k, href, nome in MENU)
    botao = ('<button id="tema" class="site-tema" type="button" aria-label="Alternar tema claro ou escuro" title="Tema claro ou escuro">◐</button>'
             "<script>document.getElementById('tema').addEventListener('click',()=>{const r=document.documentElement;"
             "r.dataset.theme=r.dataset.theme==='dark'?'light':'dark';try{localStorage.setItem('tema',r.dataset.theme)}catch(e){}})</script>") if tema else ""
    return (f'<header class="site-topo"><div class="site-in"><a class="site-marca" href="/">Alisson Prata</a>'
            f'<nav class="site-menu" aria-label="Seções">{links}</nav><div class="site-acoes">{botao}{link_idioma()}</div></div></header>')


def rodape() -> str:
    return ('<footer class="site-rodape"><div class="site-in"><a class="site-marca" href="/">Alisson Prata</a>'
            '<p class="links"><a href="https://www.linkedin.com/in/alissonpoliveira">LinkedIn</a>'
            f'<a href="https://github.com/alissondpoliveira">GitHub</a><a href="{SUBSTACK}">Assinar no Substack</a><a href="{NEWSLETTER}">Assinar no LinkedIn</a></p>'
            '<p class="aviso">Conteúdo de estudo e opinião pessoal, sem vínculo institucional. Nada aqui é recomendação de investimento.</p></div></footer>')

AUTOR = {"@type": "Person", "name": "Alisson Prata", "url": SITE + "/",
         "sameAs": ["https://www.linkedin.com/in/alissonpoliveira", "https://github.com/alissondpoliveira", SUBSTACK_PERFIL]}


def gerar_artigo(a: dict) -> str:
    url = f"{SITE}/artigos/{a['slug']}"
    img = re.search(r'<img src="([^"]+)"', a["corpo"])
    corpo = f"""{topo("artigos")}
<main class="estreito">
<article>
<div class="kicker"><a href="/artigos" style="color:inherit;text-decoration:none">{html.escape(a.get("serie") or "Artigo")}</a></div>
<h1 data-i18n-skip>{html.escape(a["titulo"])}</h1>
<p class="meta-artigo">Alisson Prata, CFP® · <time datetime="{a["publicado"]}">{_data_br(a["publicado"])}</time></p>
<div class="texto" data-i18n-skip>
{a["corpo"]}
</div>
<p class="origem">Publicado originalmente no LinkedIn em {_data_br(a["publicado"])}{", na newsletter Financial Syntax" if a.get("serie") else ""}. <a href="{html.escape(a["url_linkedin"])}">Ver no LinkedIn</a></p>
</article>
</main>
{rodape()}"""
    dados = {"@context": "https://schema.org", "@type": "Article", "headline": a["titulo"], "description": a["resumo"],
             "datePublished": a["publicado"], "dateModified": a["publicado"], "inLanguage": "pt-BR",
             "author": AUTOR, "publisher": AUTOR, "mainEntityOfPage": url, "url": url,
             }
    if a.get("serie"):
        dados["isPartOf"] = {"@type": "Periodical", "name": a["serie"], "url": SITE + "/artigos"}
    if img:
        dados["image"] = SITE + img.group(1)
    head = (f'<link rel="canonical" href="{url}">'
            f'<meta property="og:type" content="article"><meta property="og:title" content="{html.escape(a["titulo"])}">'
            f'<meta property="og:description" content="{html.escape(a["resumo"])}"><meta property="og:url" content="{url}">'
            + (f'<meta property="og:image" content="{SITE}{img.group(1)}">' if img else "")
            + f'<meta property="article:published_time" content="{a["publicado"]}"><meta property="article:author" content="Alisson Prata">'
            f'<meta name="twitter:card" content="{"summary_large_image" if img else "summary"}">'
            f'<script type="application/ld+json">{json.dumps(dados, ensure_ascii=False)}</script>'
            f'<style>{CSS_ARTIGOS}</style>')
    return pagina(f"{a['titulo']} · Alisson Prata", a["resumo"], corpo, head, caminho=f"/artigos/{a['slug']}")


def gerar_lista_artigos(artigos: list[dict]) -> str:
    itens = "".join(f"""<li><div class="kicker"><time datetime="{a["publicado"]}">{_data_br(a["publicado"])}</time>{" · " + html.escape(a["serie"]) if a.get("serie") else ""}</div>
<h2 data-i18n-skip><a href="/artigos/{a["slug"]}">{html.escape(a["titulo"])}</a></h2>
<p data-i18n-skip>{html.escape(a["resumo"])}</p></li>""" for a in artigos)
    desc = "Artigos de Alisson Prata, CFP®, e a newsletter Financial Syntax: análises de mercado com fonte, data e memória de cálculo."
    corpo = f"""{topo("artigos")}
<main class="estreito">
<header>
<div class="kicker">Escrita</div>
<h1>Artigos</h1>
<p class="dek">Análises de mercado para o investidor que quer o mecanismo, não a manchete. Cada texto cita fonte e data, mostra a memória de cálculo e declara o que o modelo usado não mede. Os marcados com Financial Syntax saíram na newsletter de mesmo nome, no LinkedIn e no Substack.</p>
<p class="acoes"><a href="{SUBSTACK}">Assinar no Substack</a><a href="{NEWSLETTER}">Assinar no LinkedIn</a></p>
</header>
<ul class="lista-artigos">{itens}</ul>
</main>
{rodape()}"""
    dados = {"@context": "https://schema.org", "@type": "Blog", "name": "Artigos de Alisson Prata", "url": SITE + "/artigos", "author": AUTOR,
             "blogPost": [{"@type": "BlogPosting", "headline": a["titulo"], "url": f"{SITE}/artigos/{a['slug']}", "datePublished": a["publicado"]} for a in artigos]}
    head = (f'<link rel="canonical" href="{SITE}/artigos"><meta property="og:type" content="website"><meta property="og:title" content="Artigos · Alisson Prata">'
            f'<meta property="og:description" content="{html.escape(desc)}"><meta property="og:url" content="{SITE}/artigos">'
            f'<script type="application/ld+json">{json.dumps(dados, ensure_ascii=False)}</script><style>{CSS_ARTIGOS}</style>')
    return pagina("Artigos · Alisson Prata", desc, corpo, head, caminho="/artigos")


AVISO_CALC = aviso.aviso("Ferramenta educacional: os resultados são simulações com dados públicos, não recomendação de investimento.",
    "<ul><li>Os resultados do passado vêm de séries oficiais, mas rentabilidade passada não garante rentabilidade futura.</li>"
    "<li>As projeções (cenário de curva, Focus e os cenários do simulador) são hipóteses, não previsões.</li>"
    "<li>O IR e os demais custos são simplificados e podem diferir do que a instituição financeira cobra de fato.</li>"
    "<li>Não considera objetivo, prazo ou perfil de ninguém. Os detalhes de cada cálculo estão em \"Como é calculado\".</li></ul>")


def gerar_calculadora() -> str | None:
    """Calculadora de retornos históricos (02/12/2026); ver site/calculadora.py. Grava os dados em calculadora/series.json."""
    dados = calculadora.dados_series()
    if not dados:
        return None
    (PUBLICO / "calculadora").mkdir(parents=True, exist_ok=True)
    (PUBLICO / "calculadora" / "series.json").write_text(json.dumps(dados, separators=(",", ":")), encoding="utf-8")
    # dados do simulador de carteiras (fundos, ações e índices): coletor/simulador_dados.py
    origem = RAIZ / "dados" / "simulador"
    if origem.is_dir():
        shutil.copytree(origem, PUBLICO / "simulador", dirs_exist_ok=True)
    desc = ("Backtest e simulação de aplicações: prefixado, % do CDI, CDI +, IPCA +, IGP-M +, dólar, Selic e poupança, "
            "com dados do Banco Central, a curva de juros da ANBIMA e o Focus, em valor bruto e líquido de IR.")
    # tabela por ano: a mesma da página de Regimes (pedido do Alisson em 07/12/2026)
    r = regimes.calcular()
    c = regimes.classes(r) if r else None
    anos = (f"""<section class="parte" id="p-anos">
<div class="parte-cab"><h2 class="parte-tit"><span class="parte-num">4</span>Ano a ano</h2>
<p class="parte-desc">A rentabilidade das classes de ativos em cada ano, com índices de mercado que não entram como aplicação na calculadora.</p></div>
<section class="painel" id="c-sec-anos">
<p class="intro-sec">Cada coluna é um ano, com as classes da maior para a menor rentabilidade. Cada classe tem sempre a mesma cor e o nome vai escrito em cada quadro; o IPCA aparece como referência, então tudo que fica acima dele ganhou da inflação naquele ano.</p>
<p class="intro-sec">Abaixo de cada ano, o regime de juros e inflação em que ele mais ficou. Os regimes estão explicados na página <a href="/regimes">Regimes</a>.</p>
{regimes._ano_a_ano(r, c)}
</section>
</section>""" if c else "")
    corpo = f"""{topo("calculadora", tema=True)}
<main class="calc">
{calculadora.CORPO.replace("<!--TABELA_ANOS-->", anos).replace("<!--SIMULADOR-->", simulador.CORPO).replace("<!--AVISO_CALC-->", AVISO_CALC)}
</main>
{rodape()}
<script>{simulador.JS}{calculadora.JS}{regimes.JS_ANOS if c else ""}{"anos();" if c else ""}</script>"""
    head = (f'<link rel="canonical" href="{SITE}/calculadora"><meta property="og:type" content="website">'
            f'<meta property="og:title" content="Calculadora de retornos · Alisson Prata">'
            f'<meta property="og:description" content="{html.escape(desc)}"><meta property="og:url" content="{SITE}/calculadora">'
            f'<style>{CSS_ARTIGOS}{aviso.CSS}{calculadora.CSS}{simulador.CSS}{regimes.CSS_ANOS}</style>')
    return pagina("Calculadora de retornos · Alisson Prata", desc, corpo, head, caminho="/calculadora", estilo="terminal")


def gerar_regimes() -> str | None:
    """Regimes de juros e inflação (02/12/2026); ver site/regimes.py."""
    r = regimes.calcular()
    if not r:
        return None
    c, s, emp = regimes.classes(r), regimes.sentimento(r), regimes.empresas()
    if emp:
        (PUBLICO / "regimes").mkdir(parents=True, exist_ok=True)
        (PUBLICO / "regimes" / "empresas.json").write_text(regimes.json_empresas(emp), encoding="utf-8")
    desc = ("Regimes de juros e inflação desde 2005, índice de sentimento das ações da B3, classes de ativos por regime e a ficha "
            "contábil e de crédito de uma empresa, com a metodologia completa. Estudo, não recomendação.")
    corpo = f"""{topo("regimes", tema=True)}
<main class="reg">
{regimes.corpo(r, c, s, emp)}
</main>
{rodape()}
<script>{regimes.js(r, s, emp)}</script>"""
    head = (f'<link rel="canonical" href="{SITE}/regimes"><meta property="og:type" content="website">'
            f'<meta property="og:title" content="Regimes de juros e inflação · Alisson Prata">'
            f'<meta property="og:description" content="{html.escape(desc)}"><meta property="og:url" content="{SITE}/regimes">'
            f'<style>{CSS_ARTIGOS}{aviso.CSS}{regimes.CSS}</style>')
    return pagina("Regimes de juros e inflação · Alisson Prata", desc, corpo, head, caminho="/regimes", estilo="terminal")


def gerar_sitemap(artigos: list[dict]) -> str:
    hoje = date.today().isoformat()
    urls = [(SITE + "/", hoje), (SITE + "/grafo-credito", hoje), (SITE + "/calculadora", hoje), (SITE + "/regimes", hoje), (SITE + "/qualidade/", hoje), (SITE + "/qualidade/bancos/", hoje), (SITE + "/artigos", artigos[0]["publicado"] if artigos else hoje)]
    urls += [(f"{SITE}/artigos/{a['slug']}", a["publicado"]) for a in artigos]
    traduzidos = {p.stem for p in (ARTIGOS / "en").glob("*.json")}
    urls += [(_link_en(u), d) for u, d in urls if "/artigos/" not in u or u.rsplit("/", 1)[1] in traduzidos]
    corpo = "".join(f"<url><loc>{u}</loc><lastmod>{d}</lastmod></url>" for u, d in urls)
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{corpo}</urlset>\n'


def gerar_feed(artigos: list[dict], ingles: bool = False) -> str:
    """RSS 2.0 com o texto completo (content:encoded): leitores de feed e o importador do Substack.
    Links e imagens relativos viram absolutos, para quem lê o feed fora do site."""
    from datetime import datetime, timezone
    from email.utils import format_datetime

    def data(iso: str) -> str:
        return format_datetime(datetime.fromisoformat(iso).replace(hour=9, tzinfo=timezone(timedelta(hours=-3))))

    def absoluto(corpo: str) -> str:
        return re.sub(r'(src|href)="/(?!/)', rf'\1="{SITE}/', corpo.strip())

    base = f"{SITE}/en" if ingles else SITE
    itens = "".join(
        f"<item><title>{html.escape(a['titulo'])}</title><link>{base}/artigos/{a['slug']}</link>"
        f"<guid isPermaLink=\"true\">{base}/artigos/{a['slug']}</guid><pubDate>{data(a['publicado'])}</pubDate>"
        f"<dc:creator>Alisson Prata</dc:creator><description>{html.escape(a['resumo'])}</description>"
        f"<content:encoded><![CDATA[{absoluto(a['corpo']).replace(']]>', ']]]]><![CDATA[>')}]]></content:encoded></item>"
        for a in artigos)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0" xmlns:content="http://purl.org/rss/1.0/modules/content/" '
            'xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:atom="http://www.w3.org/2005/Atom"><channel>'
            f"<title>Financial Syntax · Alisson Prata</title><link>{base}/artigos</link>"
            f'<atom:link href="{SITE}/{"feed-en" if ingles else "feed"}.xml" rel="self" type="application/rss+xml"/>'
            + ("<description>Articles by Alisson Prata on markets, credit and investment analysis.</description>" if ingles else
               "<description>Artigos de Alisson Prata sobre mercado, crédito e análise de investimentos.</description>")
            + f"<language>{'en' if ingles else 'pt-BR'}</language>{itens}</channel></rss>\n")


def gerar_artigos(fin, destino: Path) -> None:
    artigos = _artigos()
    for a in artigos:
        (destino / "artigos" / a["slug"]).mkdir(parents=True, exist_ok=True)
        (destino / "artigos" / a["slug"] / "index.html").write_text(fin(gerar_artigo(a)), encoding="utf-8")
    if artigos:
        (destino / "artigos" / "index.html").write_text(fin(gerar_lista_artigos(artigos)), encoding="utf-8")
    if EM_INGLES:  # só os artigos com tradução (o _artigos() em inglês já filtra)
        (PUBLICO / "feed-en.xml").write_text(gerar_feed(artigos, ingles=True), encoding="utf-8")
    else:
        (PUBLICO / "sitemap.xml").write_text(gerar_sitemap(artigos), encoding="utf-8")
        (PUBLICO / "feed.xml").write_text(gerar_feed(artigos), encoding="utf-8")
        (PUBLICO / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n", encoding="utf-8")


def main() -> None:
    global EM_INGLES
    (PUBLICO / "grafo-credito").mkdir(parents=True, exist_ok=True)
    projeto = gerar_projeto()
    pt = lambda p: i18n.finalizar(p, False)
    (PUBLICO / "grafo-credito" / "index.html").write_text(pt(projeto), encoding="utf-8")
    (PUBLICO / "index.html").write_text(pt(gerar_home()), encoding="utf-8")
    gerar_artigos(pt, PUBLICO)
    calc = gerar_calculadora()
    if calc:
        (PUBLICO / "calculadora" / "index.html").write_text(pt(calc), encoding="utf-8")
    reg = gerar_regimes()
    if reg:
        (PUBLICO / "regimes").mkdir(parents=True, exist_ok=True)
        (PUBLICO / "regimes" / "index.html").write_text(pt(reg), encoding="utf-8")

    # versão em inglês: mesmas páginas, traduzidas pela memória em site/i18n/en.json
    EM_INGLES = True
    mem = i18n.Memoria(RAIZ / "site" / "i18n")
    dados = [json.loads((PUBLICO / "grafo-credito" / n).read_text(encoding="utf-8")) for n in ("dados.json", "cri_cra.json", "detalhe.json")]
    en = lambda p: i18n.finalizar(p.replace(SUBSTACK, SUBSTACK_EN), True, mem, _link_en)
    # valores dos dados que o JavaScript escreve na tela (nomes de empresa e de grupo ficam como estão)
    d0, cri, det = dados
    pontas = [p for p in det["ponta"].values() if p]
    na_tela = (set(d0["segmentos"].values()) | {a.get("garantia") for a in d0["ativos"].values()}
               | {x.get(k) for x in cri for k in ("st", "lg", "cl", "tl")}
               | {p.get("juros_per") for p in pontas} | {e[1] for p in pontas for e in p.get("agenda") or []}
               | {a.get("motivo_faixa") for a in d0["ativos"].values()})
    EN = PUBLICO / "en"
    (EN / "grafo-credito").mkdir(parents=True, exist_ok=True)
    (EN / "grafo-credito" / "index.html").write_text(i18n.finalizar(projeto, True, mem, _link_en, na_tela), encoding="utf-8")
    (EN / "index.html").write_text(en(gerar_home()), encoding="utf-8")
    gerar_artigos(en, EN)
    if calc:
        (EN / "calculadora").mkdir(parents=True, exist_ok=True)
        (EN / "calculadora" / "index.html").write_text(en(calc), encoding="utf-8")
    if reg:
        (EN / "regimes").mkdir(parents=True, exist_ok=True)
        (EN / "regimes" / "index.html").write_text(en(reg), encoding="utf-8")
    EM_INGLES = False
    falta = mem.salvar_pendentes()
    print("site/public gerado" + (f"; {falta} trecho(s) sem tradução em site/i18n/pendentes.json (rode site/traduzir.py)" if falta else ""))


if __name__ == "__main__":
    main()
