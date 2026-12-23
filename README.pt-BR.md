**[English](README.md)** | Português

# Payment Bot

Agente de IA que cria links de pagamento no Stripe a partir de uma conversa em português. Usa LangGraph para o fluxo e o GPT-4o para entender o pedido.

Você diz o produto e o preço, e o bot cria o produto, o preço e o link no Stripe. Se faltar alguma informação, ele pergunta.

> Projeto de estudo. Use apenas com a chave de **teste** do Stripe.

![Conversa no WhatsApp: o usuário confirma a consulta, recebe o link de pagamento e o sistema avisa que o pagamento foi confirmado](docs/whatsapp.png)

*A ferramenta de pagamento em uso em um agente de agendamento de consultas no WhatsApp, com pagamento de teste.*

## O que ele faz

- Cria links de pagamento a partir de frases como "Curso de Python por R$ 150".
- Lembra do que foi dito na conversa, até você sair ou digitar `resetar`.
- Gera um ID para cada cliente, usado para consultar o pagamento depois.
- Verifica a cada 30 segundos se algum pagamento foi concluído e avisa.

## Como rodar

Você precisa de Python 3.11 ou mais novo, [Poetry](https://python-poetry.org/), uma chave da OpenAI e uma chave de teste do Stripe.

1. Clone e instale:

   ```bash
   git clone https://github.com/hern4ndes/stripe-payment-bot.git
   cd stripe-payment-bot
   poetry install
   ```

2. Crie um arquivo `.env` na raiz do projeto:

   ```env
   OPENAI_API_KEY=sua_chave_da_openai
   STRIPE_API_KEY=sk_test_sua_chave
   ```

3. Inicie o bot:

   ```bash
   poetry run python bot.py
   ```

## Exemplo de conversa

```text
Você: Curso de Python
Bot: Ótimo! Qual o preço do Curso de Python?

Você: 150 reais
Bot: Pronto! O link do Curso de Python por R$ 150,00 é https://buy.stripe.com/test_...
     ID do cliente: customer_abc12345
```

As respostas são geradas pelo modelo, então o texto varia.

| Comando | O que faz |
|---|---|
| `verificar cliente customer_abc12345` | Consulta o pagamento daquele cliente |
| `resetar` | Apaga a conversa e começa de novo |
| `sair` | Encerra o bot |

## Como funciona

```mermaid
flowchart LR
    U[Mensagem] --> A[Agente GPT-4o]
    A -->|precisa de uma ação| F[Ferramenta do Stripe]
    F --> A
    A -->|resposta pronta| R[Usuário]
```

| Ferramenta | Função |
|---|---|
| `create_stripe_payment_link` | Cria o produto, o preço e o link |
| `check_customer_payment` | Consulta o pagamento pelo ID do cliente |
| `check_payment_status` | Consulta uma sessão de checkout pelo ID |
| `send_payment_notification` | Busca o pagamento de um link e monta o resumo |
| `ask_for_product_details` | Pede o nome e o preço |

O código principal está em `bot.py`, e as ferramentas em `app/stripe_tool.py`.

## Uso no WhatsApp

A ferramenta de pagamento deste projeto foi usada em um agente de agendamento de consultas no WhatsApp, o do print. Três peças trabalham juntas:

- **[Z-API](https://www.z-api.io/):** recebe e envia as mensagens do WhatsApp.
- **[whatsapp_webhook](https://github.com/hern4ndes/whatsapp_webhook):** liga a Z-API ao agente e avisa quando o pagamento é confirmado.
- **[agent-service-toolkit](https://github.com/JoshuaC215/agent-service-toolkit):** executa o agente como serviço.

Para usar este agente do mesmo jeito:

1. Copie `bot.py` para `src/agents/payment_agent.py` e `app/stripe_tool.py` para `src/agents/stripe_tool.py`, no toolkit.
2. No `payment_agent.py`, troque `from app.stripe_tool import` por `from agents.stripe_tool import`.
3. Instale o Stripe no toolkit com `uv add "stripe>=12.4,<13"` e coloque `STRIPE_API_KEY` no `.env` dele.
4. Registre o agente em `src/agents/agents.py`:

   ```python
   from agents.payment_agent import app as payment_agent

   agents = {
       # ...
       "payment-agent": Agent(description="Cria links de pagamento.", graph_like=payment_agent),
   }
   ```

5. No `whatsapp_webhook`, use `AGENT_ID=payment-agent`.

O webhook envia o telefone da pessoa em `agent_config`, e a ferramenta grava esse telefone no link. É assim que o aviso de pagamento chega a quem pagou.
