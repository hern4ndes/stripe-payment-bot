# 💳 Payment Bot - Sistema de Pagamentos com Stripe

Um bot inteligente para criação automática de links de pagamento usando LangChain, LangGraph e Stripe.

## ✨ Funcionalidades

- 🤖 **Bot conversacional** para criar links de pagamento
- 💰 **Integração com Stripe** para processamento de pagamentos
- 🔍 **Verificação automática** de status de pagamentos
- 📊 **Monitoramento** de transações em tempo real
- 🎯 **Interface simples** via linha de comando

## 🚀 Como usar

### 1. Configuração inicial

```bash
# Instalar dependências
poetry install

# Configurar variáveis de ambiente
cp .env.example .env
# Edite o .env com suas chaves
```

### 2. Configurar .env

```env
OPENAI_API_KEY="sua_chave_openai"
STRIPE_API_KEY="sua_chave_stripe_test"
```

### 3. Executar o bot

```bash
poetry run python bot.py
```

## 💬 Exemplos de uso

```
🤖 Bot: Olá! Sou um bot de pagamentos v2.0.
Você: Quero criar um link para venda de curso de Python por R$ 99,90

🤖 Bot: ✅ Link de pagamento gerado com sucesso!
🔗 URL: https://buy.stripe.com/test_...
🆔 ID do Cliente: customer_abc123
```

## 🛠️ Ferramentas disponíveis

- **create_stripe_payment_link**: Cria produtos e links de pagamento
- **check_payment_status**: Verifica status de uma sessão
- **ask_for_product_details**: Solicita informações em falta
- **send_payment_notification**: Monitora pagamentos concluídos

## 📋 Estrutura do projeto

```
payment-bot/
├── app/
│   ├── __init__.py
│   └── stripe_tool.py      # Ferramentas do Stripe
├── bot.py                  # Bot principal
├── .env                    # Configurações
├── pyproject.toml          # Dependências
└── README.md
```

## 🔧 Desenvolvimento

```bash
# Rodar em modo desenvolvimento
poetry run python bot.py

# Instalar nova dependência
poetry add nome-da-dependencia

# Verificar dependências
poetry show
```

## 📚 Tecnologias

- **LangChain**: Framework para aplicações com LLM
- **LangGraph**: Orquestração de agentes
- **OpenAI GPT-4**: Modelo de linguagem
- **Stripe**: Processamento de pagamentos
- **Poetry**: Gerenciamento de dependências

## 🎯 Casos de uso

- Criação rápida de links de pagamento
- Automação de vendas simples
- Integração com sistemas de cobrança
- Prototipagem de sistemas de pagamento

## 🧪 Testando o bot

O bot funciona de forma interativa. Exemplos de comandos:

```
"Quero criar um link de pagamento"
"Curso de Python por R$ 150"
"Verificar pagamento customer_123"
"Link para ebook por 30 reais"
```

## 📞 Suporte

Para dúvidas ou problemas:
1. Verifique se as chaves API estão corretas no `.env`
2. Confirme que o Stripe está configurado em modo teste
3. Verifique se todas as dependências estão instaladas

---

**Desenvolvido com ❤️ usando LangChain + Stripe**
