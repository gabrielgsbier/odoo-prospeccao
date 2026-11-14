<div align="center">

# Prospecção para o Odoo

**Todo dia de manhã, empresas novas no seu CRM, já com a dor provável e a mensagem pronta.**

![Python 3](https://img.shields.io/badge/Python-3-3776AB?logo=python&logoColor=white)
![Odoo 19](https://img.shields.io/badge/Odoo-19-714B67?logo=odoo&logoColor=white)
![Sem dependências](https://img.shields.io/badge/depend%C3%AAncias-nenhuma-22c55e)
![Custo](https://img.shields.io/badge/custo%20extra-zero-22c55e)
![Licença MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-blue)

<img src="docs/resultados.png" alt="Tela de resultados" width="820">

</div>

## O que é

Uma tela local que transforma o Claude do seu computador num **pesquisador de clientes**
para o CRM do Odoo 19. Você diz o que vende e quem quer encontrar. Todo dia ele busca
empresas na web e cria as oportunidades no Odoo, prontas para o vendedor ligar.

- 🔎 **Encontra** empresas do segmento e da cidade, no Google Maps, nos sites e nas redes.
- 🏛️ **Confere na Receita Federal**: CNPJ ativo, cidade, porte, atividade (CNAE), abertura e **sócios**.
- 🎯 **Qualifica** pelos sinais de dor que você escolheu, com a evidência e o link de onde viu.
- 📨 **Entrega no CRM** uma ficha completa: quem decide, mensagem pronta, contatos, cadastro oficial e a atividade "Primeiro contato".

**Sem custo extra:** a pesquisa roda na sua assinatura do Claude.
**Sem customizar o Odoo:** só a API JSON-2 que já vem no Odoo 19.

## Como funciona

```mermaid
flowchart LR
    A["🖥️ Tela local<br/>perfis de busca"] --> B["🤖 Claude<br/>tarefa diária às 6h"]
    B --> C["🌐 Web<br/>Maps, sites, redes"]
    C --> B
    B --> D["🐍 cli.py<br/>confere tudo"]
    R["🏛️ Receita Federal<br/>CNPJ, sócios, CNAE"] --> D
    D --> E["🟣 Odoo 19<br/>API JSON-2"]
    E --> F["✅ Oportunidade<br/>com ficha completa"]
```

**A IA pesquisa, o código confere.** Para cada empresa, o `cli.py`:

| Confere | Como |
|---|---|
| CNPJ existe e está ativo | dígito verificador (inclusive o CNPJ alfanumérico) e consulta na Receita (BrasilAPI, com reserva na Minha Receita e na CNPJá) |
| É do perfil | cidade, porte e atividade (CNAE) iguais aos do cadastro oficial |
| É a mesma empresa | nome igual à razão social ou ao nome fantasia; se não, telefone igual ao da Receita ou CNPJ publicado no próprio site |
| Não está no Odoo | mesmo CNPJ, outra filial, site, telefone ou nome na cidade |
| Contato presta | DDD e formato do telefone, e-mail válido, site abrindo; o que falha não vai para os campos |

Antes de enviar, `python cli.py conferir` mostra quem entra e por que as outras ficaram de fora.

## Instalar em 1 minuto

1. Tenha o [Python 3](https://www.python.org/downloads/) (no Windows, marque *Add python.exe to PATH*).
2. Baixe o projeto:
   ```bash
   git clone https://github.com/gabrielgsbier/odoo-prospeccao.git
   ```
3. Abra com dois cliques em **`Iniciar.bat`** (Mac/Linux: `./iniciar.sh`). O navegador abre sozinho.
4. Siga as quatro abas da tela:

| | |
|---|---|
| **1. Conexão**<br/>Endereço da base e uma chave de API. Só isso.<br/><img src="docs/conexao.png" width="400"> | **2. Perfis**<br/>Segmento, cidade, sinais de dor, porte e CNAE da Receita.<br/><img src="docs/perfis.png" width="400"> |
| **3. Agendar**<br/>Copie o texto e crie a tarefa diária no app Claude.<br/><img src="docs/agendar.png" width="400"> | **4. Resultados**<br/>O que chegou no Odoo, com link para abrir.<br/><img src="docs/resultados.png" width="400"> |

> A chave de API sai do Odoo em **Preferências → Segurança da conta → Nova chave de API**.
> Use um usuário com acesso de vendas.

## O que chega no Odoo

Os campos do CRM vêm preenchidos: empresa (razão social), quem decide e o cargo, telefone,
e-mail, site, endereço completo com CEP, estado, estrelas, marcador, vendedor e a origem
"Prospecção automática". Nas notas, a ficha:

<div align="center"><img src="docs/ficha.png" alt="Ficha da empresa dentro da oportunidade no Odoo" width="640"></div>

Para o vendedor, fica uma atividade **Primeiro contato** para hoje, com o nome de quem procurar.

## Privacidade

- 🔒 A chave fica só no seu computador, em `dados/` (fora do Git).
- 🏛️ Só dados públicos: o cadastro aberto da Receita traz nome e cargo dos sócios; CPF nunca entra.
- 🏠 A tela atende só em `127.0.0.1`.
- ✋ Nenhuma mensagem sai sozinha: o envio é sempre um clique do vendedor.
- ⚖️ Só empresas, e toda mensagem oferece parar de receber (LGPD).

## Estrutura

```
Iniciar.bat / iniciar.sh   um clique para abrir
app.py + web/              a tela local
cli.py                     comandos que a rotina diária usa
ROTINA.md                  o passo a passo que o Claude segue
prospeccao/odoo.py         cliente da API JSON-2 do Odoo
prospeccao/receita.py      consulta e regras do CNPJ na Receita Federal
prospeccao/leads.py        conferência, duplicados e criação no CRM
prospeccao/ficha.py        a ficha que vai nas notas da oportunidade
```

Python puro, só biblioteca padrão: nada para instalar além do Python.

## Licença

[MIT](LICENSE): use, adapte e distribua à vontade, mantendo o aviso de autoria.

---

<div align="center">

Feito por **Gabriel Giuseppe Sahina Bier**

[![GitHub](https://img.shields.io/badge/GitHub-gabrielgsbier-181717?logo=github)](https://github.com/gabrielgsbier)

</div>
