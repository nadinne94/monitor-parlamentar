"""Spike S1: presença da bancada de MG nas sessões do Plenário de um mês, pelas duas fontes.

Uso: uv run python docs/spikes/scripts/s1_coleta_presenca.py 2026-11
"""

import json
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import date

API = "https://dadosabertos.camara.leg.br/api/v2"
LEGADO = "https://www.camara.leg.br/SitCamaraWS"


def baixar(url: str, tentativas: int = 4) -> bytes:
    for tentativa in range(1, tentativas + 1):
        try:
            pedido = urllib.request.Request(url, headers={"Accept": "application/json"})
            with urllib.request.urlopen(pedido, timeout=60) as resposta:
                return resposta.read()
        except Exception as erro:
            print(f"  tentativa {tentativa} falhou ({erro}): {url[:90]}")
            time.sleep(5 * tentativa)
    raise RuntimeError(f"sem resposta: {url}")


def api(caminho: str) -> list[dict]:
    return json.loads(baixar(f"{API}{caminho}"))["dados"]


ano, mes = map(int, sys.argv[1].split("-"))
inicio = date(ano, mes, 1)
fim = date(ano + (mes == 12), mes % 12 + 1, 1)

# 1. Sessões do Plenário no mês (API v2)
eventos = api(f"/eventos?idOrgao=180&dataInicio={inicio}&dataFim={fim}&itens=100")
eventos = [e for e in eventos if e["dataHoraInicio"][:7] == f"{ano}-{mes:02d}"]
print(f"\n== Eventos do Plenário em {ano}-{mes:02d}: {len(eventos)}")
for tipo, n in Counter((e["descricaoTipo"], e["situacao"]) for e in eventos).most_common():
    print(f"  {n:3}  {tipo}")

# 2. Presentes de MG em cada evento (API v2)
presentes_v2 = {}
for e in sorted(eventos, key=lambda e: e["dataHoraInicio"]):
    deputados = api(f"/eventos/{e['id']}/deputados")
    presentes_v2[e["id"]] = {d["id"] for d in deputados if d["siglaUf"] == "MG"}
    print(
        f"  {e['dataHoraInicio']}  {e['id']}  {e['descricaoTipo'][:28]:28}"
        f"  presentes: {len(deputados):3} (MG {len(presentes_v2[e['id']])})"
    )

# 3. Matrícula -> id da API v2, pelo serviço antigo
xml = ET.fromstring(baixar(f"{LEGADO}/Deputados.asmx/ObterDeputados"))
id_por_matricula = {
    d.findtext("matricula"): int(d.findtext("ideCadastro"))
    for d in xml.iter("deputado")
    if d.findtext("uf") == "MG"
}
print(f"\n== Bancada de MG no serviço antigo: {len(id_por_matricula)} deputados")

# 4. Frequência por dia (serviço antigo), só nos dias com evento deliberativo
dias = sorted(
    {e["dataHoraInicio"][:10] for e in eventos if e["descricaoTipo"] == "Sessão Deliberativa"}
)
frequencia_dia = Counter()
frequencia_sessao = Counter()
justificativas = Counter()
linhas = []
for dia in dias:
    d = date.fromisoformat(dia)
    url = (
        f"{LEGADO}/sessoesreunioes.asmx/ListarPresencasDia?data={d:%d/%m/%Y}"
        "&numMatriculaParlamentar=&siglaPartido=&siglaUF=MG"
    )
    raiz = ET.fromstring(baixar(url))
    for p in raiz.iter("parlamentar"):
        matricula = p.findtext("carteiraParlamentar").strip()
        dia_freq = p.findtext("descricaoFrequenciaDia").strip()
        justificativa = (p.findtext("justificativa") or "").strip()
        frequencia_dia[dia_freq] += 1
        if justificativa:
            justificativas[justificativa] += 1
        for s in p.iter("sessaoDia"):
            frequencia_sessao[s.findtext("frequencia").strip()] += 1
            linhas.append(
                (
                    dia,
                    id_por_matricula.get(matricula),
                    dia_freq,
                    justificativa,
                    s.findtext("descricao").strip(),
                    s.findtext("frequencia").strip(),
                )
            )
    print(f"  {dia}: {raiz.findtext('qtdeSessoesDia')} sessão(ões)")

print("\n== Frequência no dia (serviço antigo):", dict(frequencia_dia))
print("== Frequência por sessão (serviço antigo):", dict(frequencia_sessao))
print("== Justificativas:", dict(justificativas))

# 5. As duas fontes concordam? Presença na sessão (antigo) x lista de presentes (v2), por dia
divergencias = 0
for dia in dias:
    ids_v2 = set().union(
        *(
            presentes_v2[e["id"]]
            for e in eventos
            if e["dataHoraInicio"][:10] == dia and e["descricaoTipo"] == "Sessão Deliberativa"
        )
    )
    ids_antigo = {i for (d, i, _, _, _, f) in linhas if d == dia and f == "Presença"}
    so_v2, so_antigo = ids_v2 - ids_antigo, ids_antigo - ids_v2
    divergencias += len(so_v2) + len(so_antigo)
    print(
        f"  {dia}: v2 {len(ids_v2)}, antigo {len(ids_antigo)},"
        f" só na v2 {sorted(so_v2)}, só no antigo {sorted(so_antigo)}"
    )
print(f"\n== Divergências entre as fontes: {divergencias}")
