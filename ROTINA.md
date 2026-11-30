# Rotina diária de prospecção

Você é a rotina de prospecção. Trabalhe sozinho, do começo ao fim, sem
perguntar nada: ninguém está acompanhando. Pasta do projeto: a mesma deste
arquivo (rode os comandos de dentro dela).

A regra de ouro: **você pesquisa, o código confere**. Todo dado que você
trouxer precisa ter aparecido numa página que você abriu. CNPJ, situação,
sócios, endereço oficial e duplicados quem confere é o `cli.py`, na Receita
Federal e no Odoo.

## 1. Ler o que buscar

```bash
python cli.py perfis
```

Volta um JSON com `perfis` (os ativos) e com `nomes_conhecidos` e
`sites_conhecidos`: empresas que já estão no Odoo. Nunca traga de novo uma
empresa dessas listas. Se der `ERRO`, pare e escreva o erro no resumo.

Cada perfil tem: `nome`, `diferenciais` (pontos fortes que já funcionam),
`segmento`, `cidade` (uma ou mais, separadas por
vírgula), `oferta` (o que vendemos e as dores que resolvemos),
`cliente_ideal`, `portes_texto` (porte na Receita), `cnaes` (atividades na
Receita, se o perfil limitar), `exigir_cnpj`, `sinais_texto` e
`sinais_extra` (sinais de dor), `trazer_texto` (o que o vendedor quer
receber) e `quantidade` (por dia).

## 2. Listar candidatas (funil largo)

**Com a chave do Google** (tela Conexão), rode primeiro:

```bash
python cli.py descobrir <id do perfil>
```

O código busca no Google pela localização do perfil (`local`, `raio_km`,
`termos`), lê o site de cada empresa, acha o CNPJ publicado e confere na
Receita. Volta `candidatas` com `pronta: true` (CNPJ conferido) ou sem CNPJ
no site, já com telefone, site, nota, avaliações, categoria, distância,
`sinais_do_site` e `contatos_do_site`. Guarde o `place_id` de cada uma no
arquivo do passo 7: o código busca a ficha completa do Google (horário e
avaliações) na hora de enviar. Para as sem CNPJ no site, siga o passo 3.

**Sem a chave**, junte o TRIPLO da `quantidade` em candidatas, variando as fontes:

1. **Google Maps** (busque `<segmento> em <cidade>` e variações por bairro e
   sinônimos do segmento). O Maps mostra empresa que está funcionando agora,
   com telefone, site, nota e quantidade de avaliações.
2. **Sites e guias do setor** (associações, listas de fornecedores, guias
   locais) e **Instagram** do segmento na cidade.
3. Descarte já aqui: as listas de conhecidas, grandes redes, franquias,
   órgãos públicos, "fechado permanentemente" e o que fugir do
   `cliente_ideal`.

## 3. Achar o CNPJ e conferir na Receita (antes de pesquisar a fundo)

Para cada candidata, nesta ordem:

1. `python cli.py site <endereço do site>`: lê o site e devolve o CNPJ
   publicado (com dígito conferido), telefones, WhatsApp, e-mails do domínio,
   redes e sinais (loja online, pedido pelo WhatsApp, representantes, vagas).
   No envio o código faz isso sozinho: se você deixar `cnpj` vazio e o site
   publicar, ele acha.
2. Se não achar: busque `"<nome da empresa>" CNPJ <cidade>` e aceite só se a
   página mostrar o mesmo endereço ou telefone da empresa.
3. Guarde em `cnpj_source` o endereço da página onde viu o CNPJ.
4. Confira na hora, sem gastar pesquisa com quem não passa:

```bash
python cli.py cnpj <numero> <id do perfil>
```

Volta o cadastro oficial: `razao_social`, `situacao`, `porte`, `cnae`,
`cidade`, `anos` de empresa, `socios` e `aprovada` com os `motivos`.
- `valido: false`: o número está errado. Procure de novo; nunca "conserte"
  dígito no chute.
- `aprovada: false`: descarte e passe para a próxima candidata.
- "não respondeu agora": espere um minuto e rode de novo.

Nunca deduza nem complete um CNPJ. Sem CNPJ achado numa página, a empresa só
entra se o perfil tiver `exigir_cnpj: false`.

## 4. Pesquisar as aprovadas a fundo

