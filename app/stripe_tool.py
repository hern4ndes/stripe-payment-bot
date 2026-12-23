import stripe
import os
from datetime import datetime
from dotenv import load_dotenv
from langchain_core.runnables import RunnableConfig
from langchain_core.tools import tool

# Carrega as variáveis de ambiente do arquivo .env
load_dotenv()

# Configura a chave da API do Stripe
stripe.api_key = os.getenv("STRIPE_API_KEY")

@tool
def ask_for_product_details() -> str:
    """
    Ferramenta para solicitar informações do produto quando estão faltando.
    Returns:
        Uma mensagem pedindo para o usuário fornecer o nome e preço do produto.
    """
    return "Para criar um link de pagamento, preciso de algumas informações:\n\n📦 Nome do produto\n💰 Preço (em reais)\n\nPor favor, me informe esses dados. Exemplo: 'Curso de Python por R$ 99,90'"

@tool
def create_stripe_payment_link(product_name: str, price_in_cents: int, config: RunnableConfig, currency: str = "brl", customer_id: str = None) -> str:
    """
    Cria um produto e um link de pagamento no Stripe com identificador único.
    Args:
        product_name: O nome do produto a ser vendido.
        price_in_cents: O preço do produto em centavos (ex: R$ 10,00 deve ser 1000).
        currency: A moeda do pagamento (padrão é 'brl').
        customer_id: ID único do cliente (opcional, será gerado automaticamente se não fornecido).
    Returns:
        A URL do link de pagamento gerado ou uma mensagem de erro.
    """
    if not product_name or not price_in_cents:
        return "Erro: O nome do produto e o preço são obrigatórios."

    try:
        import uuid
        
        # Gera um ID único se não foi fornecido
        if not customer_id:
            customer_id = f"customer_{uuid.uuid4().hex[:8]}"
        
        metadata = {
            "customer_id": customer_id,
            "product_name": product_name,
            "created_by": "payment_bot"
        }
        # O telefone vem de quem chama o agente (ex.: WhatsApp), não do modelo
        phone_number = config.get("configurable", {}).get("phone_number")
        if phone_number:
            metadata["phone_number"] = phone_number
        
        print(f"📦 Criando produto no Stripe: {product_name}")
        # 1. Criar o Produto
        product = stripe.Product.create(name=product_name)

        print(f"💰 Criando preço: {price_in_cents} {currency.upper()}")
        # 2. Criar o Preço associado ao produto
        price = stripe.Price.create(
            product=product.id,
            unit_amount=price_in_cents,
            currency=currency,
        )

        print("🔗 Gerando link de pagamento...")
        # 3. Criar o Link de Pagamento com metadados únicos
        payment_link = stripe.PaymentLink.create(
            line_items=[{"price": price.id, "quantity": 1}],
            after_completion={
                "type": "hosted_confirmation", 
                "hosted_confirmation": {
                    "custom_message": f"Pagamento concluído com sucesso! ID: {customer_id}"
                }
            },
            metadata=metadata
        )

        print(f"✅ Link gerado com sucesso: {payment_link.url}")
        return f"""✅ Link de pagamento gerado com sucesso!

🔗 **URL:** {payment_link.url}

🆔 **ID do Cliente:** {customer_id}
🆔 **ID do Link:** {payment_link.id}

💡 **Para monitorar este pagamento específico, use:**
   `verificar cliente {customer_id}`

🔔 **O sistema detectará automaticamente quando este cliente pagar!**"""

    except Exception as e:
        print(f"❌ Erro na API do Stripe: {e}")
        return f"Ocorreu um erro ao tentar gerar o link de pagamento: {e}"

@tool
def check_payment_status(session_id: str) -> str:
    """
    Verifica o status de uma Sessão de Checkout do Stripe usando seu ID.
    Args:
        session_id: O ID da Sessão de Checkout (gerado por create_checkout_session).
    Returns:
        Uma string informando se o pagamento foi concluído ou se está pendente.
    """
    if not session_id:
        return "Erro: O ID da sessão não foi fornecido. Crie um pagamento primeiro."
    try:
        print(f"🔎 Verificando status da sessão: {session_id}")
        session = stripe.checkout.Session.retrieve(session_id)
        status = session.get('payment_status')
        
        if status == 'paid':
            print("✅ Pagamento concluído.")
            return "O pagamento foi concluído com sucesso!"
        else:
            print("⏳ Pagamento pendente.")
            return f"O pagamento ainda está pendente (status: {status})."
            
    except Exception as e:
        print(f"❌ Erro ao verificar status: {e}")
        return f"Não foi possível verificar o status do pagamento: {e}"

