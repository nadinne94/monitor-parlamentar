# Roadmap do MVP

Referências: [ADR-001 Escopo](adr/0001-escopo-do-mvp.md) · [ADR-002 Stack](adr/0002-stack-tecnologica.md) · [ADR-003 Contrato](adr/0003-contrato-canonico.md) · [ADR-004 Site](adr/0004-gerador-de-site-proprio.md) · [ADR-006 Persistência](adr/0006-persistencia-em-release-do-github.md) · [ADR-007 Proposições](adr/0007-tipos-de-proposicao-e-autoria.md) · [ADR-008 Votações](adr/0008-votacoes-nominais.md) · [ADR-009 Despesas](adr/0009-despesas-da-cota-parlamentar.md) · [ADR-010 Presença](adr/0010-presenca-em-plenario.md)

## Meta

Ter o site no ar, atualizando sozinho, a tempo da nova legislatura: **pipeline operando em fevereiro de 2027** e **primeiro relatório oficial (fevereiro/2027) publicado no início de março de 2027**.

Estimativas em semanas consideram dedicação parcial (cerca de 8 a 10 horas por semana). Ajustar conforme o ritmo real; as datas são referência, não compromisso.

## Princípios

- **Fatia vertical:** cada incremento vai da API até o site publicado. Ao fim de cada um, existe algo funcionando no ar.
- **Risco primeiro:** dúvidas técnicas são resolvidas em spikes curtos *antes* do incremento que depende delas.
- **Cada incremento é uma versão:** tag `v0.N.0` no Git ao concluir.
- **Nenhum incremento começa com o anterior pela metade.**

## Definição de pronto (vale para todos os incrementos)

Um incremento só está pronto quando:

- [ ] Todo o código entrou na `main` via pull request, com CI verde.
- [ ] Ruff sem erros; pre-commit ativo.
- [ ] Testes unitários para a lógica nova (ingestão, validação, mapeamentos).
- [ ] Testes de ingestão rodam contra cassetes gravadas, sem acesso à rede.
- [ ] Modelos dbt novos têm contrato aplicado (quando forem marts) e testes de dados.
- [ ] `uv run monitor pipeline` funciona localmente do zero.
- [ ] Templates novos do site cobertos por testes.
- [ ] Site publicado no GitHub Pages refletindo a entrega.
- [ ] Documentação atualizada (README, metodologia ou ADR, conforme o caso).
- [ ] Tag de versão criada e entrada no `CHANGELOG.md`.

## Spikes (investigação, sem código de produção)

Cada spike tem duração máxima de 1 dia e termina com uma nota em `docs/spikes/` registrando o que foi descoberto.

| Spike | Pergunta a responder | Situação |
|---|---|---|
| **S1: Presença na API** | Qual endpoint da API da Câmara representa melhor a presença em sessões deliberativas do plenário? Como aparecem ausências justificadas? | Concluído em 16/12/2026 (ver docs/spikes/s1-presenca.md) |
| **S2: Persistência no Hugging Face** | É possível ler e gravar Parquet num dataset do Hugging Face a partir do GitHub Actions, com token em Secrets? Há limites que afetem o projeto? | Concluído em 05/11/2026 (ver docs/spikes/s2-persistencia.md) |
| **S3: API de proposições da Câmara** | Como a API de proposições representa tipos e autoria | Concluído em 07/11/2026 (ver docs/spikes/s3-api-proposicoes.md) |
| **S4: Câmara municipal** | A câmara da cidade usa SAPL? Há API ou exportação em formato aberto? O que a prefeitura oferece? | Investigado informalmente em 11/2026: a câmara e a prefeitura da cidade não publicam dados abertos |
| **S5: API de votações da Câmara** | Como a API representa votações nominais, votos e resultado? | Concluído em 08/11/2026 (ver docs/spikes/s5-api-votacoes.md) |
| **S6: API de despesas da Câmara** | Endpoint por deputado ou arquivo anual? Qual a defasagem real dos lançamentos? Como aparecem glosas, valores negativos e o CPF de fornecedores pessoa física? | Concluído em 20/11/2026, com a segunda coleta em 29/11/2026 (ver docs/spikes/s6-api-despesas.md) |

## Incrementos

### Incremento 0: Esqueleto andante · `v0.0.1`

**Status:** concluído em 02/11/2026 (`v0.0.1`).

