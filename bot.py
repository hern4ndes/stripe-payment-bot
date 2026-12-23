import os
import operator
import threading
import time
from typing import TypedDict, Annotated, List
from datetime import datetime

from dotenv import load_dotenv
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, ToolMessage, SystemMessage
from langchain_core.runnables import RunnableConfig
from langchain_openai import ChatOpenAI
from langgraph.graph import StateGraph, END

# Importa as ferramentas existentes
from app.stripe_tool import create_stripe_payment_link, check_payment_status, ask_for_product_details, send_payment_notification, check_customer_payment

import stripe

load_dotenv()
stripe.api_key = os.getenv("STRIPE_API_KEY")

# 1. Definir o Estado do Agente (com memória persistente)
class AgentState(TypedDict):
    messages: Annotated[List[BaseMessage], operator.add]

# 2. Configurar Ferramentas e Modelo
tools_dict = {
    "create_stripe_payment_link": create_stripe_payment_link,
    "check_payment_status": check_payment_status,
    "ask_for_product_details": ask_for_product_details,
    "send_payment_notification": send_payment_notification,
    "check_customer_payment": check_customer_payment
}

system_prompt = """Você é um assistente especializado em pagamentos que ajuda a criar links de pagamento no Stripe.

REGRAS IMPORTANTES:
1. SEMPRE mantenha o contexto da conversa. Se o usuário mencionou um produto antes, LEMBRE-SE do nome.

2. Se o usuário forneceu apenas o NOME do produto, peça o PREÇO mas LEMBRE do nome.

3. Se o usuário forneceu apenas o PREÇO, peça o NOME do produto mas LEMBRE do preço.

4. Só use 'create_stripe_payment_link' quando tiver TANTO o nome QUANTO o preço.

5. Para criar link, converta preço para centavos (R$ 29,90 = 2990 centavos). porem mantenha o formato original (R$ 29,90) na resposta. fale com o usuário como se estivesse falando com um humano, por exemplo: "Perfeito! Vou criar o link para o Curso de Python por R$ 150,00".

6. Use 'check_customer_payment' quando o usuário quiser verificar pagamento de um cliente específico.

7. SEMPRE seja contextual e amigável.

EXEMPLOS DE CONTEXTO:
- User: "Curso de Python" → Bot: "Ótimo! Qual o preço do Curso de Python?"
- User: "50 reais" → Bot: "Perfeito! Vou criar o link para o Curso de Python por R$ 50,00"

EXEMPLOS DE VERIFICAÇÃO:
- "Verificar cliente customer_abc123" → Use check_customer_payment
- "O cliente customer_xyz pagou?" → Use check_customer_payment"""

model = ChatOpenAI(temperature=0, streaming=True, model="gpt-4o")
model_with_tools = model.bind_tools([create_stripe_payment_link, check_payment_status, ask_for_product_details, send_payment_notification, check_customer_payment])

# 3. Sistema de Monitoramento Automático de Pagamentos
class PaymentMonitor:
    def __init__(self):
        self.processed_payments = set()
        self.monitoring = False
        self.monitor_thread = None
        # Na primeira verificação, busca também os últimos 10 minutos
        self.last_check = int(time.time()) - 600
    
    def check_new_payments(self):
        """Verifica novos pagamentos automaticamente."""
        try:
            check_started = int(time.time())
            
            # Busca pela data do pagamento, não pela abertura do checkout.
            # O minuto extra cobre eventos que chegam atrasados à API.
            events = stripe.Event.list(
                types=[
                    'checkout.session.completed',
                    'checkout.session.async_payment_succeeded',
                ],
                created={'gte': self.last_check - 60},
                limit=100
            )
            
            for event in events.auto_paging_iter():
                session = event.data.object
                if session.payment_status == 'paid' and session.id not in self.processed_payments:
                    self.processed_payments.add(session.id)
                    self.notify_payment_success(session)
            
            self.last_check = check_started
                    
        except Exception as e:
            print(f"❌ Erro no monitoramento: {e}")
    
    def notify_payment_success(self, session):
        """Notifica pagamento bem-sucedido."""
        try:
            amount_total = session.amount_total / 100
            currency = session.currency.upper()
            customer_name = session.customer_details.name if session.customer_details else "Cliente"
            
            # Busca detalhes do produto
            line_items = stripe.checkout.Session.list_line_items(session.id)
            product_name = "Produto"
            if line_items.data:
                product_name = line_items.data[0].description
            
            # Busca customer_id dos metadados
            customer_id = "N/A"
            if hasattr(session, 'payment_link') and session.payment_link:
                try:
                    payment_link = stripe.PaymentLink.retrieve(session.payment_link)
                    customer_id = payment_link.metadata.get('customer_id', 'N/A')
                except:
                    pass
            
            print(f"""
🎉 PAGAMENTO CONFIRMADO!
🆔 Cliente: {customer_id}
👤 Nome: {customer_name}
📦 Produto: {product_name}
💰 Valor: {currency} {amount_total:.2f}
📅 Data: {datetime.fromtimestamp(session.created).strftime('%d/%m/%Y %H:%M:%S')}
            """)
            
        except Exception as e:
            print(f"❌ Erro ao notificar: {e}")
    
    def start_monitoring(self):
        """Inicia o monitoramento em background."""
        if not self.monitoring:
            self.monitoring = True
            self.monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
            self.monitor_thread.start()
            print("🔄 Monitoramento de pagamentos ATIVADO!")
    
    def stop_monitoring(self):
        """Para o monitoramento."""
        self.monitoring = False
        print("⏹️ Monitoramento de pagamentos DESATIVADO.")
    
    def _monitor_loop(self):
        """Loop principal do monitoramento."""
        while self.monitoring:
            self.check_new_payments()
            time.sleep(30)  # Verifica a cada 30 segundos

