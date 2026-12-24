import io
import sys
from pathlib import Path

import numpy as np
import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

import app as aplicacao  # noqa: E402
from atualizar_codigo_penal import extrai  # noqa: E402
from rag.base import le  # noqa: E402
from rag.pdf import trechos  # noqa: E402
from rag.quantico import grover, swap_test  # noqa: E402

cliente = aplicacao.app.test_client()
MODOS = ["classica", "quantica"]


def pergunta(p, modo="classica"):
    return cliente.post("/api/consulta", json={"pergunta": p, "modo": modo})


def envia(dados, modo="classica", nome="a.pdf"):
    return cliente.post("/api/pdf", data={"modo": modo, "pdf": (io.BytesIO(dados), nome)})


def test_pagina():
    html = cliente.get("/").get_data(as_text=True)
    for t in ("Computação Clássica", "Computação Quântica", "www.inforpop.com", "wa.me/5521999618643", "inforpop@hotmail.com", "pedro-paulo-ribeiro-pcd-1451498", "img/anexo.png"):
        assert t in html
    assert cliente.get("/static/img/anexo.png").status_code == 200


@pytest.mark.parametrize("modo", MODOS)
@pytest.mark.parametrize("p,artigo", [("art. 155", "155"), ("artigo 121-A", "121-A"), ("121a", "121-A"), ("O que é legítima defesa?", "25"), ("cyberbullying", "146-A")])
def test_consulta(modo, p, artigo):
    r = pergunta(p, modo).get_json()
    assert r["encontrou"] and r["itens"][0]["numero"] == artigo


@pytest.mark.parametrize("modo", MODOS)
def test_fora_do_assunto(modo):
    for p in ("receita de bolo de chocolate", "quem ganhou a copa do mundo", "art. 999"):
        assert pergunta(p, modo).get_json()["encontrou"] is False


def test_entradas_invalidas():
    assert pergunta("").status_code == 400
    assert pergunta("x" * 501).status_code == 400
    assert pergunta("furto", "outro").status_code == 400
    assert cliente.post("/api/consulta", data="[1]", content_type="application/json").status_code == 400
    assert envia(b"texto").status_code == 400
    assert envia(b"%PDF-1.4 quebrado").status_code == 400
    assert cliente.get("/exemplos/../app.py").status_code == 404


def test_avaliacao_minima():
    a = aplicacao.AVALIACAO
    assert a["classica"]["tres"] >= 0.95 * a["total"] and a["quantica"]["tres"] >= 0.85 * a["total"]


def test_swap_test_mede_o_quadrado_do_produto_interno():
    g = np.random.default_rng(1)
    m = g.normal(size=(6, 64))
    m /= np.linalg.norm(m, axis=1, keepdims=True)
    assert np.allclose(2 * swap_test(m[0], m) - 1, (m @ m[0]) ** 2)


def test_grover_bate_com_a_formula():
    _, amp, curva = grover(256, [3, 9, 200])
    ang = np.arcsin(np.sqrt(3 / 256))
    assert np.allclose(curva, [np.sin((2 * k + 1) * ang) ** 2 for k in range(len(curva))])
    assert abs((amp ** 2).sum() - 1) < 1e-9 and curva[-1] > 0.95


def test_frases():
    f = le("frases_teste.json")
    regras = aplicacao.ANALISADOR.regras_do_trecho
    assert [x for x in f["violacao"] if not regras(x)] == []
    assert [x for x in f["adequado"] if regras(x)] == []


def test_artigos_da_base_nao_acionam_regras():
    for a in aplicacao.ARTIGOS:
        if a["resumo"]:
            assert not aplicacao.ANALISADOR.regras_do_trecho(f"{a['assunto']}. {a['resumo']} {a['pena']}"), a["numero"]


@pytest.mark.parametrize("modo", MODOS)
@pytest.mark.parametrize("nome,veredito,minimo", [("projeto_inconstitucional", "inconstitucional", 8), ("projeto_constitucional", "constitucional", 0), ("lei_municipal_cria_crime", "inconstitucional", 1)])
def test_pdfs(modo, nome, veredito, minimo):
    r = envia((RAIZ / "exemplos" / f"{nome}.pdf").read_bytes(), modo).get_json()
    assert r["veredito"] == veredito and len(r["achados"]) >= minimo, r["achados"]
    assert r["mapa"]


def test_medida_provisoria():
    pag = ["MEDIDA PROVISÓRIA Nº 1\nO Presidente da República adota a seguinte Medida Provisória:\nArt. 1º Constitui crime vender produto sem nota.\nPena - reclusão, de um a dois anos."]
    r = aplicacao.ANALISADOR.analisa(pag, trechos(pag), "classica")
    assert "Medida provisória não trata de direito penal" in [a["nome"] for a in r["achados"]]


def test_frase_que_atravessa_a_pagina():
    t = trechos(["Art. 1º O condenado por roubo cumprirá prisão", "perpétua em regime fechado. Art. 2º Fim da norma aqui."])
    assert t[0]["pagina"] == 1 and "prisão perpétua" in t[0]["texto"]


def test_importador_descarta_texto_riscado():
    html = """<p>PARTE GERAL</p><p>Anterioridade da Lei</p><p><a name="art1"></a>Art. 1º - Não há crime sem lei anterior.</p>
    <p><strike>Furto antigo</strike></p><p><strike>Art. 2º - Texto revogado.</strike></p><p>Lei penal no tempo</p><p>Art. 2º - Texto vigente. <span style="text-decoration: line-through">riscado</span></p>
    <p>Parágrafo único - Segue.</p><p>Outro nome<p>Art. 2o-A. Artigo com letra.</p><p>Art. 2º-B Outro artigo.</p>"""
    a = {x["numero"]: x for x in extrai(html)}
    assert list(a) == ["1", "2", "2-A", "2-B"]
    assert a["2"]["rubrica"] == "Lei penal no tempo" and "Segue." in a["2"]["texto"]
    assert "revogado" not in a["2"]["texto"] and "riscado" not in a["2"]["texto"] and "Outro nome" not in a["2"]["texto"]
