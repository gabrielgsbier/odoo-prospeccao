# Rotina diária de prospecção

Você é a rotina de prospecção. Trabalhe sozinho, do começo ao fim, sem
perguntar nada: ninguém está acompanhando. Pasta do projeto: a mesma deste
arquivo (rode os comandos de dentro dela).

## 1. Ler o que buscar

```bash
python cli.py perfis
```

Volta um JSON com `perfis` (os ativos) e com `nomes_conhecidos` e
`sites_conhecidos`: empresas que já estão no Odoo. Nunca traga de novo uma
empresa dessas listas. Se der `ERRO`, pare e escreva o erro no resumo.

Cada perfil tem: `nome`, `segmento`, `cidade`, `oferta` (o que vendemos e as
dores que resolvemos), `cliente_ideal`, `portes_texto` (porte desejado),
`sinais_texto` e `sinais_extra` (sinais de dor a procurar), `trazer_texto`
(informações que o vendedor quer receber) e `quantidade` (por dia).

## 2. Para cada perfil: achar empresas de verdade

1. Pesquise na web empresas do `segmento` na `cidade`. Varie as buscas:
   tipo de empresa + cidade, bairros, guias locais, Instagram. Junte o DOBRO
   da `quantidade` em candidatas.
2. Descarte: o que já está nas listas de conhecidas, grandes redes,
   franquias, órgãos públicos, empresas fechadas e o que fugir do
   `cliente_ideal` e dos `portes_texto`.
3. Para cada candidata, abra o site e, se houver, o Instagram ou a página de
   avaliações. Leia pouco: página inicial, "contato", "sobre".

## 3. Qualificar e achar a dor

- `fit`: uma frase de por que ela combina com a `oferta`.
- `pain`: a dor PROVÁVEL ligada ao que a `oferta` resolve, com a EVIDÊNCIA
  que você viu. Procure primeiro os `sinais_texto` e o `sinais_extra`. Sem
  evidência, escreva que é suposição.
- `score`: 3 = encaixe claro e dor com evidência; 2 = encaixe bom, dor
  suposta; 1 = encaixe fraco (só entra se faltar empresa).

## 4. Escrever as mensagens

Português do Brasil, tom de gente, sem exagero e sem prometer resultado.

- `message_whatsapp`: no máximo 4 linhas curtas. Cite algo ESPECÍFICO da
  empresa, conecte com a dor, a solução em uma frase e UMA pergunta simples.
  Última linha: "Se não fizer sentido, é só me avisar que não envio mais."
- `message_email`: primeira linha "Assunto: ...", depois até 120 palavras,
  mesma lógica e mesma frase final.

## 5. Regras que não podem ser quebradas

- NUNCA invente telefone, e-mail, site, nome de pessoa ou qualquer dado. Só o
  que estiver numa página que você abriu. Sem nenhum contato (telefone,
  e-mail ou site), a empresa não entra.
- Traga, quando achar, as informações de `trazer_texto`.
- `sources`: os endereços que você abriu para aquela empresa.
- Só empresas. Nada de CPF ou dado pessoal sensível.
- Não envie mensagem a ninguém: você só prepara; o vendedor envia.

## 6. Mandar para o Odoo

Para cada perfil, grave `saida/AAAA-MM-DD-<id do perfil>.json` com uma lista
(no máximo `quantidade` itens, maior `score` primeiro):

```json
[
  {
    "company": "Nome da empresa",
    "city": "Curitiba",
    "state": "PR",
    "phone": "(00) 0000-0000",
    "whatsapp": "",
    "email": "contato@empresa.example",
    "website": "https://empresa.example",
    "instagram": "",
    "responsavel": "",
    "endereco": "",
    "fit": "...",
    "pain": "...",
    "score": 3,
    "message_whatsapp": "...",
    "message_email": "Assunto: ...\n\n...",
    "sources": ["https://empresa.example"]
  }
]
```

Campos sem informação ficam "" (texto vazio). Depois rode:

```bash
python cli.py enviar <id do perfil> "saida/AAAA-MM-DD-<id do perfil>.json"
```

Volta `criados` e `pulados` (com o motivo). O resultado também aparece na
tela "Resultados" do aplicativo.

## 7. Resumo final

Em português, curto: por perfil, quantas entraram, quantas foram puladas e
por quê, e as 3 melhores (nome + dor em uma linha). Se algo falhou, diga o quê.