**Objetivo:** provar que o caminho completo funciona, ainda sem dados reais.

**Escopo**
- Repositório com estrutura de pastas, `pyproject.toml`, `uv.lock`, `.gitignore`, `.env.example`.
- Ruff + pre-commit configurados.
- pytest com um teste trivial.
- Projeto dbt vazio conectado ao DuckDB, com um modelo de exemplo.
- Gerador de site em Python + Jinja2 (ADR-004) com uma página "em construção".
- CLI `monitor` com comandos vazios (`ingest`, `transform`, `site`, `pipeline`).
- `ci.yml`: lint + testes + `dbt build` em todo PR.
- `deploy.yml`: publica o site no GitHub Pages.
- Pasta `docs/adr/` com os três ADRs aceitos.

**Pronto quando:** um push na `main` deixa o CI verde e a página "em construção" aparece no endereço público.

---

### Incremento 1: Deputados de MG · `v0.1.0`

**Status:** concluído em 05/11/2026 (`v0.1.0`).

**Desvios em relação ao plano:**
- A persistência dos dados brutos no Hugging Face foi adiada para antes do Incremento 4 (ADR-005).
- A ingestão usa só a lista de deputados: `nome_civil` fica nulo, e o detalhe de cada deputado entra no Incremento 6 (ver `docs/spikes/s0-api-deputados.md`).
- A ingestão consulta os deputados em exercício, sem o parâmetro de legislatura, que entra no Incremento 6 junto com o histórico.
- Não foi criado um `pipeline.yml` separado: o `deploy.yml` já executa o pipeline completo a cada merge e tem disparo manual (`workflow_dispatch`).
- A instabilidade da API (respostas 504) apareceu já neste incremento e foi tratada com novas tentativas no cliente e mensagens claras na CLI.
- A primeira versão do `resumo_mensal_parlamentar` não foi criada. Cada métrica ganhou depois um resumo próprio: `resumo_votacoes_mes` (ADR-008), `resumo_despesas_mes` (ADR-009) e, no Incremento 5, `resumo_presenca_mes` (ADR-010).

**Objetivo:** primeira fatia real, que valida a arquitetura inteira.

**Escopo**
- `ingestion/core/`: cliente HTTP genérico com retry, backoff, paginação e log estruturado. **É a parte mais testada do projeto.**
- Ingestão da lista de deputados de MG, validada com Pydantic, gravada em Parquet.
- Modelos dbt: staging da Câmara → adaptador → `dim_parlamentar` e `dim_mes` com contrato aplicado.
- `sources.yaml` com a fonte `camara_api` ativa.
- Site: página inicial com a lista da bancada e uma página por deputado (nome, foto, partido), gerada por template.
- `pipeline.yml` com disparo manual (`workflow_dispatch`).

**Pronto quando:** o pipeline disparado no Actions coleta, transforma e publica as páginas de todos os deputados de MG.

---

### Incremento 2: Proposições · `v0.2.0`

**Status:** concluído em 08/11/2026 (`v0.2.0`).

**Desvios em relação ao plano:**
- A instabilidade da API da Câmara (erros 504 de mais de meia hora) levou a duas mudanças antes das proposições: o cliente HTTP passou a respeitar o `retry-after`, e a persistência dos dados brutos, prevista para antes do Incremento 4, foi antecipada, com o destino trocado do Hugging Face para uma release do GitHub (spike S2, ADR-006, que substitui o ADR-005).
- O ADR dos tipos de proposição passou a ser o ADR-007, por causa do ADR-006.
- O spike S3 mostrou que um quarto dos itens da API são documentos de relatoria e que a coautoria é comum. O ADR-007 separou as categorias e os papéis de autoria.
- A consulta por UF traz também as proposições em que um deputado de MG é só coautor. A alternativa de uma consulta por deputado não foi necessária.
- Relatoria e requerimentos procedimentais são coletados e guardados, mas não exibidos no site.
- O mês corrente aparece como os demais, embora ainda esteja em andamento (ver o backlog).
- A primeira versão do `resumo_mensal_parlamentar` não foi criada. Cada métrica ganhou depois um resumo próprio: `resumo_votacoes_mes` (ADR-008), `resumo_despesas_mes` (ADR-009) e, no Incremento 5, `resumo_presenca_mes` (ADR-010).

