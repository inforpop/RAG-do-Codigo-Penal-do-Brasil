"""RAG do Código Penal do Brasil - dashboard em Flask."""
import os
from collections import Counter

from flask import Flask, abort, jsonify, render_template, request, send_from_directory
from werkzeug.exceptions import HTTPException

from rag.base import carrega, le
from rag.classico import BuscaClassica, artigo_citado
from rag.constitucional import Analisador
from rag.pdf import ErroPdf, le_pdf, trechos
from rag.quantico import BuscaQuantica
from rag.resposta import com_claude, extrativa

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024
app.json.ensure_ascii = False

BASE = carrega()
ARTIGOS = BASE["artigos"]
INDICE = {a["numero"]: i for i, a in enumerate(ARTIGOS)}
STF = le("stf.json")
REGRAS = le("constituicao.json")
CLASSICA = BuscaClassica(ARTIGOS)
BUSCAS = {"classica": CLASSICA, "quantica": BuscaQuantica(ARTIGOS)}
ANALISADOR = Analisador(REGRAS, CLASSICA, STF)
COBERTURA_MINIMA = 0.5


def avalia():
    """Mede as duas buscas nas perguntas de teste que acompanham o projeto."""
    casos = le("avaliacao.json")
    saida = {"total": len(casos)}
    for nome, busca in BUSCAS.items():
        um = tres = 0
        for c in casos:
            achou = [ARTIGOS[i]["numero"] for i, _ in busca.busca(c["pergunta"], 3)["itens"]]
            um += achou[:1] == [c["esperado"]]
            tres += c["esperado"] in achou
        saida[nome] = {"primeiro": um, "tres": tres}
    return saida


AVALIACAO = avalia()


def publico(i, ponto=None):
    a = ARTIGOS[i]
    d = {k: a[k] for k in ("numero", "rotulo", "assunto", "titulo", "resumo", "pena", "lei", "url")}
    d["texto_oficial"] = a["texto_oficial"][:6000]
    d["ponto"] = ponto
    return d


def precedentes(numeros):
    return [s for s in STF if set(s["artigos"]) & set(numeros)]


def modo_valido(valor):
    if valor not in BUSCAS:
        abort(400, "Modo de computação inválido.")
    return valor


@app.get("/")
def inicio():
    por_titulo = Counter(a["titulo"] for a in ARTIGOS)
    penas = sorted((a for a in ARTIGOS if a["pena_max"]), key=lambda a: -a["pena_max"])[:10]
    graficos = {
        "titulos": [{"nome": n, "valor": v} for n, v in por_titulo.most_common()],
        "penas": [{"nome": f"{a['assunto'].split(' (')[0]} (art. {a['rotulo']})", "valor": a["pena_max"]} for a in penas],
    }
    return render_template("index.html", base=BASE, stf=STF, regras=REGRAS, avaliacao=AVALIACAO, graficos=graficos,
                           ia=bool(os.environ.get("ANTHROPIC_API_KEY")))


@app.post("/api/consulta")
def consulta():
    dados = request.get_json(silent=True)
    if not isinstance(dados, dict):
        abort(400, "Envie a pergunta em JSON.")
    modo = modo_valido(dados.get("modo"))
    pergunta = str(dados.get("pergunta") or "").strip()
    if len(pergunta) < 2:
        abort(400, "Escreva uma pergunta ou o número de um artigo.")
    if len(pergunta) > 500:
        abort(400, "A pergunta pode ter até 500 caracteres.")

    citado = artigo_citado(pergunta, INDICE)
    if citado and citado.startswith("?"):
        return jsonify(encontrou=False, resposta=f"O art. {citado[1:]} não está na base deste projeto. "
                       "Rode atualizar_codigo_penal.py para incluir o texto completo do Código Penal ou consulte o Planalto.", itens=[], stf=[])

    r = BUSCAS[modo].busca(pergunta)
    itens = r["itens"]
    cobertura = CLASSICA.busca(pergunta)["cobertura"]
    if citado:
        i = INDICE[citado]
        itens = [(i, None)] + [(j, p) for j, p in itens if j != i][:4]
        cobertura = 1.0
    if not itens or cobertura < COBERTURA_MINIMA:
        return jsonify(encontrou=False, resposta="Não encontrei na base um artigo que responda a essa pergunta. "
                       "Tente usar o nome do crime, como furto, ameaça ou estelionato, ou o número do artigo.", itens=[], stf=[], ms=r["ms"])

    artigo = ARTIGOS[itens[0][0]]
    prec = precedentes([artigo["numero"]])
    texto = com_claude(pergunta, [ARTIGOS[i] for i, _ in itens], prec)
    return jsonify(encontrou=True, resposta=texto or extrativa(artigo, prec), por_ia=bool(texto), confianca="boa" if cobertura >= 0.7 else "baixa",
                   itens=[publico(i, p) for i, p in itens], stf=prec, ms=r["ms"], grover=r.get("grover"), swap=r.get("swap"))


@app.post("/api/pdf")
def pdf():
    modo = modo_valido(request.form.get("modo"))
    arquivo = request.files.get("pdf")
    if not arquivo or not arquivo.filename:
        abort(400, "Anexe um arquivo PDF.")
    try:
        paginas = le_pdf(arquivo.read())
    except ErroPdf as e:
        abort(400, str(e))
    r = ANALISADOR.analisa(paginas, trechos(paginas), modo)
    r["relacionados"] = [publico(i) for i in r["relacionados"]]
    r["arquivo"] = arquivo.filename[:120]
    return jsonify(r)


@app.get("/exemplos/<path:nome>")
def exemplo(nome):
    return send_from_directory(os.path.join(app.root_path, "exemplos"), nome)


@app.get("/saude")
def saude():
    return jsonify(ok=True, artigos=len(ARTIGOS))


@app.errorhandler(HTTPException)
def erro(e):
    texto = "O PDF passa do limite de 10 MB." if e.code == 413 else e.description
    if request.path.startswith("/api/"):
        return jsonify(erro=texto), e.code
    return texto, e.code


@app.after_request
def cabecalhos(resp):
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    resp.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:"
    return resp


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 5000)))
