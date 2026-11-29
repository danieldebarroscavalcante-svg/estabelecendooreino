# Marca

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="logo-tema-escuro.svg">
  <img src="logo-tema-claro.svg" alt="Logo do Ministério Estabelecendo o Reino: uma coroa dentro de um anel" width="160">
</picture>

O logo do MER é uma coroa sobre uma base, dentro de um anel, numa só cor.

| Arquivo | Uso |
|---|---|
| `logo-original.pdf` | Arquivo recebido em 29/11/2026. Não é vetorial: contém uma imagem de 1080 × 1080 px exportada do Photoshop, branca e com sombra |
| `logo.svg` | Vetor reconstruído, com cor `currentColor`: assume a cor do texto ao redor. É o arquivo que o sistema usa |
| `logo-tema-claro.svg` | Cor `#1D1D1F`, para fundos claros |
| `logo-tema-escuro.svg` | Cor `#F5F5F7`, para fundos escuros |
| `comparacao.png` | Original sobre preto, ao lado do vetor nos temas claro e escuro e sobre o laranja de destaque |

## Como o vetor foi feito

O anel foi ajustado como um círculo perfeito a partir da imagem original: raio externo de 467,8 px e interno de 415,2 px, com variação de menos de 1 px em 72 medições. A coroa e a base foram traçadas como polígonos de cantos vivos. A sombra do original ficou de fora, porque o design system usa sombras mínimas. Se a igreja tiver o arquivo vetorial do designer, ele substitui este.

## Regras de uso

- Uma cor só: `#1D1D1F` no tema claro, `#F5F5F7` no tema escuro e branco sobre o laranja.
- Sem sombra, contorno ou gradiente.
- Área livre ao redor de pelo menos 1/4 da largura do anel.
- No celular, o nome abaixo do ícone é **MER**; o nome completo é **Ministério Estabelecendo o Reino**.
- O ícone do app (PWA e, na Fase 2, lojas) é definido no design system, no marco M1. A proposta inicial é a marca branca sobre fundo preto, com o laranja reservado para destaques. Ele substitui o "e" laranja do EVENTMER.
