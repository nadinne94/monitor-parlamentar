# ADR-010: Presença em sessões deliberativas do Plenário

- **Status:** Aceito
- **Data:** 2026-12-16
- **Decisora:** Nadinne
- **Relacionado:** [ADR-001](0001-escopo-do-mvp.md), [ADR-003](0003-contrato-canonico.md), [ADR-006](0006-persistencia-em-release-do-github.md), [ADR-007](0007-tipos-de-proposicao-e-autoria.md), [ADR-008](0008-votacoes-nominais.md), [ADR-009](0009-despesas-da-cota-parlamentar.md), spike S1 (`docs/spikes/s1-presenca.md`)

## Contexto

O ADR-001 definiu a presença em sessões deliberativas do Plenário como uma das quatro métricas do MVP e pediu que ela separasse "ausente" de "ausência justificada". O ADR-003 previu o `fato_presenca` com uma linha por sessão × parlamentar e o vocabulário `presente`, `ausente`, `ausencia_justificada`. O spike S1 comparou duas fontes na bancada de MG, de setembro a dezembro de 2026, e mostrou que:

- **A API v2** (`/eventos?idOrgao=180` e `/eventos/{id}/deputados`) lista as sessões do Plenário com `id`, tipo e situação, e, para cada sessão, só os **presentes**. Quem faltou não aparece, com ou sem justificativa.
- **O serviço antigo** (`SitCamaraWS/sessoesreunioes.asmx/ListarPresencasDia`, em XML) lista, por dia e UF, **todos os deputados em exercício**, com a frequência no dia, a frequência em cada sessão e a justificativa. A justificativa só existe no nível do dia; na sessão, os valores são só `Presença` e `Ausência`. O deputado é identificado pela matrícula, que o `Deputados.asmx/ObterDeputados` liga ao `id` da API v2, mas só para quem está em exercício hoje.
- **O dia não é a sessão:** em 02/09/2026, com duas sessões deliberativas, três deputados estiveram em só uma e receberam `Presença` no dia.
- **As duas fontes concordam:** em 28 dias com sessão, a presença no serviço antigo e a lista da API v2 bateram deputado a deputado. As únicas diferenças foram de um deputado que deixou a Câmara em setembro e não tem mais a matrícula ligada ao `id`.
- **Só as sessões deliberativas têm presença.** As solenes vêm com 0 presentes na API v2 e não aparecem no serviço antigo.
- **A API v2 publica a lista de uma sessão em andamento**, ainda incompleta. O serviço antigo publica o dia depois que ele termina: em 16/12/2026, tinha o dia 15 e não o 16.
- As justificativas da amostra foram `Missão Autorizada` e `Licença para Tratamento de Saúde`. O campo `presencaExterna` veio 0 em todos os registros.
- O serviço antigo é lento e instável: várias consultas passaram de 30 segundos e precisaram de nova tentativa.

Presença é a métrica com maior risco de interpretação do projeto. Uma ausência em missão oficial apresentada como falta, ou uma licença de saúde exposta ao lado do nome, pode ser injusta com uma pessoa real.

## Decisão

### 1. Que sessões contam

- Só os eventos do Plenário (órgão 180) do tipo **`Sessão Deliberativa`** e com situação **encerrada**: `Encerrada`, `Encerrada (Final)`, `Encerrada (Termo)` ou `Encerrada (Comunicado)`.
- Sessões solenes, de debates, preparatórias e de eleição não contam: não têm registro de presença.
- Sessões em andamento, suspensas, convocadas ou canceladas não contam. Uma sessão em andamento entra na primeira coleta depois de encerrada.

### 2. A unidade

Uma linha por **sessão × deputado**, o grão do ADR-003. O dia não serve como unidade: esconde a falta numa das sessões de um dia com mais de uma.

### 3. As fontes

Cada fonte entra com o que só ela tem:

| Dado | Fonte |
|---|---|
| as sessões (`id`, data, tipo, situação) | API v2, `/eventos?idOrgao=180` |
| os presentes de cada sessão | API v2, `/eventos/{id}/deputados` |
| os deputados em exercício em cada dia | serviço antigo, `ListarPresencasDia` |
| a justificativa | serviço antigo, `ListarPresencasDia` (por dia) |
| matrícula → `id` | serviço antigo, `ObterDeputados` |

O serviço antigo é consultado uma vez por dia com sessão deliberativa encerrada, para a UF do `sources.yaml`.

### 4. O status de cada deputado em cada sessão

As linhas do `fato_presenca` são os deputados da lista do serviço antigo no dia, ligados à `dim_parlamentar`, × as sessões deliberativas encerradas do dia. O status sai nesta ordem:

1. está na lista de presentes da sessão na API v2 → `presente`;
2. não está, e o dia é `Ausência justificada` no serviço antigo → `ausencia_justificada`;
3. não está, e o dia não tem justificativa → `ausente`.

A justificativa do dia vale para todas as sessões do dia. Isso não distorce nada: um dia com justificativa é um dia sem presença em nenhuma sessão (seção 7).

### 5. Dias ainda não publicados no serviço antigo

Uma sessão encerrada cujo dia ainda não tem registro no serviço antigo fica de fora da coleta, com uma linha no log. Ela entra na execução seguinte.

### 6. Falhas do serviço antigo

O cliente do serviço antigo tenta de novo, como o da API v2. Se um dia não vier, a ingestão da fonte `camara_api` falha, e o pipeline usa a última coleta guardada na release (ADR-006). Não há modo degradado, nem um quarto valor de `status_presenca` para "justificativa desconhecida".

