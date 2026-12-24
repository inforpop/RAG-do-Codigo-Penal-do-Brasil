"""Monta a resposta a partir dos artigos recuperados.

Sem chave de API a resposta é extrativa: só usa o que está na base.
Com ANTHROPIC_API_KEY, o Claude redige a partir dos mesmos artigos.
"""
import json
import os
import urllib.request


def extrativa(a, precedentes):
    partes = [f"O art. {a['rotulo']} do Código Penal trata de: {a['assunto'][0].lower() + a['assunto'][1:]}."]
    partes.append(a["resumo"] or a["texto_oficial"][:900])
    if a["pena"]:
        partes.append(f"Pena: {a['pena'][0].lower() + a['pena'][1:]}")
    for p in precedentes:
        partes.append(f"STF, {p['id']}: {p['resumo']}")
    return "\n\n".join(partes)


def com_claude(pergunta, artigos, precedentes):
    chave = os.environ.get("ANTHROPIC_API_KEY")
    if not chave:
        return None
    contexto = "\n\n".join(
        f"Art. {a['rotulo']} - {a['assunto']}\n{a['resumo']}\nPena: {a['pena'] or 'não se aplica'}\n{a['texto_oficial'][:2500]}" for a in artigos)
    contexto += "\n\n" + "\n".join(f"STF, {p['id']}: {p['resumo']}" for p in precedentes)
    corpo = dict(
        model=os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-5-6"), max_tokens=900,
        system="Você explica o Código Penal do Brasil em português simples. Use somente o CONTEXTO e cite os artigos. "
               "Se o contexto não responder, diga isso. Não dê parecer sobre caso concreto.",
        messages=[dict(role="user", content=f"CONTEXTO\n{contexto}\n\nPERGUNTA\n{pergunta}")])
    req = urllib.request.Request("https://api.anthropic.com/v1/messages", json.dumps(corpo).encode(), {
        "content-type": "application/json", "x-api-key": chave, "anthropic-version": "2023-06-01"})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            blocos = json.load(r).get("content", [])
        return "".join(b.get("text", "") for b in blocos if b.get("type") == "text").strip() or None
    except (OSError, ValueError):
        return None