# Instância do monitor
payment_monitor = PaymentMonitor()

# 4. Funções do Grafo (com memória de conversa)
def call_model(state: AgentState):
    """Chama o modelo de linguagem para obter a próxima ação."""
    print("---CHAMANDO O MODELO---")
    
    # O prompt não fica salvo no estado, então precisa ir em toda chamada
    messages = [SystemMessage(content=system_prompt)] + state["messages"]
    
    response = model_with_tools.invoke(messages)
    return {"messages": [response]}

def call_tool(state: AgentState, config: RunnableConfig):
    """Executa todas as ferramentas chamadas pelo modelo."""
    print("---EXECUTANDO A FERRAMENTA---")
    last_message = state["messages"][-1]
    
    # A OpenAI exige uma resposta para cada tool_call da mensagem
    results = []
    for tool_call in last_message.tool_calls:
        print(f"DEBUG: tool_call = {tool_call}")
        
        try:
            tool_name = tool_call['name']
            tool = tools_dict.get(tool_name)
            
            if tool:
                tool_output = tool.invoke(tool_call['args'], config)
            else:
                tool_output = f"Unknown tool: {tool_name}"
                
        except Exception as e:
            print(f"ERRO na execução da ferramenta: {e}")
            tool_output = f"Erro ao executar a ferramenta: {str(e)}"
        
        results.append(ToolMessage(content=str(tool_output), tool_call_id=tool_call['id']))

    return {"messages": results}

def should_continue(state: AgentState):
    """Decide para qual nó ir a seguir."""
    last_message = state["messages"][-1]
    if last_message.tool_calls:
        return "action"
    return END


# 5. Construir o Grafo
workflow = StateGraph(AgentState)
workflow.add_node("agent", call_model)
workflow.add_node("action", call_tool)
workflow.set_entry_point("agent")
workflow.add_conditional_edges(
    "agent",
    should_continue,
    {"action": "action", "__end__": END},
)
workflow.add_edge("action", "agent")
app = workflow.compile()

# 6. Sistema de Conversa com Memória Persistente
class ConversationManager:
    def __init__(self):
        self.conversation_state = {"messages": []}
    
    def add_message(self, message):
        """Adiciona mensagem ao estado da conversa."""
        self.conversation_state["messages"].append(message)
    
    def get_response(self, user_input):
        """Processa entrada do usuário e retorna resposta."""
        # Adiciona mensagem do usuário
        self.add_message(HumanMessage(content=user_input))
        
        # Processa com o grafo
        response_text = ""
        for output in app.stream(self.conversation_state, stream_mode="values"):
            last_message = output["messages"][-1]
            if isinstance(last_message, AIMessage) and last_message.content:
                response_text += last_message.content
        
        # Atualiza o estado da conversa com todas as mensagens do output
        self.conversation_state = output
        
        return response_text
    
    def reset_conversation(self):
        """Reseta a conversa."""
        self.conversation_state = {"messages": []}

# Instância do gerenciador de conversa
conversation_manager = ConversationManager()

# 7. Função principal melhorada
def main():
    # print("🤖 Bot de Pagamentos v3.0 - Com Memória e Monitoramento!")
    # print("=" * 60)
    # print("📱 Novo! Agora eu lembro do que você disse na conversa!")
    # print("🔔 Novo! Monitoramento automático de pagamentos!")
    # print("=" * 60)
    # print("Exemplos:")
    # print("  'Curso de Python' → 'R$ 150' (eu lembrarei do nome!)")
    # print("  'Verificar cliente customer_abc123'")
    # print("  'resetar' para limpar a conversa")
    # print("=" * 60)
    
    print("🤖 Olá! Sou um bot de pagamentos. Como posso ajudar?")
    print("Exemplo: 'Gostaria de criar uma cobrança para um ebook de R$ 29,90'")
    
    # Inicia o monitoramento de pagamentos
    payment_monitor.start_monitoring()
    
    while True:
        try:
            user_input = input("\nVocê: ").strip()
            
            if user_input.lower() in ["sair", "exit", "quit"]:
                print("👋 Até logo!")
                payment_monitor.stop_monitoring()
                break
            
            if user_input.lower() in ["resetar", "reset", "limpar"]:
                conversation_manager.reset_conversation()
                print("🔄 Conversa resetada! Posso ajudar com um novo pagamento?")
                continue
            
            if not user_input:
                continue
            
            print("🤖 Bot:", end=" ", flush=True)
            response = conversation_manager.get_response(user_input)
            print(response)
            
        except KeyboardInterrupt:
            print("\n👋 Bot interrompido. Até logo!")
            payment_monitor.stop_monitoring()
            break
        except Exception as e:
            print(f"\n❌ Erro: {e}")
            print("🔄 Tente novamente ou digite 'resetar' para limpar a conversa.")

# 8. Iniciar o sistema
if __name__ == '__main__':
    main()