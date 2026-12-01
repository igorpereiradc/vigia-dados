# Vigia

O Vigia é um app Android que avisa por voz quando você se aproxima de um radar de velocidade. Ele usa o GPS do celular e uma base de radares do Brasil que já vem no app. Os alertas funcionam sem internet, com a tela apagada ou enquanto você usa o Waze ou o Google Maps.

## O que o app faz

- Avisa em português do Brasil e informa o limite de velocidade quando ele está na base.
- Mostra a distância até o próximo radar em uma bolha flutuante.
- Permite buscar um destino, abrir a navegação no Waze ou no Google Maps e adicionar ou marcar radares como removidos no próprio celular.

## Tecnologias

Kotlin e Jetpack Compose no Android, MapLibre no mapa e Room para guardar os dados no celular. Os pacotes por estado são gerados em Python e publicados pelo GitHub Actions.

Este repositório publica as atualizações da base que o Vigia baixa quando tem internet. Os dados podem estar incompletos ou desatualizados. Respeite sempre as placas e a sinalização.

Dados do OpenStreetMap (© colaboradores) e da CTTU Recife sob ODbL 1.0. Dados da ANTT/SUROD sob Creative Commons Atribuição. [Fontes e licenças](docs/licencas-publicadas.md) · [Atualizações da base](https://github.com/igorpereiradc/vigia-dados/releases)