### 7. Testes de dados

Cada premissa do spike tem um teste que para o build no dia em que deixar de valer:

- O tipo de todo evento do Plenário coletado está entre os 9 tipos de sessão da tabela `/referencias/eventos/codTipoEvento` da API v2.
- O número de sessões de cada dia no serviço antigo é o de sessões deliberativas encerradas do dia na API v2.
- Um deputado tem `Presença` no dia, no serviço antigo, se e somente se está na lista de presentes de pelo menos uma sessão do dia na API v2.
- Todo deputado da `dim_parlamentar` que aparece no serviço antigo tem a matrícula ligada a um `id`.
- A chave sessão × parlamentar é única, e `status_presenca` só aceita os valores do ADR-003.

### 8. O modelo

- **`fato_presenca`**: as colunas do ADR-003. A `sessao_sk` vem do `id` do evento na API v2; `tipo_sessao` é o tipo da API v2; `justificativa` é o texto do serviço antigo, nulo quando não há.
- **`resumo_presenca_mes`**: uma linha por parlamentar × mês, com `sessoes_total`, `sessoes_presente`, `ausencias_justificadas` e `ausencias`. Segue o caminho do `resumo_votacoes_mes` (ADR-008) e do `resumo_despesas_mes` (ADR-009).
- `sessoes_total` conta só as sessões em que o deputado estava em exercício, ou seja, em que aparece no serviço antigo. Um suplente que assumiu no meio do mês é comparado só às sessões do seu período.
- **Sem `taxa_presenca`.** A taxa obriga a decidir se a ausência justificada entra no denominador, e qualquer escolha distorce: quem estava em missão oficial ficaria igual a quem faltou sem motivo, ou acima de quem compareceu.
- Um mês sem sessão deliberativa tem `sessoes_total = 0`, porque a fonte fornece a métrica (ADR-003, seção 5).
- As duas tabelas entram no contrato canônico, uma mudança compatível pela seção 6 do ADR-003. O contrato passa à versão 1.4.0.

### 9. Janela

A presença usa a janela padrão de 3 meses do ADR-007, sem `mes_fechado`. Uma justificativa registrada até cerca de dois meses depois da sessão é capturada pelo reprocessamento. As cópias diárias da release (ADR-006) vão mostrar a defasagem real; se uma `Ausência` virar `Ausência justificada` fora da janela, este ADR é atualizado.

### 10. O que o site mostra

- Um bloco "Presença" na página do deputado, para cada mês, com as contagens: "Presente em 9 de 10 sessões deliberativas · 1 ausência justificada · 0 ausências".
- A lista das sessões do mês, com a data e o status de cada uma, **sempre separando ausência justificada de ausência**.
- **Sem o motivo da justificativa.** Ele fica no `fato_presenca`, mas o site não o exibe: uma licença para tratamento de saúde ao lado do nome e da foto expõe mais do que a métrica precisa. O mesmo cuidado do ADR-009 com o CPF.
- Um link para a página de presença do deputado no portal da Câmara, onde estão os motivos.
- **Sem** percentual, sem comparações entre deputados e sem rankings.

### 11. Pontos em aberto

- A defasagem da justificativa (seção 9).
- Se o serviço antigo será desativado. Se for, a justificativa e a lista de quem está em exercício precisam de outra fonte, e este ADR é revisto.
- O significado de `presencaExterna`, sempre 0 na amostra.

## Alternativas consideradas

**Só a API v2.** Rejeitada: não tem ausência justificada, e a ausência teria de ser deduzida comparando os presentes com a bancada de hoje, que não é a de cada dia.

**Só o serviço antigo.** Rejeitada: a sessão vem só como texto, sem identificador, e ligar as sessões de um dia às da API v2 dependeria da ordem em que aparecem. Sem a API v2, também não haveria como conferir os dados de uma fonte instável.

**O dia como unidade.** Rejeitada: esconde a falta numa das sessões de um dia com duas, como em 02/09/2026.

**Modo degradado quando o serviço antigo falha.** Rejeitada: pediria um quarto status e um aviso a mais no site, para uma falha que a coleta guardada na release já cobre.

**Exibir o motivo da justificativa.** Rejeitada no MVP, pela exposição de licenças de saúde. Exibir só a `Missão Autorizada` também foi rejeitado: faria a ausência justificada sem motivo exibido parecer suspeita.

**Taxa de presença.** Rejeitada (seção 8). A coluna `taxa_presenca` do ADR-003 fazia parte do `resumo_mensal_parlamentar`, que não foi criado.

**`mes_fechado` com prazo fixo, como nas despesas.** Adiada: não há norma de prazo conhecida nem medida da defasagem.

## Consequências

**Positivas**
- Toda ausência justificada fica separada da ausência, como pede o ADR-001.
- As duas fontes se conferem a cada execução: se deixarem de concordar, o build para.
- Um deputado em missão oficial ou de licença não aparece como faltoso, e o motivo da licença não sai no site.

**Negativas / riscos**
- O projeto passa a depender de um serviço mais antigo, lento e instável. Uma falha dele faz a fonte `camara_api` inteira usar a última coleta guardada.
- Uma sessão encerrada só aparece no site depois que o serviço antigo publica o dia, normalmente no dia seguinte.
- Deputados que saíram da bancada ficam de fora até o Incremento 6, como nas outras métricas.
