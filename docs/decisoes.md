# Registro de decisões

Decisões tomadas na implementação que a Arquitetura, a Lista de Requisitos ou o Plano de Testes não fixavam, ou que os dados reais obrigaram a ajustar. Itens marcados **A CONFIRMAR** foram escolhidos sem dado que os sustente e devem ser revistos pelo time.

## Dados das vistorias (URBEL)

- **Arquivos usados (07/11/2026):** recursos 2021_09, 2022, 2023, 2024 e 2025 do conjunto "Vistorias realizadas em assentamentos de interesse social com classificação de risco". Os recursos marcados "DESATIVADO" no portal não entram. O arquivo de 2021 traz vistorias desde 1995; só 2021–2025 entram no modelo.
- **Variações de cabeçalho aceitas:** `DATA_EEXECUÇÃO` e `NÍVEL RISCO GEOLOGICO` (lote 2025) são aceitos como nomes conhecidos das colunas de data e nível. Qualquer outro nome é rejeitado (RF08).
- **Lote 2024 com cabeçalho trocado:** o cabeçalho diz `REGIONAL;DATA_EXECUCAO_VISTORIA`, mas os dados vêm em `DATA;REGIONAL`. A carga detecta isso (a coluna "data" não contém datas) e rejeita o arquivo. A ordem real está registrada no manifesto (`ordem_colunas`).
- **Nível "Muito baixo" (2 linhas do lote 2022):** não é um dos cinco níveis oficiais. Foi tratado como "Baixo" por decisão registrada no manifesto; o rótulo é 0 nos dois casos, então o modelo não muda.
- **Código reutilizado (D-02):** o `COD_VISTORIA` da URBEL não é único. O mesmo código aparece em vistorias com outra regional e outra data (692 códigos em 2021–2025, quase todos dentro do mesmo arquivo). A vistoria é identificada por código, regional e data (`id_vistoria`). Só a repetição exata dessa chave é descartada, valendo o lote mais recente do manifesto; as repetições são contadas no relatório. O teste contra vazamento usa a mesma chave.
- **Data com hora:** os lotes de 2023 em diante trazem hora. A janela de chuva continua terminando às 23h59 da véspera, como na Arquitetura, para manter um só critério em todos os anos.
- **Lacuna em 2023-S2:** só 5 vistorias válidas no segundo semestre de 2023 (muitos níveis em branco). Aparece na tabela de prevalência do relatório.

## Chuva

- **Fonte da chuva recente (19/10/2026):** o INMET negou a chave de acesso à API. O endpoint público por estação e período responde HTTP 204, sem dados. Por isso a chuva vem do Open-Meteo (ECMWF IFS) nos pontos da A521 e da F501; só o adaptador da `FonteChuva` mudou. A A572 (Santo Agostinho), prevista na Lista de Requisitos, saiu junto. Os arquivos anuais do INMET continuam servindo para a comparação D-09.
- **Convenção de tempo:** o valor horário do Open-Meteo no rótulo T é a chuva de (T−1 h, T]. Uma janela de N horas que termina em `fim` soma os rótulos em (fim − N h, fim]. Para uma vistoria, `fim` é a meia-noite local do dia da vistoria, então a janela termina às 23h59 da véspera.
- **Janela de 30 dias:** a leitura recente pede 32 dias passados (`past_days=32`), e não 3, para calcular os atributos de 7 e 30 dias. Continua sendo 1 chamada por ponto e por execução (cerca de 16 por dia).
- **Fim da janela na produção:** termina na última leitura válida do ponto, e não no instante da execução (TI-07). Na prática, a API do Open-Meteo preenche todas as horas passadas até o momento da consulta, então a regra de 48 h quase só dispara quando o agendamento para; nesse caso, quem aplica a regra é a própria página, no navegador.
- **Acumulado com hora ausente ou descartada:** a chuva de 24 h ou 72 h sai como `null` (a página mostra "—"), nunca como um valor menor ou como "Não choveu". O mesmo vale na página quando a última leitura passa de 48 h.
- **Regra dos 10% de horas ausentes:** vale para as janelas de 72 h, 7 dias e 30 dias (D-07). A janela de 24 h está contida na de 72 h e não tem regra própria. **A CONFIRMAR** o limite de 10%.
  - Revisão de 06/12/2026: a série histórica de 2021–2025 não tem nenhuma hora ausente, então a regra nunca disparou no treino. Ela só protege a operação, e o valor exato pesa pouco.
