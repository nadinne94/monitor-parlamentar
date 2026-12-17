# Spike S1: presença em plenário na API da Câmara

- **Data:** 2026-12-16
- **Pergunta:** qual fonte da Câmara representa melhor a presença dos deputados de MG nas sessões deliberativas do Plenário, e como aparecem as ausências justificadas?
- **Script:** `docs/spikes/scripts/s1_coleta_presenca.py`

## API v2: sessões e presentes

    GET /api/v2/eventos?idOrgao=180&dataInicio=...&dataFim=...&itens=100
    GET /api/v2/eventos/{id}/deputados

- O Plenário é o órgão 180. Eventos por mês: setembro 6 (4 deliberativas), outubro 5 (5), novembro 25 (11 deliberativas e 14 solenes), dezembro até 16/12 20 (10 deliberativas, uma delas em andamento, e 10 solenes).
- A lista de deputados de cada evento é a lista de **presentes**. Cada item traz `id`, `nome`, `siglaPartido`, `siglaUf`, `idLegislatura` e `urlFoto`.
- As sessões solenes vêm com 0 presentes: não há registro de presença.
- **Não há ausência justificada:** quem não está na lista faltou, com ou sem justificativa.

## Serviço antigo: frequência e justificativa

    GET https://www.camara.leg.br/SitCamaraWS/sessoesreunioes.asmx/ListarPresencasDia
        ?data=dd/mm/aaaa&numMatriculaParlamentar=&siglaPartido=&siglaUF=MG

- XML, um `<parlamentar>` por deputado da UF, com a frequência no dia (`descricaoFrequenciaDia`), a `justificativa`, `presencaExterna` e a frequência em cada sessão do dia.
- Valores no dia: `Presença`, `Ausência`, `Ausência justificada`. Na sessão, só `Presença` e `Ausência`: **a justificativa fica só no nível do dia.**
- Só lista as sessões deliberativas: em 24/11, com 2 solenes e 1 deliberativa, o serviço mostra 1 sessão.
- Identifica o deputado pela matrícula (`carteiraParlamentar`). O `SitCamaraWS/Deputados.asmx/ObterDeputados` liga a matrícula (`matricula`) ao `id` da API v2 (`ideCadastro`).
- Lento e instável: várias consultas passaram de 30 segundos e precisaram de nova tentativa.

## Comparação das duas fontes (MG)

| Mês | Dias com sessão | Presença | Ausência | Ausência justificada | Divergências |
|---|---|---|---|---|---|
| 2026-09 | 3 | 156 | 1 | 2 | 0 |
| 2026-10 | 5 | 255 | 6 | 4 | 0 |
| 2026-11 | 11 | 558 | 9 | 16 | 0 |
| 2026-12 (até 15/12) | 9 | 461 | 1 | 15 | 0 |

- Justificativas: `Missão Autorizada` (2 em setembro, 4 em outubro, 12 em novembro, 12 em dezembro) e `Licença para Tratamento de Saúde` (4 em novembro, 3 em dezembro, todas de um mesmo deputado em dias seguidos).
- Divergências: as 6 de setembro são de um deputado que deixou a Câmara em 14/09. O `ObterDeputados` só traz quem está em exercício hoje, e a matrícula dele ficou sem `id`. Os totais de presentes batem nos 3 dias.
- Dias com mais de uma sessão deliberativa: 1 (02/09, extraordinárias nº 158 e 159). Três deputados estiveram em só uma das duas e receberam `Presença` no dia: **o dia marca presença em pelo menos uma sessão**.
- `presencaExterna`: sempre 0.

## Defasagem

- A segunda rodada de dezembro não foi feita, e a defasagem da justificativa não foi medida.
- Em 16/12, às 12h36, a sessão `85774` estava `Em Andamento` na API v2, já com 298 presentes (27 de MG). O serviço antigo tinha o dia 15/12 e não o 16/12: **a API v2 publica durante a sessão, e o serviço antigo, depois do dia**.
- A situação das sessões encerradas varia: `Encerrada` e `Encerrada (Final)` apareceram em dezembro.

## Conclusões para o ADR-010

1. **Sessões que contam:** só as deliberativas do Plenário, e só depois de encerradas. As solenes não têm registro de presença em nenhuma das fontes.
2. **Fonte da presença:** as duas. A API v2 dá as sessões e os presentes; o serviço antigo dá a lista de quem está em exercício no dia e a justificativa. As duas concordaram em 28 dias, e essa concordância vira teste.
3. **Ausência justificada:** existe só no serviço antigo e só por dia. A unidade é a sessão, porque o dia esconde a falta numa de duas sessões; a justificativa do dia vale para todas as sessões do dia, todas sem presença.
4. **Motivo da justificativa:** há licenças para tratamento de saúde, de um deputado identificável. Recomendação: guardar, não exibir.
5. **Mês fechado:** sem dados para um prazo. Recomendação: a janela padrão de 3 meses, acompanhando a defasagem pelas cópias diárias da release.

## Pontos em aberto

- A defasagem da justificativa.
- Se a Câmara pretende desativar o `SitCamaraWS`.
- O significado de `presencaExterna`.
