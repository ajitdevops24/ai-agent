"""Plain RAG as an LCEL chain: retriever -> prompt -> model -> text. ONE model call."""
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnablePassthrough

from core import format_docs, model, retriever

prompt = ChatPromptTemplate.from_template(
    "/no_think You are a DevOps assistant. Answer ONLY from the runbook context. "
    "If the answer is not there, say you don't know. Reply with only the final answer in 1-3 short sentences or steps. Do not repeat the context or explain your reasoning.\n\n"
    "Context:\n{context}\n\nQuestion: {question}")

chain = ({"context": retriever | format_docs, "question": RunnablePassthrough()}
         | prompt | model | StrOutputParser()
         | (lambda s: s.split("</think>")[-1].strip()))   # drop leaked thinking

if __name__ == "__main__":
    print("Runbook chain ready. Ask a question, 'search <q>' to see raw chunks, 'quit' to exit.")
    while (q := input("\nYou: ").strip()) != "quit":
        if q.startswith("search "):          # retrieval only, no LLM call
            for d in retriever.invoke(q[7:]):
                print(f"- [{d.metadata['source']}] {d.page_content[:120]!r}")
        elif q:
            print("Bot:", chain.invoke(q))