**Antes de começar:**
- **Resolvido:** tipos de proposição e autoria definidos no ADR-007, a partir do spike S3.
- ADR-007 definindo quais tipos de proposição contam (`tipo_categoria`) e como tratar autoria e coautoria.

**Escopo**
- Ingestão das proposições de autoria dos deputados de MG.
- `fato_proposicao` com contrato e testes (`accepted_values` em `tipo_categoria` e `papel_autoria`).
- Primeira versão do `resumo_mensal_parlamentar` (colunas de proposição; demais nulas).
- Site: bloco "Proposições do mês" na página do deputado, com navegação entre meses.

**Pronto quando:** é possível abrir a página de um deputado, escolher um mês de 2026 e ver as proposições apresentadas.

---

### Incremento 3: Votos nominais · `v0.3.0`

**Status:** concluído em 15/11/2026 (`v0.3.0`).

**Desvios em relação ao plano:**
- A coluna `votos_registrados` no resumo deu lugar ao `resumo_votacoes_mes`, que informa quantas votações o Plenário fez no mês e quantas foram nominais. Assim, um número pequeno de votações nominais não parece pouca atividade (ADR-008).
- A primeira coleta de três meses revelou casos fora do spike: uma votação secreta, votações cuja lista de votos responde 404 e 149 registros automáticos sem evento. Os três foram tratados num PR de correção e registrados no ADR-008.
- Cinco tipos de proposição de Plenário apareceram sem classificação e entraram no seed como relatoria (ADR-007).
- A proposição afetada por cada votação entrou num passo próprio, depois do site. Um teste de dados garante a premissa de uma proposição por votação.
- O contrato ficou na versão 1.2.0, publicada pela primeira vez nesta release.

**Escopo**
- Ingestão das votações nominais do plenário e dos votos individuais.
- Mapeamento dos valores da API para o vocabulário de `voto`, com teste unitário para cada valor.
- `fato_voto` com contrato e testes.
- Resumo: coluna `votos_registrados`.
- Site: bloco "Como votou", listando cada votação do mês e o voto do deputado.

**Resolvido:** votações nominais definidas no ADR-008, a partir do spike S5

**Pronto quando:** a página mostra os votos do mês com descrição legível de cada votação.

---

### Incremento 4: Despesas da cota parlamentar · `v0.4.0`

**Status:** concluído em 11/12/2026 (`v0.4.0`).

**Desvios em relação ao plano:**
- O teste `valor_liquido >= 0` não serviria: a API publica o líquido com o sinal invertido em quase todas as categorias, e as passagens SIGEPA têm créditos. O seed `mapa_categorias_despesa` corrige o sinal por categoria, e o teste passou a ser "negativo só em categoria permitida" (ADR-009).
- As despesas têm janela própria de 5 meses de reprocessamento, e não os 3 das outras métricas, para que o mês mais antigo apareça fechado no site (ADR-009).
- No lugar da coluna `despesa_total` num resumo geral, entrou a tabela `resumo_despesas_mes`, com o total, a data de fechamento e o mês fechado. O contrato foi para a versão 1.3.0.
- A primeira coleta real revelou glosas nulas, todas da complementação do auxílio-moradia. O auxílio ficou positivo, como a API publica, e não negativo, como o arquivo anual (ADR-009).
- O primeiro deploy com as despesas parou num caso do Incremento 3: uma urgência com duas proposições afetadas. A correção entrou antes de seguir, junto com sete tipos de proposição novos (ADR-008 e ADR-007).
- O passo de dbt foi dividido em dois: premissas da fonte primeiro, contrato depois.
- Concluído cerca de um mês antes do alvo.

**Resolvido:** despesas da cota definidas no ADR-009, a partir do spike S6

**Escopo**
- Ingestão das despesas da CEAP.
- `fato_despesa` com contrato e testes (ex.: `valor_liquido >= 0`).
- Mascaramento de CPF de fornecedor pessoa física (teste unitário obrigatório).
- Regra de `mes_fechado`: um mês só é marcado como fechado após o período de defasagem definido (documentar o critério).
- Resumo: coluna `despesa_total`.
- Site: bloco "Gastos da cota", total do mês e detalhamento por categoria, com aviso quando o mês ainda não está fechado.

**Pronto quando:** a página mostra os gastos por categoria, sem CPF exposto, e sinaliza meses em aberto.

---