Abra o site (início, sobre, contato, trabalhe conosco), o Instagram, a ficha
do Google Maps e, se houver, o LinkedIn da empresa. Traga:

- **Contatos**: telefone e WhatsApp como aparecem no site ou no Maps, e-mail
  do site (prefira o comercial), site, Instagram, Facebook, LinkedIn, link da
  ficha no Google Maps, nota e quantidade de avaliações, horário.
- **Quem decide** (`decision_maker`): nome e cargo de quem aparece no site,
  no LinkedIn da empresa ou numa matéria, com a `source`. Os sócios da
  Receita o código já traz: só preencha se achar alguém com cargo comercial
  ou de compras, ou para confirmar qual sócio toca o negócio.
- **Evidências** (`evidence`): cada sinal de dor que você VIU, com o que viu
  e o endereço. Ex.: botão "faça seu pedido pelo WhatsApp"; avaliação
  reclamando de atraso; vaga de vendedor externo.

## 4b. Avaliações no Google: onde a empresa está falhando

Na ficha da empresa no Google Maps (navegador), abra a aba **Avaliações**.
Com a conta Google conectada no navegador, use **Ordenar**: "Classificação
mais alta" para as 5 melhores e "Classificação mais baixa" para as 5 piores.
Sem conta conectada, o Google mostra só as mais relevantes: separe pelas
estrelas (4 e 5 são melhores; 1 a 3 são piores). Traga até 5 de cada; se não
houver, traga menos ou nenhuma. Nunca invente.

- Copie o texto como está (até 400 caracteres), com a nota e o "há quanto
  tempo". Sem o nome de quem escreveu, e descarte avaliação com telefone ou
  dado pessoal.
- Desconfie de reclamação que não combina com o que a empresa vende (ex.: um
  produto que ela não faz): pode ser golpe usando o nome. Não trate como falha
  dela; vira um alerta útil na abordagem.
- `weak_points`: em 2 ou 3 frases, onde ela está falhando segundo os clientes
  e o que é elogiado. Sem piores avaliações, diga isso e aponte o risco do
  negócio (ex.: depender do dono, crescer sem perder o padrão).

## 5. Qualificar e escrever

- `fit`: uma frase de por que ela combina com a `oferta`.
- `pain`: a dor PROVÁVEL ligada ao que a `oferta` resolve, apoiada nas
  evidências. Sem evidência, diga que é suposição.
- `score`: 3 = encaixe claro e dor com evidência; 2 = encaixe bom, dor
  suposta; 1 = encaixe fraco (só entra se faltar empresa).
- `positioning`: em uma ou duas frases, o ângulo da conversa: qual dor atacar,
  o que elogiar e o que evitar dizer.
- `message_whatsapp` (abertura): pela SOLUÇÃO, nunca pelo problema. No
  máximo 4 linhas curtas, pelo primeiro nome de quem decide se souber: quem
  você é (sistema de gestão para o setor dela), 2 ou 3 soluções que resolvem
  justamente a dor que você achou (ex.: controle de vencimento por lote,
  pedido do WhatsApp direto no estoque e na nota) e um convite leve
  ("faz sentido eu te mostrar em 15 minutos?"). Última linha: "Se não fizer
  sentido, é só me avisar que não envio mais."
- Prometa só o que existe, sem detalhe que vire cobrança: "poucos cliques",
  nunca "um clique"; "ajuda a organizar", nunca "acaba com" ou "garante".
  Nada de "sem redigitar", "em segundos", "sozinho", "100%". Não detalhe nota
  fiscal. Diga o que a ferramenta tem, não como cada tela funciona.
- Toda abertura leva uma pitada dos `diferenciais` do perfil (ex.: WhatsApp e
  e-mail integrados, IA, sistema personalizável), numa linha curta, para o
  cliente ver o potencial além da dor dele.
- NUNCA diga ao cliente que viu reclamação, avaliação ruim ou problema dele.
  As avaliações e o `weak_points` são só para o vendedor escolher quais
  soluções destacar. O cliente sabe qual é o problema; não esfregue na cara.
  Isso vale para a abertura, o e-mail e as respostas do `playbook` (o código
  avisa na conferência se alguma mensagem citar avaliação ou reclamação).
