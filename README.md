# ⚖️ RAG do Código Penal do Brasil

Dashboard em Python e Flask para consultar o Código Penal em linguagem comum e anexar um PDF para saber se há indícios de inconstitucionalidade. Tem duas abas: 🖥️ Computação Clássica e ⚛️ Computação Quântica (simulada).

![Qualidade, Agilidade e Simplicidade, com o diploma em Ciência de Dados](static/img/anexo.png)

## 📞 Meus Contatos

- 🌐 [www.inforpop.com](https://www.inforpop.com)
- 📱 WhatsApp: [55 21 99961-8643](https://wa.me/5521999618643)
- ✉️ Email: inforpop@hotmail.com
- 🔗 LinkedIn: [Pedro Paulo Ribeiro](https://www.linkedin.com/in/pedro-paulo-ribeiro-pcd-1451498/)

## ▶️ Como rodar

Precisa do Python 3.11 ou mais novo.

```bash
python -m venv venv
venv\Scripts\activate          # Windows
source venv/bin/activate       # Linux ou macOS
pip install -r requirements.txt
python app.py
```

Abra http://127.0.0.1:5000

## 📚 Texto completo da lei

A base que acompanha o projeto tem 165 artigos **resumidos**, com penas conferidas no Planalto em 24/12/2026. Para juntar o texto oficial e completo:

```bash
python atualizar_codigo_penal.py
```

Se o Planalto recusar a conexão, salve a [página do Código Penal](https://www.planalto.gov.br/ccivil_03/decreto-lei/del2848compilado.htm) pelo navegador e rode:

```bash
python atualizar_codigo_penal.py --arquivo pagina.html
```

O script recusa a gravação se reconhecer menos de 300 artigos. Confira alguns artigos depois da primeira carga. Os resumos e as penas não mudam sozinhos: quando a lei mudar, edite `dados/codigo_penal.json`.

## 🧠 Como funciona

| Etapa | Clássica | Quântica simulada |
|---|---|---|
| Recuperação | BM25 | Amplitudes em 6 qubits, SWAP test (13 qubits) e Grover |
| Resposta | Artigo recuperado, com pena, lei e decisão do STF | Igual |
| PDF: resultado | 33 temas constitucionais verificados por regras | As mesmas regras |
| PDF: mapa de princípios | Cosseno | SWAP test |

A parte quântica é calculada em NumPy, num computador comum. Ela mostra o algoritmo, mas não é mais rápida que a clássica.

## 📎 Resultado do PDF

- ❌ **Com indícios de inconstitucionalidade**: um trecho contraria regra expressa da Constituição ou decisão do STF.
- ⚠️ **Inconclusivo**: há ponto controvertido que pede leitura jurídica.
- ✅ **Provavelmente constitucional**: nenhuma das regras foi acionada. Isso não garante que a norma seja válida.
- ℹ️ **Fora do tema penal**: o PDF não trata de direito penal.

O PDF precisa ter texto (não pode ser só imagem), até 10 MB e 80 páginas. Ele é lido na memória e não fica guardado.

## 🎯 Qualidade medida

Com perguntas e frases novas, antes dos ajustes finais:

- busca clássica: artigo certo entre os três primeiros em 19 de 25 perguntas; quântica, 18 de 25;
- regras do PDF: 11 de 15 violações encontradas e 1 alarme falso em 15 frases corretas.

Os erros foram corrigidos e essas frases entraram nos testes. Textos com redação diferente ainda podem escapar.

```bash
pip install pytest
python -m pytest tests
```

## 🤖 Resposta redigida por IA (opcional)

Sem chave, o projeto funciona e responde com o conteúdo da base. Para o Claude redigir a resposta, defina a variável de ambiente `ANTHROPIC_API_KEY` (e, se quiser, `ANTHROPIC_MODEL`). A pergunta vai para a API; o PDF não. Nunca coloque a chave no GitHub.

## 🚀 Heroku

```bash
git init && git add . && git commit -m "RAG do Código Penal"
heroku create nome-do-app
git push heroku HEAD:main
```

Rode `atualizar_codigo_penal.py` no seu computador antes do commit: arquivos criados dentro do Heroku somem quando ele reinicia.

## ⚠️ Aviso

Ferramenta educativa. A triagem não substitui parecer de advogado. Quem declara uma lei inconstitucional é o Poder Judiciário.
