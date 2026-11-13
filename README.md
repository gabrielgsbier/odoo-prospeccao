# Prospecção de leads para o Odoo

Todo dia, empresas novas no seu CRM do Odoo 19, com a dor provável, a
mensagem pronta de WhatsApp e e-mail e uma atividade "Primeiro contato" para
o vendedor. **Sem custo**: quem pesquisa é o Claude do seu computador, pela sua
assinatura. **Sem customizar o Odoo**: usa só a API aberta do Odoo 19 (a
documentação de cada base fica em `<sua base>/doc`) e o que o CRM já tem.

## Começar (um clique)

1. Precisa do Python 3 (https://www.python.org/downloads/; no Windows marque
   "Add python.exe to PATH").
2. Clique em **Iniciar.bat** (Mac/Linux: `./iniciar.sh`). Abre no navegador.
3. **Conexão**: o endereço da base e uma chave de API do Odoo (Preferências,
   Segurança da conta, Nova chave de API). Use um usuário com acesso de vendas.
4. **Perfis**: o que buscar (segmento, cidade, o que você vende, sinais de
   dor, informações que quer receber, quantos por dia, vendedor).
5. **Agendar**: copie o texto e crie a tarefa no app Claude (todo dia, 6h).
6. **Resultados**: o que chegou, com link para abrir no Odoo.

## O que entra no Odoo

Oportunidade (ou lead) com nome, telefone, e-mail, site, cidade e estado;
estrelas = nota de 1 a 3; o marcador do perfil; vendedor; na descrição: por
que combina, a dor com a evidência, as mensagens, o link do WhatsApp com a
mensagem pronta e as fontes; e a atividade "Primeiro contato" para hoje.
Empresa repetida (mesmo site, telefone ou nome na mesma cidade) não entra: o
código confere, não a IA.

## Peças

| Arquivo | Para quê |
|---|---|
| `Iniciar.bat`, `app.py`, `web/` | A tela local (só em 127.0.0.1) |
| `cli.py` | Os comandos que a rotina usa (`perfis`, `enviar`, `testar`) |
| `ROTINA.md` | O passo a passo que o Claude segue todo dia |
| `prospeccao/` | Conexão com o Odoo, perfis e regras de duplicado |
| `dados/`, `saida/` | Sua conexão, seus perfis e o histórico (fora do Git) |

## Cuidados

- A chave de API fica em `dados/config.json`, só neste computador.
- O app Claude precisa estar aberto no horário; fechado, roda quando abrir.
- Envio de WhatsApp é sempre um clique do vendedor: automático, ou paga a API
  oficial, ou arrisca bloquear o número.
- LGPD: só empresas; toda mensagem termina oferecendo parar de receber.
