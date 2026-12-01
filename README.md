# Vigia Dados

Atualizações regionais para o Vigia. O app compatível mantém uma base
embutida e aplica apenas as camadas das UFs do trajeto. O manifesto indica
os arquivos, os tamanhos e os SHA-256. É possível dirigir com os dados
locais quando a rede estiver indisponível.

**Os dados podem estar incompletos ou desatualizados. Respeite sempre as placas e a sinalização.**

| Camada | Arquivo por UF | Atribuição |
|---|---|---|
| ODbL | `delta_UF.json.gz` | © contribuidores do OpenStreetMap e Prefeitura do Recife/CTTU |
| ANTT | `delta_UF_ANTT.json.gz` | ANTT/SUROD, Creative Commons Atribuição |

A base histórica de 17.051 registros fica no aparelho. O repositório guarda
somente as contagens por UF para validar o piso esperado. Os conjuntos
publicados são complementares e não substituem a base embutida.

- [Manifesto estável](https://github.com/igorpereiradc/vigia-dados/releases/latest/download/manifest.json)
- [Licenças e atribuições](docs/licencas-publicadas.md)
- [Como operar e reativar a atualização](docs/operacao.md)
- [Histórico de alterações gerado pelo workflow](https://github.com/igorpereiradc/vigia-dados/releases/latest/download/CHANGELOG.md)

O GitHub pode desativar agendamentos de repositórios públicos após **60 dias
sem atividade**. Para reativar, abra **Actions → Atualizar dados do Vigia →
Enable workflow**, ou rode `gh workflow enable atualizar.yml`.
[Documentação do GitHub](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/disable-and-enable-workflows).
