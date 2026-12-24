"""Tratamento de texto em português e vetores TF-IDF."""
import re
import unicodedata

import numpy as np

PARADAS = set("""a o as os um uma uns umas de da do das dos em na no nas nos por para com sem sob sobre
e ou que se ao aos pela pelo pelas pelos seu sua seus suas ele ela eles elas isto isso esse essa este esta
quem qual quais quando como onde quanto quantos quantas porque foi ser sera e eh esta sao tem ter ha mais
menos muito ja nao sim me meu minha te voce eu nos lhe lhes entre ate depois antes outro outra outros outras
crime crimes pena penas artigo artigos art codigo penal lei brasil brasileiro alguem pessoa pessoas
fazer faz fala diz dizer explica explique acontece caso pode posso quero saber sobre preve punicao""".split())

SUFIXOS = sorted("""amentos imentos amento imento acoes acao icoes icao adores ador antes ante idades idade
mente ados adas idos idas ado ada ido ida arem erem irem ando endo indo aram eram iram ar er ir ou am em ei
os as es a o e s""".split(), key=len, reverse=True)

# Linguagem do dia a dia -> termos usados no Código Penal.
SINONIMOS = [
    (r"\bmat(ar|ou|ei|a|am|aram)\b|\bassassin", "homicidio"),
    (r"(mat|assassin)\w*.{0,30}(espos|mulher|namorad|companheir|ex-)", "feminicidio feminicidio mulher sexo feminino"),
    (r"\bassalt", "roubo violencia ameaca subtrair"),
    (r"\bpix\b|\bgolpista|\bgolpe (d[eo] )?(pix|internet|whatsapp|celular|cartao|falso)|\bengan", "estelionato fraude eletronica golpe"),
    (r"(compr|receb|vend)\w*.{0,30}(roubad|furtad)", "receptacao produto adquirir"),
    (r"\b(xing|insult)", "injuria dignidade decoro honra"),
    (r"\b(boato|fofoca|mancha|fama)", "difamacao reputacao honra"),
    (r"acus\w* fals|fals\w* acus", "calunia falsamente fato definido"),
    (r"\bpropina", "corrupcao vantagem indevida"),
    (r"(oferec|dar|dei|deu|pag)\w*.{0,30}(guarda|policial|fiscal|juiz|funcionario)", "corrupcao ativa suborno oferecer prometer vantagem funcionario"),
    (r"\b(bat(er|eu|i)|espanc|agred|soco|machuc)", "lesao corporal agressao ofender integridade"),
    (r"\bstalk|\bpersegu", "perseguicao stalking reiteradamente"),
    (r"\bnudes?\b|fotos? intim", "divulgacao nudez intimas consentimento"),
    (r"\bvaz(ar|ou|aram)", "divulgacao divulgar"),
    (r"\b(hack|raque)", "invasao dispositivo informatico"),
    (r"\bmaioridade|quantos anos.{0,40}respond|idade", "menores dezoito anos inimputaveis"),
    (r"tempo maximo|maximo de (prisao|cadeia|anos)", "limite cumprimento 40 anos"),
    (r"\bprescrev|\bcaduc", "prescricao prescricao prazos sentenca final maximo"),
    (r"\bajudar\b.{0,30}(ferid|acident)|\bsocorr", "omissao socorro assistencia"),
    (r"\bdesvi\w*.{0,20}(dinheiro|verba)", "peculato"),
    (r"(carteira|identidade|cnh|documento|diploma|rg)\w*.{0,20}fals\w*|fals\w*.{0,20}(carteira|identidade|cnh|documento|diploma)", "documento falso"),
    (r"\b(fogo|queimar|incendi)", "incendio"),
    (r"\bcas(ar|ou|ado)\b.{0,20}(duas|outra|dois)|duas esposas", "bigamia casamento"),
    (r"\bbitcoin|\bcripto", "ativos virtuais criptomoedas"),
    (r"\bpensao\b", "abandono material alimenticia"),
    (r"\bmentir|\bmentiu|\bmentira", "falso testemunho afirmacao falsa"),
    (r"\bdesrespeit\w*|\bofend\w*.{0,20}(servidor|funcionario|policial)", "desacato desacatar funcionario"),
    (r"\bresgate", "extorsao sequestro resgate"),
    (r"\bvandal|\bquebrar|\bpich", "dano destruir vandalismo"),
    (r"\bcurandeir|\bcurador espiritual", "curandeirismo"),
    (r"\bfurt", "furto subtrair movel"),
    (r"dinheiro falso|nota falsa|notas falsas", "moeda falsa papel-moeda moeda"),
    (r"falso (medico|dentista|veterinario)", "exercicio ilegal medicina profissao"),
    (r"quebr\w*.{0,20}(braco|perna|nariz|dente)|luta corporal", "lesao corporal grave agressao ofender integridade"),
    (r"(caixa|empregado|funcionario|contador)\w*.{0,40}(dinheiro|valor).{0,15}(empresa|loja|patrao)", "apropriacao indebita apropriar emprego oficio profissao posse"),
    (r"(encontr|ach)(ei|ou|ar)\b.{0,40}(rua|chao|devolv)|\bdevolvi|coisa achada", "apropriacao achada perdida coisa"),
    (r"(pass(ou|ar) a mao|encox|apalp)", "importunacao sexual ato libidinoso anuencia"),
    (r"(filho|crianca|bebe|idoso).{0,30}(sozinh|abandon)", "abandono incapaz cuidado guarda"),
    (r"(servidor|funcionario).{0,30}(vaz|revel).{0,30}(sigil|segred|inform)", "violacao sigilo funcional revelar segredo"),
    (r"espalh\w*.{0,20}(doenca|virus)", "epidemia propagacao germes patogenicos"),
    (r"(invad|entr)\w*.{0,20}(casa|apartamento|quintal)", "violacao domicilio casa alheia entrar permanecer"),
    (r"\bameac(ou|ar|a|ando|ado)\b", "ameaca ameaca causar mal injusto grave"),
    (r"\bplagi|\bpirata", "violacao direito autoral autor"),
    (r"\bestuprador", "estupro constranger conjuncao carnal"),
    (r"doen(te|ca) menta", "inimputaveis doenca mental isento"),
    (r"(sequestr|prend)\w*.{0,40}sem (pedir|resgate)", "carcere privado privar liberdade sequestro resgate"),
    (r"cheque", "estelionato cheque fundos"),
    (r"sequestro relampago", "extorsao restricao liberdade"),
]


