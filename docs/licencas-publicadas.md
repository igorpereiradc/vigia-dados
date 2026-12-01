# Licenças dos dados publicáveis

| Fonte | Arquivos | Licença e atribuição | Tratamento |
|---|---|---|---|
| [OpenStreetMap via Geofabrik](https://download.geofabrik.de/south-america/brazil.html) | `delta_UF.json.gz` | © contribuidores do OpenStreetMap. [ODbL 1.0](https://www.openstreetmap.org/copyright) | Filtra nós e relações de fiscalização, normaliza campos e classifica por UF |
| [CTTU Recife](https://dados.recife.pe.gov.br/dataset/equipamentos-de-monitoramento-e-fiscalizacao-de-transito) | `delta_UF.json.gz` | Prefeitura do Recife/CTTU. [ODbL no catálogo CKAN](https://dados.recife.pe.gov.br/api/3/action/package_show?id=equipamentos-de-monitoramento-e-fiscalizacao-de-transito) | Normaliza coordenadas, tipo e limite. Mantém o identificador de origem |
| [ANTT/SUROD](https://dados.antt.gov.br/dataset/radar) | `delta_UF_ANTT.json.gz` | ANTT/SUROD. [Creative Commons Atribuição conforme o catálogo](https://dados.antt.gov.br/api/3/action/package_show?id=radar) | Normaliza o cadastro oficial e publica em camada separada. Registros desativados só geram tombstone para o mesmo ID da ANTT e com evidência |

Contém informações do OpenStreetMap e da CTTU Recife disponibilizadas sob
a [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/).
Os arquivos da ANTT constituem uma coleção independente. A normalização,
a seleção e o agrupamento dos dados por UF são alterações do Vigia.
[Diretriz da OSMF para bases coletivas](https://osmfoundation.org/wiki/Licence/Community_Guidelines/Collective_Database_Guideline_Guideline)
· [Compatibilidade de licenças](https://osmfoundation.org/wiki/Licence/Licence_Compatibility).

A malha do [IBGE](https://servicodados.ibge.gov.br/api/docs/malhas?versao=3)
serve de referência geográfica e é baixada em cada execução. O extrato
Geofabrik e a malha ficam temporários no runner. Pardal, PRF, a base bruta
legada, fontes de licença incerta e dados obtidos de Google/Waze ficam
fora dos arquivos publicados.
