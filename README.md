English | **[Português](README.pt-BR.md)**

# Payment Bot

An AI agent that creates Stripe payment links from a conversation. It uses LangGraph for the agent flow and GPT-4o to understand the request. The agent talks to customers in Brazilian Portuguese.

You tell it the product and the price, and it creates the product, the price and the payment link in Stripe. If something is missing, it asks.

> Study project. Use it only with a Stripe **test** key.

![WhatsApp conversation in Portuguese: the user confirms an appointment, receives a payment link, and gets a message once the payment is confirmed](docs/whatsapp.png)

*The payment tool in use inside an appointment scheduling agent on WhatsApp, with a test payment. The user confirms the appointment, gets the link, and is notified once it is paid.*

## What it does

- Creates payment links from messages such as "Curso de Python por R$ 150" (Python course for R$ 150).
- Remembers the conversation until you leave or type `resetar`.
- Generates an ID for each customer, used to look up the payment later.
- Checks every 30 seconds for completed payments and lets you know.

## Getting started

You need Python 3.11 or later, [Poetry](https://python-poetry.org/), an OpenAI key and a Stripe test key.

1. Clone and install:

   ```bash
   git clone https://github.com/hern4ndes/stripe-payment-bot.git
   cd stripe-payment-bot
   poetry install
   ```

2. Create a `.env` file in the project root:

   ```env
   OPENAI_API_KEY=your_openai_key
   STRIPE_API_KEY=sk_test_your_key
   ```

3. Start the bot:

   ```bash
   poetry run python bot.py
   ```

## Example conversation

Translated from Portuguese:

```text
You: Python course
Bot: Great! What is the price of the Python course?

You: 150 reais
Bot: Done! Here is the link for the Python course at R$ 150.00: https://buy.stripe.com/test_...
     Customer ID: customer_abc12345
```

The model writes the replies, so the wording varies.

| Command | What it does |
|---|---|
| `verificar cliente customer_abc12345` | Looks up that customer's payment |
| `resetar` | Clears the conversation and starts over |
| `sair` | Exits the bot |

## How it works

```mermaid
flowchart LR
    U[Message] --> A[GPT-4o agent]
    A -->|needs an action| F[Stripe tool]
    F --> A
    A -->|answer ready| R[User]
```

| Tool | Purpose |
|---|---|
| `create_stripe_payment_link` | Creates the product, the price and the link |
| `check_customer_payment` | Looks up a payment by customer ID |
| `check_payment_status` | Looks up a checkout session by ID |
| `send_payment_notification` | Finds the payment for a link and builds a summary |
| `ask_for_product_details` | Asks for the name and the price |

The main code is in `bot.py`, and the tools are in `app/stripe_tool.py`.

## Using it on WhatsApp

The payment tool in this project was used in an appointment scheduling agent on WhatsApp, the one in the screenshot. Three pieces work together:

- **[Z-API](https://www.z-api.io/):** sends and receives the WhatsApp messages.
- **[whatsapp_webhook](https://github.com/hern4ndes/whatsapp_webhook):** connects Z-API to the agent and notifies the person when the payment is confirmed.
- **[agent-service-toolkit](https://github.com/JoshuaC215/agent-service-toolkit):** runs the agent as a service.

To run this agent the same way:

1. In the toolkit, copy `bot.py` to `src/agents/payment_agent.py` and `app/stripe_tool.py` to `src/agents/stripe_tool.py`.
2. In `payment_agent.py`, change `from app.stripe_tool import` to `from agents.stripe_tool import`.
3. Install Stripe in the toolkit with `uv add "stripe>=12.4,<13"` and add `STRIPE_API_KEY` to its `.env`.
4. Register the agent in `src/agents/agents.py`:

   ```python
   from agents.payment_agent import app as payment_agent

   agents = {
       # ...
       "payment-agent": Agent(description="Creates payment links.", graph_like=payment_agent),
   }
   ```

5. In `whatsapp_webhook`, set `AGENT_ID=payment-agent`.

The webhook sends the person's phone number in `agent_config`, and the tool stores it in the payment link. That is how the payment notification reaches the person who paid.