@tool
def send_payment_notification(payment_link_id: str, customer_email: str = None) -> str:
    """
    Envia uma notificação de pagamento bem-sucedido.
    Args:
        payment_link_id: O ID do payment link do Stripe.
        customer_email: Email do cliente (opcional).
    Returns:
        Uma mensagem de confirmação com detalhes do pagamento.
    """
    try:
        print(f"🔔 Verificando pagamento para link: {payment_link_id}")
        
        # Busca informações do payment link
        payment_link = stripe.PaymentLink.retrieve(payment_link_id)
        
        # Busca sessões de checkout relacionadas a este payment link
        sessions = stripe.checkout.Session.list(
            payment_link=payment_link_id,
            limit=10
        )
        
        paid_sessions = [s for s in sessions.data if s.payment_status == 'paid']
        
        if paid_sessions:
            session = paid_sessions[0]  # Pega a sessão mais recente paga
            
            # Busca detalhes do produto
            line_items = stripe.checkout.Session.list_line_items(session.id)
            
            amount_total = session.amount_total / 100  # Converte de centavos para reais
            currency = session.currency.upper()
            customer_name = session.customer_details.name if session.customer_details else "Cliente"
            customer_email_used = session.customer_details.email if session.customer_details else customer_email
            
            product_name = "Produto"
            if line_items.data:
                product_name = line_items.data[0].description
            
            notification_message = f"""
🎉 PAGAMENTO CONFIRMADO! 🎉

✅ Status: Pagamento realizado com sucesso
👤 Cliente: {customer_name}
📧 Email: {customer_email_used or 'Não informado'}
📦 Produto: {product_name}
💰 Valor: {currency} {amount_total:.2f}
🆔 ID da Transação: {session.payment_intent}
📅 Data: {session.created}

Obrigado pela sua compra! 🙏
            """
            
            print("✅ Notificação de pagamento enviada!")
            return notification_message.strip()
        else:
            return f"❌ Nenhum pagamento confirmado encontrado para este link ainda."
            
    except Exception as e:
        print(f"❌ Erro ao verificar pagamento: {e}")
        return f"Erro ao verificar status do pagamento: {e}"

@tool
def check_customer_payment(customer_id: str) -> str:
    """
    Verifica o status de pagamento de um cliente específico usando seu ID único.
    Args:
        customer_id: O ID único do cliente gerado na criação do link.
    Returns:
        Uma string informando se o pagamento foi concluído ou se está pendente.
    """
    if not customer_id:
        return "Erro: O ID do cliente não foi fornecido."
    
    try:
        print(f"🔍 Buscando pagamentos para cliente: {customer_id}")
        
        # Busca sessões de checkout com este customer_id nos metadados
        sessions = stripe.checkout.Session.list(
            limit=50  # Busca mais sessões para garantir que encontre
        )
        
        customer_sessions = []
        for session in sessions.data:
            # Busca pelo customer_id nos metadados da sessão ou do payment_link
            if hasattr(session, 'metadata') and session.metadata.get('customer_id') == customer_id:
                customer_sessions.append(session)
            elif hasattr(session, 'payment_link') and session.payment_link:
                # Busca detalhes do payment link para verificar metadados
                try:
                    payment_link = stripe.PaymentLink.retrieve(session.payment_link)
                    if payment_link.metadata.get('customer_id') == customer_id:
                        customer_sessions.append(session)
                except:
                    continue
        
        if not customer_sessions:
            return f"❌ Nenhuma sessão encontrada para o cliente {customer_id}. Verifique se o ID está correto."
        
        # Verifica o status da sessão mais recente
        latest_session = customer_sessions[0]  # Pega a mais recente
        
        if latest_session.payment_status == 'paid':
            amount_total = latest_session.amount_total / 100
            currency = latest_session.currency.upper()
            customer_name = latest_session.customer_details.name if latest_session.customer_details else "Cliente"
            customer_email = latest_session.customer_details.email if latest_session.customer_details else "Não informado"
            
            # Busca detalhes do produto
            line_items = stripe.checkout.Session.list_line_items(latest_session.id)
            product_name = "Produto"
            if line_items.data:
                product_name = line_items.data[0].description
            
            return f"""✅ **PAGAMENTO CONFIRMADO PARA CLIENTE {customer_id}!**

👤 **Cliente:** {customer_name}
📧 **Email:** {customer_email}
📦 **Produto:** {product_name}
💰 **Valor:** {currency} {amount_total:.2f}
🆔 **Transação:** {latest_session.payment_intent}
📅 **Data:** {datetime.fromtimestamp(latest_session.created).strftime('%d/%m/%Y às %H:%M:%S')}

🎉 **Pagamento processado com sucesso!**"""
        else:
            return f"⏳ **Pagamento do cliente {customer_id} ainda está pendente.**\n\nStatus atual: {latest_session.payment_status}"
            
    except Exception as e:
        print(f"❌ Erro ao verificar pagamento do cliente: {e}")
        return f"Erro ao verificar pagamento do cliente {customer_id}: {e}"

# Exemplo de como testar a função diretamente
if __name__ == '__main__':
    # Para testar uma 'Tool', use o método .invoke() com um dicionário
    tool_input = {
        "product_name": "Curso de IA Avançado",
        "price_in_cents": 5000
    }
    test_link = create_stripe_payment_link.invoke(tool_input)
    print(test_link)