### Incremento 5: Presença · `v0.5.0`

**Status:** em andamento. Spike S1 e ADR-010 concluídos em 16/12/2026; ingestão das sessões e dos presentes do Plenário pela API v2 em 17/12/2026 (#63).

**Estimativa:** 2 semanas · **Alvo:** fim de janeiro/2027

**Por que é a última métrica:** é a de maior risco de interpretação (ausências justificadas, tipos de sessão). O spike S1 resolveu a dúvida técnica cedo; a implementação vem quando o restante já está estável.

**Resolvido:** presença definida no ADR-010, a partir do spike S1.

**Escopo**
- Ingestão das sessões do Plenário e dos presentes de cada sessão deliberativa (API v2).
- Ingestão da frequência do dia e da justificativa pelo serviço antigo (`SitCamaraWS`), com a ligação da matrícula ao `id`.
- Testes de dados para cada premissa do spike (ADR-010, seção 7), incluindo a concordância entre as duas fontes.
- `fato_presenca` e `resumo_presenca_mes` no contrato canônico (versão 1.4.0), sem `taxa_presenca`.
- Site: bloco "Presença" em cada mês, com as contagens e a lista das sessões, sempre separando ausência justificada de ausência, sem o motivo da justificativa, sem percentual e com link para o portal da Câmara.

**Pronto quando:** as quatro métricas do ADR-001 aparecem na página de cada deputado.

---

### Incremento 6: Operação autônoma · `v1.0.0`

**Status:** Não iniciado.

**Estimativa:** 1 a 2 semanas · **Alvo:** início de fevereiro/2027

**Objetivo:** transformar o sistema em produto que roda sozinho.

**Escopo**
- `pipeline.yml` agendado semanalmente, reprocessando a janela de cada métrica (3 meses; 5 para as despesas, ADR-009).
- Falha no pipeline abre automaticamente uma issue no GitHub.
- Detalhe de cada deputado (endpoint `/deputados/{id}`): preenche `nome_civil`, traz `situacao` e `condicaoEleitoral` (titular ou suplente) e descarta o CPF na ingestão, com teste próprio. Ver `docs/spikes/s0-api-deputados.md`.
- Página de metodologia no site: o que cada métrica mede, de onde vem, limitações conhecidas e data da última atualização.
- Tratamento da virada de legislatura: testes para deputados que saem, que entram, suplentes e mudança de partido.
- Cargo com o gênero informado no detalhe de cada deputado ("Deputado federal" ou "Deputada federal").
- README final do projeto, como no projeto anterior.

**Pronto quando:** o pipeline roda por duas semanas seguidas sem intervenção, e a nova bancada de MG empossada em 1º de fevereiro aparece corretamente no site.

---

### Marco: primeiro relatório oficial

**Início de março/2027:** relatório de fevereiro/2027 publicado. A partir daqui, o projeto entra em operação contínua.

## Depois do MVP (backlog, sem ordem definida)

Cada item vira um novo incremento, com spike e ADR quando necessário:

- Senado Federal (exige ADR sobre identidade de pessoa entre fontes).
- Câmara municipal e prefeitura (depende do spike S4).
- Emendas parlamentares via Portal da Transparência.
- Ampliação para todos os estados.
- Votações em comissões.
- Busca por nome de parlamentar no site.
- Publicação dos marts como dataset aberto documentado.
- Votações explicadas em linguagem simples: o que significava votar Sim ou Não em cada votação, distinguindo votações procedimentais (urgência, destaques) das de mérito, com neutralidade e link para a fonte oficial.
- Cruzamento das despesas da cota parlamentar com os dados abertos de CNPJ da Receita Federal (contexto sobre os fornecedores), com cuidado com LGPD e com a apresentação de fatos, não de acusações.
- Publicação dos dados tratados (marts) como dataset aberto no Hugging Face (ver ADR-006).
- Marcar o mês corrente como parcial no site, enquanto ele estiver em andamento.
- Histórico no site: mostrar os meses anteriores à janela de reprocessamento, recuperando da release os arquivos já coletados. Hoje o site só mostra os meses coletados na execução (ver a atualização do ADR-009).

## Revisão do roadmap

Revisar este documento ao fim de cada incremento: atualizar estimativas com o tempo real gasto e reordenar o backlog se necessário. Mudanças de escopo do MVP exigem atualização do ADR-001.
