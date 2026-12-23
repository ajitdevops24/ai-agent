"""Shared pieces: model, runbook retriever, and the search_runbook tool."""
import os
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from langchain_core.documents import Document
from langchain_core.tools import tool
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_ollama import ChatOllama, OllamaEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

load_dotenv()
HERE = Path(__file__).parent
OLLAMA_URL = os.getenv("BASE_URL", "http://localhost:11434/v1").removesuffix("/v1")

# reasoning=False switches off qwen3 "thinking" -> much faster answers
model = ChatOllama(model=os.getenv("MODEL", "qwen3:4b"), base_url=OLLAMA_URL,
                   temperature=0, reasoning=False, num_predict=1024)

# Load runbooks -> split -> embed -> in-memory vector store (no FAISS needed)
docs = [Document(page_content=p.read_text(), metadata={"source": p.name})
        for p in sorted((HERE / "knowledge").glob("*.txt"))]
chunks = RecursiveCharacterTextSplitter(chunk_size=600, chunk_overlap=100).split_documents(docs)
embeddings = OllamaEmbeddings(model=os.getenv("EMBED_MODEL", "nomic-embed-text"),
                              base_url=OLLAMA_URL)
store = InMemoryVectorStore.from_documents(chunks, embeddings)
retriever = store.as_retriever(search_kwargs={"k": 3})


def format_docs(found) -> str:
    return "\n\n".join(f"[{d.metadata['source']}] {d.page_content}" for d in found)


@tool
def search_runbook(topic: Literal["docker", "kubernetes", "linux"], question: str) -> str:
    """Search ONE runbook (topic = docker, kubernetes or linux) for troubleshooting steps."""
    found = store.similarity_search(
        question, k=3, filter=lambda d: topic in d.metadata["source"].lower())
    return format_docs(found)
