# app/services/agent.py
from langchain.embeddings import DashScopeEmbeddings
from langchain.vectorstores import Chroma
from langchain.memory import ConversationBufferMemory, ConversationEntityMemory, VectorStoreRetrieverMemory
from langchain.agents import initialize_agent, AgentType
from langchain.agents.structured_chat.output_parser import StructuredChatOutputParserWithRetries

from backend.app.llms.dashscope_llm import DashScopeLLM
from backend.app.tools.tools_factory import build_tools
from backend.app.config import settings

import logging
logger = logging.getLogger(__name__)

# 初始化 embeddings：优先 DashScope，失败就禁用长期记忆
embeddings = None
try:
    from langchain_community.embeddings import DashScopeEmbeddings
    from backend.app.config import settings  # 你自己的 settings
    if settings.DASHSCOPE_API_KEY:
        embeddings = DashScopeEmbeddings(dashscope_api_key=settings.DASHSCOPE_API_KEY)
    else:
        logger.warning("DASHSCOPE_API_KEY 未配置，禁用长期记忆。")
except Exception as e:
    logger.warning("DashScopeEmbeddings 初始化失败：%s，禁用长期记忆。", e)

# 只有有 embeddings 才建 vectorstore
vectorstore = None
if embeddings:
    from langchain_community.vectorstores import Chroma
    vectorstore = Chroma(persist_directory=str(settings.VECTOR_STORE_DIR), embedding_function=embeddings)
else:
    logger.warning("无 embeddings，跳过 Chroma 初始化。")

def write_to_long_term_memory(session_id: str, question: str, answer: str) -> None:
    if not vectorstore:
        return
    try:
        vectorstore.add_texts(
            [f"Q: {question}\nA: {answer}"],
            metadatas=[{settings.MEMORY_SESSION_META_KEY: session_id}],
        )
    except Exception as e:
        # 只打日志，不抛异常
        logger.warning("write_to_long_term_memory failed: %s", e)

llm = DashScopeLLM(dashscope_api_key=settings.DASHSCOPE_API_KEY)

tools = build_tools()

def build_agent(session_id: str):
    short_mem  = ConversationBufferMemory(memory_key="chat_history", return_messages=True)
    entity_mem = ConversationEntityMemory(llm=llm, memory_key="entities")
    long_mem   = VectorStoreRetrieverMemory(
        retriever=vectorstore.as_retriever(
            search_kwargs={"k": settings.RETRIEVAL_K, "filter": {settings.MEMORY_SESSION_META_KEY: session_id}}
        )
    )
    agent = initialize_agent(
        llm=llm, tools=tools, agent=AgentType.STRUCTURED_CHAT_ZERO_SHOT_REACT_DESCRIPTION,
        memory=short_mem, additional_memories=[entity_mem, long_mem],
        output_parser=StructuredChatOutputParserWithRetries(),
        max_iterations=3, early_stopping_method="generate", verbose=True, return_source_documents=False,
    )
    return agent, short_mem, entity_mem, long_mem

