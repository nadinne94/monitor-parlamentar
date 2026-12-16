# Spike S1: presença em plenário na API da Câmara

- **Data:** <data da última rodada>
- **Pergunta:** qual fonte da Câmara representa melhor a presença dos deputados de MG nas sessões deliberativas do Plenário, e como aparecem as ausências justificadas?
- **Script:** `docs/spikes/scripts/s1_coleta_presenca.py`

## API v2: sessões e presentes

    GET /api/v2/eventos?idOrgao=180&dataInicio=...&dataFim=...&itens=100
    GET /api/v2/eventos/{id}/deputados

- O Plenário é o órgão 180. Eventos por mês: setembro <n> (<deliberativas> deliberativas), outubro 5 (5), novembro 25 (11 deliberativas e 14 solenes), dezembro até <data> <n>.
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
- Lento e instável: <n> de <n> consultas precisaram de nova tentativa.

## Comparação das duas fontes (MG)

| Mês | Dias com sessão | Presença | Ausência | Ausência justificada | Divergências |
|---|---|---|---|---|---|
| 2026-09 | <n> | <n> | <n> | <n> | <n> |
| 2026-10 | 5 | 255 | 6 | 4 | <n> |
| 2026-11 | 11 | 558 | 9 | 16 | 0 |
| 2026-12 (até <data>) | <n> | <n> | <n> | <n> | <n> |

- Justificativas: <lista com a contagem de cada uma, por exemplo `Missão Autorizada` e `Licença para Tratamento de Saúde`>.
- Dias com mais de uma sessão deliberativa: <quantos e como a frequência do dia se compara à das sessões>.
- `presencaExterna`: <sempre 0, ou o que apareceu>.

## Defasagem

- <O que mudou entre as rodadas de dezembro (S1.3.3): presenças, ausências e justificativas que mudaram, e quantos dias depois.>

## Conclusões para o ADR-010

1. **Sessões que contam:** só as deliberativas do Plenário. As solenes não têm registro de presença em nenhuma das fontes.
2. **Fonte da presença:** <API v2, serviço antigo, ou as duas, e por quê>.
3. **Ausência justificada:** existe só no serviço antigo e só por dia. <Como tratar: unidade dia ou sessão; o que fazer quando o serviço antigo não responder.>
4. **Motivo da justificativa:** <exibir ou não; há motivos de saúde>.
5. **Mês fechado:** <se a justificativa chega com atraso, por quanto tempo>.

## Pontos em aberto

- <o que o dia de spike não respondeu>