- **Leitura acima do máximo histórico:** é descartada (RNF12). Como o máximo do modelo meteorológico é baixo (23,5 mm/h na A521 e 34,3 mm/h na F501, 2021–2025), uma chuva extrema real seria descartada e o acumulado ficaria menor. Para não mostrar nível baixo num dia de chuva forte, a regional do ponto passa a "dados insuficientes" se houver leitura acima do máximo nas últimas 72 h. Regra a mais, no espírito de RF03.

## Operação no GitHub Actions

- **Falhas do Open-Meteo nos runners do GitHub (13–15/11/2026):** várias execuções falharam com timeout no handshake TLS e com HTTP 429. Nossa cota (cerca de 16 chamadas por dia) não explica isso: os runners compartilham IPs com muitos outros usuários do Open-Meteo.
- **Repetição:** cada chamada tenta até 3 vezes, com esperas de 10 s e 30 s, em erro de rede e em HTTP 429 ou 5xx.
- **Falha de coleta não derruba a execução:** o passo de estimativa pode falhar sem falhar a execução; nesse caso nada é publicado e a página mantém a última estimativa (RNF03). A linha de log com `"sucesso": false` continua registrando a falha (RF07).
- **Tentativa a cada hora (15/11/2026):** a coleta passou de 3 em 3 horas para toda hora. Cada execução roda num runner com outro IP, então mais execuções dão mais chances de passar pelo bloqueio do Open-Meteo. O GitHub também atrasa e descarta parte dos agendamentos (cerca de 3 execuções por dia em vez de 8 entre 08 e 12/11). São até 48 chamadas por dia, bem abaixo do limite de 10.000. A Arquitetura previa 3 horas; a estimativa continua sendo recalculada sempre que a coleta funciona.
- **Nova tentativa de publicação (06/12/2026):** se o passo do GitHub Pages falhar (como em "No artifacts named github-pages"), a execução espera 60 s e tenta publicar mais uma vez. Se a segunda tentativa falhar, a execução falha e o GitHub manda e-mail.
- **Alerta só quando importa:** depois de uma coleta com falha, a execução confere a idade da página publicada e falha se ela passar de 24 horas, um dia antes de a página passar sozinha a "dados insuficientes" (48 h).
- **Balanço de 07/11 a 06/12/2026:** 84 execuções com linha de log (79 agendadas e 5 manuais). A coleta funcionou em 66 (79%) e falhou em 18. Das 66, 5 calcularam a estimativa mas não publicaram, por erro do próprio GitHub Pages no passo de publicação ("No artifacts named github-pages"). Mesmo com o agendamento de hora em hora, o GitHub executou cerca de 3 por dia, e só 1 por dia entre 30/11 e 03/12.
- **Página parada de 30/11 a 04/12/2026:** sem publicação entre 30/11 03h25 UTC e 04/12 14h48 UTC (cerca de 107 h), pela soma de falhas de publicação do GitHub, falhas de coleta do Open-Meteo e poucas execuções agendadas. A página continuou no ar e, pela regra do navegador, ficou em "dados insuficientes" depois de 48 h. O alerta por e-mail disparou em 01, 03 e 04/12. Nenhuma recarga manual foi feita no período. Para a próxima entrega: repetir a publicação quando o GitHub falhar e disparar a recarga manual assim que o e-mail chegar.

## Página (06/12/2026, depois dos testes TU-10 a TU-12)