def normaliza(texto):
    t = unicodedata.normalize("NFD", texto.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    t = t.replace("–", "-").replace("—", "-").replace("º", "").replace("ª", "").replace("°", "")
    return re.sub(r"\s+", " ", t).strip()


def radical(p):
    for s in SUFIXOS:
        if p.endswith(s) and len(p) - len(s) >= 3:
            return p[: -len(s)]
    return p


def tokens(texto):
    brutos = re.findall(r"[a-z0-9]+", normaliza(texto))
    return [radical(p) for p in brutos if p not in PARADAS and (len(p) > 2 or p.isdigit())]


def expande(pergunta):
    n = normaliza(pergunta)
    extra = " ".join(alvo for padrao, alvo in SINONIMOS if re.search(padrao, n))
    return tokens(pergunta), tokens(extra)


class Tfidf:
    """TF-IDF normalizado, feito em NumPy para manter a instalação leve."""

    def __init__(self, listas):
        self.voc = {t: i for i, t in enumerate(sorted({t for l in listas for t in l}))}
        n = len(listas)
        df = np.zeros(len(self.voc))
        for l in listas:
            for t in set(l):
                df[self.voc[t]] += 1
        self.idf = np.log((1 + n) / (1 + df)) + 1
        self.matriz = np.vstack([self.vetor(l) for l in listas])

    def vetor(self, lista):
        v = np.zeros(len(self.voc))
        for t in lista:
            i = self.voc.get(t)
            if i is not None:
                v[i] += 1
        v = np.where(v > 0, 1 + np.log(np.maximum(v, 1)), 0) * self.idf
        norma = np.linalg.norm(v)
        return v / norma if norma else v
