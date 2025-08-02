import os
import operator
from typing import TypedDict, Annotated, List

from dotenv import load_dotenv
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, ToolMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolExecutor

# Importa a ferramenta que criamos
from stripe_tool import create_stripe_payment_link

# Carrega as variáveis de ambiente
load_dotenv()

# 1. Definir o Estado do Agente (Agent State)
# O estado é um dicionário que será passado entre os nós do nosso grafo.
# Ele precisa conter, no mínimo, a lista de mensagens da conversa.
class AgentState(TypedDict):
    messages: Annotated[List[BaseMessage], operator.add]

# 2. Configurar Ferramentas e Modelo
# O ToolExecutor é uma classe que executa as ferramentas que definimos
tool_executor = ToolExecutor([create_stripe_payment_link])

# Usaremos o gpt-4o, que é excelente para chamar ferramentas
model = ChatOpenAI(temperature=0, streaming=True, model="gpt-4o")

# Associamos nossas ferramentas ao modelo.
# O modelo usará as descrições das ferramentas para decidir quando chamá-las.
model_with_tools = model.bind_tools([create_stripe_payment_link])

# 3. Definir os Nós do Grafo

# Nó 1: "agent" - Chama o LLM para decidir o que fazer
def call_model(state: AgentState):
    """Chama o modelo de linguagem para obter a próxima ação."""
    print("---CHAMANDO O MODELO---")
    response = model_with_tools.invoke(state["messages"])
    # O estado é atualizado adicionando a resposta do modelo à lista de mensagens
    return {"messages": [response]}

# Nó 2: "action" - Executa a ferramenta que o LLM escolheu
def call_tool(state: AgentState):
    """Executa a ferramenta chamada pelo modelo."""
    print("---EXECUTANDO A FERRAMENTA---")
    # A última mensagem é a chamada da ferramenta pelo AI
    last_message = state["messages"][-1]
    
    # Executa a(s) ferramenta(s)
    tool_call = last_message.tool_calls[0]
    tool_output = tool_executor.invoke(tool_call)

    # Retorna o resultado da ferramenta como uma ToolMessage
    return {"messages": [ToolMessage(content=str(tool_output), tool_call_id=tool_call['id'])]}

# 4. Definir as Arestas Condicionais (a lógica do grafo)
def should_continue(state: AgentState):
    """Decide para qual nó ir a seguir."""
    last_message = state["messages"][-1]
    # Se a última mensagem do AI tiver uma chamada de ferramenta, vá para o nó de ação.
    if last_message.tool_calls:
        return "action"
    # Caso contrário, a conversa terminou por agora.
    return END

# 5. Construir o Grafo
workflow = StateGraph(AgentState)

# Adiciona os nós ao grafo
workflow.add_node("agent", call_model)
workflow.add_node("action", call_tool)

# Define o ponto de partida do grafo
workflow.set_entry_point("agent")

# Adiciona as arestas condicionais
workflow.add_conditional_edges(
    "agent",
    should_continue,
    {
        "action": "action",
        "__end__": END,
    },
)

# A aresta do nó de ação sempre volta para o agente para processar o resultado
workflow.add_edge("action", "agent")

# Compila o grafo em um objeto executável
app = workflow.compile()


# 6. Iniciar a Conversa
if __name__ == '__main__':
    print("🤖 Olá! Sou um bot de pagamentos. Como posso ajudar?")
    print("Exemplo: 'Gostaria de criar uma cobrança para um ebook de R$ 29,90'")
    
    # Mantém a conversa em um loop
    while True:
        user_input = input("Você: ")
        if user_input.lower() in ["sair", "exit"]:
            print("Até logo!")
            break
        
        # Invoca o grafo com a entrada do usuário
        inputs = {"messages": [HumanMessage(content=user_input)]}
        # O método stream mostra o passo a passo da execução do grafo
        for output in app.stream(inputs, stream_mode="values"):
            # A chave "messages" contém a resposta do agente
            last_message = output["messages"][-1]
            if isinstance(last_message, AIMessage) and last_message.content:
                print(f"🤖 Bot: {last_message.content}")