- **Pedido antecipado das estimativas:** um *script* de uma linha no `<head>` pede o `estimativas.json` junto com o CSS e o `app.js`, e não depois deles. No perfil "3G" do DevTools (2 s por requisição, 400 kbit/s), a estimativa passou de 6,2 s para 4,2 s. Os outros perfis também melhoraram: 3G do Lighthouse de 3,5 s para 2,4 s; padrão de celular do Lighthouse de 1,8 s para 1,2 s.
- **Aviso dentro de uma região da página:** o `aside` do aviso perdeu o `role="note"` e passou a ser uma região complementar. Era a única recomendação de boa prática do axe.
- **Canal da URBEL:** a página dizia "URBEL, pela Prefeitura: 156". As páginas da PBH conferidas em 06/12/2026 (notícia de 18/03/2026 e perguntas frequentes da URBEL, atualizadas em 20/05/2026) indicam o Disque Vistoria da URBEL, (31) 3277-6409, em dias úteis das 8h às 12h e das 13h às 17h, e o 199 fora desse horário. Nenhuma das duas menciona o 156. O segundo número das perguntas frequentes (98888-3279) não entrou, porque a página não diz o que ele é.
- **Tabela das nove regionais (RF11):** fica fechada, abaixo da consulta individual, e mostra só o nível e a chuva de 72 h, em ordem alfabética, para não virar *ranking*. A coluna de probabilidade ficou de fora: o requisito pede a comparação pelo nível, e com ela a tabela não cabia em 360 px.
- **Sem nível de atenção enquanto o baseline estiver em uso (06/12/2026):** com o baseline, o nível depende só da regional e do mês. Centro-Sul, Noroeste, Oeste e Venda Nova ficariam "habitual" o ano todo, mesmo num temporal; Norte ficaria "muito elevado" em janeiro e outubro, e Leste "elevado" em julho e agosto, meses secos. Isso pode tranquilizar em dia de chuva forte e funciona como *ranking* de regionais. Enquanto `baseline_em_uso` for verdadeiro, a página mostra só a probabilidade, diz que ela não muda com a chuva, e a tabela das nove regionais troca a coluna de nível pela de probabilidade. O `estimativas.json` continua trazendo o nível, e ele volta à página sozinho quando um modelo com chuva for publicado. Com isso, RF01 fica parcial até lá.
- **CSV das contagens (RF12):** `site/vistorias-por-faixa.csv`, gerado por `make pagina` e `make publicar` a partir da versão vigente. Traz, por regional e faixa de chuva de 72 h, o número de vistorias usado na regra das 30 vistorias e mostrado na página. Separador ponto e vírgula, para abrir direto em planilha configurada em português.

## Página: nova interface (06/12/2026)

Feita depois do PDF de entrega; as capturas e o TU-12 do PDF mostram a versão anterior.

- **Busca por bairro:** `site/bairros.json` (gerado por `make bairros`) liga cada bairro à regional, a partir das bases "Bairro Popular" e "Região Administrativa" 2022 da PBH. Só serve para achar a regional; nada é mostrado por bairro (RNF14).
- **Resultado:** porcentagem com barra e frase por extenso, sinais de perigo da Defesa Civil (18/11/2026), botão de compartilhar e última regional lembrada no navegador.
- **Fonte:** Atkinson Hyperlegible Next, pelo Google Fonts. É a única requisição a terceiros (exceção ao RNF06).

## Comparação com os pluviômetros do INMET (D-09, 06/12/2026)

- **Fonte:** arquivos anuais do INMET de 2021 a 2025 (`portal.inmet.gov.br/uploads/dadoshistoricos/<ano>.zip`), estações A521 e F501. O download exige User-Agent de navegador. Os arquivos não ficam no repositório; sha256 dos ZIPs baixados em 06/12/2026:
  - 2021: `360e53e612cf30473371d76b520585f8cd34e61d0d2185e3afe1206ce949433b`
  - 2022: `292d997e0589486404827055f887327732f11d0bed9b5507952e6cad9bea286b`
  - 2023: `b17391392cc1219151977cc2c46a7ab24368d821fd780311da9fff62a627bfd8`
  - 2024: `0a7f89de57427f79b6f82943b2f7f2e932202d9253e34bf25629ed088d108ae7`
  - 2025: `14988d0b736ba969b48881589f602f3a6d7e97b95bd1de934456851fdac2cb89`
- **Método:** total diário no dia local, somando os rótulos horários de 01h00 a 24h00 (mesma convenção (T−1 h, T] dos dois lados). Só entram dias com as 24 horas lidas no pluviômetro; hora ausente nunca vira zero. Dia de chuva forte: 30 mm ou mais no pluviômetro.
- **Resultado:**

  | ponto | período | dias | correlação | diferença média (mm/dia) | total do modelo / medido | dias fortes | total nos dias fortes |
  |---|---|---|---|---|---|---|---|
  | A521 | ano todo | 1815 | 0,63 | −0,65 | 83% | 70 | 43% |
  | A521 | chuvoso | 903 | 0,60 | −1,23 | 83% | 67 | 45% |
  | A521 | seco | 912 | 0,48 | −0,07 | 88% | 3 | 17% |
  | F501 | ano todo | 1808 | 0,61 | −1,02 | 77% | 84 | 38% |
  | F501 | chuvoso | 897 | 0,56 | −1,88 | 77% | 81 | 38% |
  | F501 | seco | 911 | 0,51 | −0,18 | 78% | 3 | 27% |