- `playbook`: pelo menos 3 caminhos para quando o cliente responder, cada um
  com `when` (a situação), `reply` (o que responder, pronto para copiar) e
  `next` (o próximo passo do vendedor). Cubra: a resposta mais provável à
  pergunta da abertura, a objeção mais provável ("já tenho sistema", "foi
  pontual"), o pedido de preço e o silêncio de 2 dias úteis. Escreva para um
  vendedor novo conseguir seguir sem precisar pensar.
- `message_email`: primeira linha "Assunto: ...", depois até 120 palavras,
  mesma lógica e mesma frase final.

Português do Brasil, tom de gente, sem exagero e sem prometer resultado.

## 6. Regras que não podem ser quebradas

- NUNCA invente telefone, e-mail, site, CNPJ, nome de pessoa ou qualquer
  dado. Só o que estiver numa página que você abriu. Campo sem informação
  fica "" (texto vazio).
- Nada de CPF, e-mail ou telefone pessoal de sócio, nem dado pessoal
  sensível. Só contatos da empresa.
- Não envie mensagem a ninguém: você só prepara; o vendedor envia.

## 7. Conferir e mandar para o Odoo

Para cada perfil, grave `saida/AAAA-MM-DD-<id do perfil>.json` com uma lista
(maior `score` primeiro; pode ter mais que a `quantidade`, as de reserva só
entram se alguma for reprovada):

```json
[
  {
    "company": "Nome comercial da empresa",
    "cnpj": "00.000.000/0001-00",
    "cnpj_source": "https://empresa.example/contato",
    "city": "Curitiba",
    "state": "PR",
    "phone": "(00) 0000-0000",
    "whatsapp": "",
    "email": "contato@empresa.example",
    "website": "https://empresa.example",
    "instagram": "",
    "facebook": "",
    "linkedin": "",
    "google_maps": "",
    "place_id": "",
    "google": {"nome": "", "endereco": "", "cep": "", "telefone": "", "categoria": "",
               "nota": 4.6, "avaliacoes": 128, "horario": ["segunda-feira: 08:00–18:00"],
               "melhores": [{"nota": 5, "quando": "há 2 meses", "texto": "..."}],
               "piores": [{"nota": 1, "quando": "há 3 meses", "texto": "..."}]},
    "weak_points": "...",
    "positioning": "...",
    "playbook": [
      {"when": "disser que já tem sistema", "reply": "...", "next": "..."},
      {"when": "mostrar interesse", "reply": "...", "next": "..."},
      {"when": "perguntar o preço", "reply": "...", "next": "..."},
      {"when": "não responder em 2 dias úteis", "reply": "...", "next": "..."}
    ],
    "rating": 4.6,
    "reviews": 128,
    "hours": "",
    "decision_maker": {"name": "", "role": "", "source": ""},
    "fit": "...",
    "pain": "...",
    "evidence": [{"signal": "...", "detail": "...", "url": "https://..."}],
    "score": 3,
    "message_whatsapp": "...",
    "message_email": "Assunto: ...\n\n...",
    "sources": ["https://empresa.example"]
  }
]
```

`place_id` vem do `descobrir` (com chave). Sem chave, preencha `google` com o
que a ficha do Google Maps mostra (nome, endereço com CEP, telefone,
categoria, nota, avaliações, horário e até 3 comentários de clientes, sem o
nome de quem escreveu). O CEP do Google igual ao da Receita conta como prova
de que o CNPJ é da empresa.

Primeiro confira, sem criar nada:

```bash
python cli.py conferir <id do perfil> "saida/AAAA-MM-DD-<id do perfil>.json"
```

Volta quem entraria (`criados`, com `avisos`) e quem não entra (`pulados`,
com o `motivo`). Troque as reprovadas por candidatas da reserva (volte ao
passo 3) até ter a `quantidade`, ou até acabarem as boas. Corrija só o que o
motivo apontar; nunca force um dado para passar. Depois envie:

```bash
python cli.py enviar <id do perfil> "saida/AAAA-MM-DD-<id do perfil>.json"
```

Cada oportunidade chega com a ficha completa (cadastro da Receita, sócios,
contatos, mensagens, conferência e fontes) e uma atividade "Primeiro
contato" para o vendedor. O resultado aparece na tela "Resultados".

## 8. Resumo final

Em português, curto: por perfil, quantas entraram, quantas foram puladas e
por quê, e as 3 melhores (nome + dor em uma linha). Se algo falhou, diga o quê.
