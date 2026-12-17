"""Aviso curto com "Saiba mais" (17/12/2026): uma frase sempre visível e o texto completo ao clicar.

Usado nas páginas do site para o aviso não poluir a ferramenta. aviso(curta, completo) devolve o HTML; o texto completo
pode ter HTML (<p>, <ul>). O CSS entra em gerar.CSS e nas páginas que montam o próprio <style>.
"""

CSS = """
details.aviso-det{background:var(--surface-2);border:1px solid var(--line-2);border-left:3px solid var(--accent);border-radius:10px;padding:8px 12px;font-size:.82rem;color:var(--ink-2);margin:12px 0}
details.aviso-det>summary{cursor:pointer;list-style:none;display:flex;flex-wrap:wrap;gap:4px 10px;align-items:baseline}
details.aviso-det>summary::-webkit-details-marker{display:none}
details.aviso-det .mais{color:var(--accent);white-space:nowrap}
details.aviso-det .mais::after{content:' ▸';display:inline-block;transition:transform .15s}
details[open].aviso-det .mais::after{transform:rotate(90deg)}
details.aviso-det .menos{display:none}
details[open].aviso-det .mais .rot-mais{display:none}
details[open].aviso-det .mais .menos{display:inline}
details.aviso-det .aviso-corpo{margin-top:8px;padding-top:8px;border-top:1px solid var(--line)}
details.aviso-det .aviso-corpo p,details.aviso-det .aviso-corpo ul{margin:0 0 6px}
details.aviso-det .aviso-corpo ul{padding-left:18px}
details.aviso-det .aviso-corpo li{margin:4px 0}
"""


def aviso(curta: str, completo: str, extra: str = "", id_: str = "") -> str:
    ident = f' id="{id_}"' if id_ else ""
    return (f'<details class="aviso-det {extra}"{ident} role="note"><summary><span>{curta}</span>'
            f'<span class="mais"><span class="rot-mais">Saiba mais</span><span class="menos">Fechar</span></span></summary>'
            f'<div class="aviso-corpo">{completo}</div></details>')
