# Operação

## Executar e acompanhar

O workflow roda semanalmente às segundas-feiras às 06h37 UTC. Para rodar na mão:

```sh
gh workflow run atualizar.yml --repo igorpereiradc/vigia-dados
gh run list --workflow atualizar.yml --repo igorpereiradc/vigia-dados --limit 5
gh run watch ID --exit-status --repo igorpereiradc/vigia-dados
```

Em Actions, abra a execução para ver o resumo e os logs. Em caso de falha,
uma issue informa o link da execução. Uma validação reprovada impede a
publicação. Reexecuções do mesmo dia reaproveitam um release já concluído.
Após publicar, o workflow mantém os dez últimos releases `dados-AAAA-MM-DD`.
O agendamento dos repositórios públicos pode ser desativado depois de 60 dias
sem atividade. Reative com `gh workflow enable atualizar.yml --repo igorpereiradc/vigia-dados`.

## Formato, atualização e rollback

O esquema 2 do manifesto registra os 27 pacotes ODbL e os 27 pacotes ANTT
separados, com versões ligadas ao mesmo release. Os URLs usam a tag imutável
do manifesto, evitando misturar versões se o ponteiro latest mudar durante
o download. Cada pacote é uma camada cumulativa de upserts. A falta de um
registro no feed de uma semana não o remove. Um tombstone oficial da ANTT
afeta apenas o ID exato da própria camada e as remoções são limitadas.
A publicação mantém o piso da base 2.4 porque o app compatível soma as
camadas e mantém cada registro da base local. O manifesto declara o piso,
sem tentar estimar quantos upserts vão ser duplicados com a base particular.

Para reverter o ponteiro público, selecione um release validado em GitHub e
marque **Set as the latest release**, ou use `gh release edit TAG --latest`.
A troca do ponteiro serve para instalações novas. Uma instalação que já
aplicou camada com número de versão maior exige republicar o conteúdo
corrigido sob uma versão superior para respeitar a validação antirrollback.

A URL base que o app compatível lê é
`https://github.com/igorpereiradc/vigia-dados/releases/latest/download`.
No Gradle, configure `vigiaRadarReleaseUrl` ou a chave
`vigia.radarReleaseUrl` no `local.properties` local e gere o APK. Clientes
2.4 e 2.5 usam o formato antigo de snapshot nacional. O manifesto do novo
repositório exige cliente de esquema 2, versão de código 17 ou posterior.

## Gerar por fora do Actions

```sh
python -m pip install -r pipeline/requirements.txt
python pipeline/atualizar.py build --output release-local
python pipeline/atualizar.py verify --output release-local
```

A execução requer cerca de 6 GiB livres. No Linux, instale `osmium-tool` para
recortar o PBF antes da análise Python. `--pbf ARQUIVO` usa um extrato que
você já conferiu. `--previous PASTA` lê os arquivos de um release aprovado,
mantém camadas anteriores e permite calcular as alterações desde a última
publicação. Para migrar de uma execução local, envie os arquivos validados
daquela pasta ao release com a mesma tag indicada no manifesto. Teste o
manifesto e os pacotes por HTTP sem autenticação antes de marcar como latest.

## Primeira carga validada localmente

Se a infraestrutura de origem estiver fora do ar no primeiro processamento,
é possível carregar o conjunto local já verificado em um **rascunho** de
`dados-AAAA-MM-DD` com a data UTC corrente. Depois, rode
`gh workflow run atualizar.yml -f bootstrap=true --repo igorpereiradc/vigia-dados`.
A execução baixa o rascunho, valida os 54 arquivos, confere a UF e os hashes,
e só então publica. Esse modo aceita apenas a primeira publicação. As
execuções semanais seguintes baixam as fontes e podem aproveitar as cópias
válidas dos releases anteriores se uma delas estiver fora do ar.

Pacotes acima de 5 MB são repartidos em até quatro arquivos numerados.
Cada parte e o gzip reconstituído têm SHA-256 no manifesto. O leitor
reconstitui o pacote antes de aplicar a UF. Um manifesto com partes exige
Vigia 2.6 RC (versionCode 18). O limite global por gzip é 20 MB.
