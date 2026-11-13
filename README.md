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

- 🔎 **Encontra** empresas do segmento e da cidade que você escolheu.
- 🎯 **Qualifica** pelos sinais de dor que importam para você (pedido pelo WhatsApp, sem site, vende por representantes...).
- 📨 **Entrega no CRM** com nota de 1 a 3 estrelas, mensagem pronta e a atividade "Primeiro contato".

**Sem custo extra:** a pesquisa roda na sua assinatura do Claude.
**Sem customizar o Odoo:** só a API JSON-2 que já vem no Odoo 19.

## Como funciona

```mermaid
flowchart LR
    A["🖥️ Tela local<br/>perfis de busca"] --> B["🤖 Claude<br/>tarefa diária às 6h"]
    B --> C["🌐 Web<br/>site, redes, avaliações"]
    C --> B
    B --> D["🐍 cli.py<br/>tira duplicados"]
    D --> E["🟣 Odoo 19<br/>API JSON-2"]
    E --> F["✅ Oportunidade<br/>+ dor + mensagem + atividade"]
```

A IA pesquisa e escreve. O código confere duplicados (mesmo site, telefone ou nome na
cidade) e fala com o Odoo, então nada entra repetido.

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
| **1. Conexão**<br/>Endereço da base e uma chave de API. Só isso.<br/><img src="docs/conexao.png" width="400"> | **2. Perfis**<br/>Segmento, cidade, o que você vende e os sinais de dor.<br/><img src="docs/perfis.png" width="400"> |
| **3. Agendar**<br/>Copie o texto e crie a tarefa diária no app Claude.<br/><img src="docs/agendar.png" width="400"> | **4. Resultados**<br/>O que chegou no Odoo, com link para abrir.<br/><img src="docs/resultados.png" width="400"> |

> A chave de API sai do Odoo em **Preferências → Segurança da conta → Nova chave de API**.
> Use um usuário com acesso de vendas.

## O que chega no Odoo

Cada empresa vira uma oportunidade com nome, telefone, e-mail, site e cidade, as estrelas,
o marcador do perfil e o vendedor. A descrição traz por que combina, a dor com a evidência,
a mensagem de WhatsApp e de e-mail, o link `wa.me` com o texto pronto e as fontes.
Para o vendedor, fica uma atividade **Primeiro contato** para hoje.

## Privacidade

- 🔒 A chave fica só no seu computador, em `dados/` (fora do Git).
- 🏠 A tela atende só em `127.0.0.1`.
- ✋ Nenhuma mensagem sai sozinha: o envio é sempre um clique do vendedor.
- ⚖️ Só empresas, e toda mensagem oferece parar de receber (LGPD).

## Estrutura

```
Iniciar.bat / iniciar.sh   um clique para abrir
app.py + web/              a tela local
cli.py                     comandos que a rotina diária usa
ROTINA.md                  o passo a passo que o Claude segue
prospeccao/                cliente da API JSON-2, perfis e duplicados
```

Python puro, só biblioteca padrão: nada para instalar além do Python.

## Licença

[MIT](LICENSE): use, adapte e distribua à vontade, mantendo o aviso de autoria.

---

<div align="center">

Feito por **Gabriel Giuseppe Sahina Bier**

[![GitHub](https://img.shields.io/badge/GitHub-gabrielgsbier-181717?logo=github)](https://github.com/gabrielgsbier)

</div>