- **Leitura do time:** a chuva do modelo acompanha a do pluviômetro de forma moderada e fica abaixo dela, sobretudo nos dias de chuva forte, quando marca cerca de 40% do medido. A versão vigente é o baseline, então a probabilidade não depende da chuva; o efeito hoje está na chuva exibida, que subestima temporais. A página passa a dizer isso junto da chuva, e a "Como funciona" publica o resultado. Antes de um modelo com chuva ir ao ar, o time deve rever as faixas de 72 h e o limite de "acima do máximo histórico" à luz desse resultado.
- **Reprodução:** `make comparacao ARQUIVOS="<csv da A521 e da F501 de cada ano>"` grava `dados/comparacao_inmet.txt`; `make pagina` refaz `site/como-funciona.json` sem mudar a versão vigente.

## Mapeamento regional → ponto de chuva (A CONFIRMAR)

Ponto mais próximo do centro aproximado de cada regional: Barreiro, Centro-Sul e Oeste usam F501 (Cercadinho); Leste, Nordeste, Noroeste, Norte, Pampulha e Venda Nova usam A521 (Pampulha). Leste fica quase à mesma distância dos dois.

Revisão de 06/12/2026: a escolha pesa pouco. Em 2021–2025, a chuva de 72 h dos dois pontos tem correlação de 0,97 e cai na mesma faixa em 92% das horas.

## Modelo

- **Semente:** 20261206. **Grade de C:** 0,01; 0,1; 1; 10, escolhido pelo menor Brier médio na validação em janela crescente.
- **Baseline:** taxa por regional e mês, puxada para a taxa da regional com força 20 (prior Beta).
- **"Margem clara" para a árvore vencer a logística:** AUC pelo menos 0,01 maior e Brier menor.
- **M-06 (monotonia):** grade de chuva com 24 h = x, 72 h = 1,5x, 7 dias = 2x, 30 dias = 3x e dias de chuva = min(⌊x/10⌋, 7). Um candidato com queda de probabilidade na grade não é escolhido.
- **Modelo publicado:** o mesmo treinado em 2021–2024 e avaliado em 2025. Não há reajuste com 2025 antes da publicação.
- **Faixas de chuva de 72 h para contar vistorias (RF02, RF03):** 0–10, 10–30, 30–60, 60–100 e 100 mm ou mais. **A CONFIRMAR.**
  - Revisão de 06/12/2026: as faixas acompanham a distribuição da chuva (72%, 17%, 8%, 2,4% e 0,5% das horas de 2021–2025). Com a regra das 30 vistorias, a página passa a "dados insuficientes" em 10,6% das horas na Pampulha, 2,9% no Noroeste e menos de 1% nas outras regionais, sempre com chuva forte. Mantidas: nesses momentos, é melhor não mostrar estimativa do que mostrar uma tranquilizadora.
- **Profundidade 4 da árvore, 200 réplicas de bootstrap e limiares P75/P95:** como na Arquitetura. **A CONFIRMAR** com os dados.
  - Revisão de 06/12/2026: a profundidade 4 fica (a árvore perdeu e falhou na M-06). No próximo retreino, usar 1.000 réplicas, que estabilizam as pontas do intervalo e custam poucos segundos. Os limiares P75/P95 só fazem sentido com um modelo que usa a chuva (ver "Sem nível de atenção enquanto o baseline estiver em uso").

## Primeiro treino com dados reais (07/11/2026)

Treino com 5.877 vistorias (2021–2024) e teste com 1.342 (2025). No teste: baseline com AUC 0,528 e Brier 0,171; regressão logística com AUC 0,523 e Brier 0,168; árvore com AUC 0,498 e Brier 0,166, além de falhar na monotonia. Nenhum candidato passou na M-01, e a regra escolheu o baseline. A Arquitetura previa esse caso: o baseline é publicado e a página declara isso. Qualquer mudança no modelo feita depois de ver o teste deve ser registrada no relatório da versão.

## Pendências do time

- Canal de contato (RF10): publicado em 06/12/2026 como as Issues do repositório no GitHub, que são públicas, gratuitas e não expõem e-mail pessoal. Exige conta no GitHub, o que é uma barreira para moradores; reavaliar com os leitores externos. O teste de envio e resposta (TU-14) foi dispensado pelo time, porque o canal é o sistema de Issues do próprio GitHub.
