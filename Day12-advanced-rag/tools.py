from openai import OpenAI
from dotenv import load_dotenv
from pathlib import Path
import json
import math
import os
import re

# Load configuration
load_dotenv()

# Create AI client (this talks to Ollama)
client = OpenAI(
    base_url=os.getenv("BASE_URL"),
    api_key=os.getenv("API_KEY")
)

# Model that turns text into numbers
EMBED_MODEL = os.getenv("EMBED_MODEL", "nomic-embed-text")

# The documents and the saved index live next to this script
FOLDER = os.path.dirname(os.path.abspath(__file__))
KNOWLEDGE_FOLDER = os.path.join(FOLDER, "knowledge")
INDEX_FILE = os.path.join(FOLDER, "index.json")

CHUNK_SIZE = 100        # words in one chunk
OVERLAP = 20            # words shared by two neighbouring chunks
KEYWORD_WEIGHT = 0.1    # 0 = meaning only, 1 = keywords only
TOP_K = 3               # how many chunks are sent to the model

# Common words that say nothing about the topic
STOP_WORDS = {
    "a", "an", "the", "is", "are", "was", "were", "do", "does", "i", "my",
    "to", "of", "in", "on", "for", "and", "or", "it", "what", "why", "how",
    "when", "with", "this", "that", "me", "can", "should", "get", "gets"
}


def load_documents():
    """Read every .txt file in the knowledge folder. Return {filename: text}."""

    documents = {}

    for file in sorted(Path(KNOWLEDGE_FOLDER).glob("*.txt")):
        documents[file.name] = file.read_text(encoding="utf-8")

    return documents


def create_chunks(text, source):
    """Cut a document into small overlapping pieces of CHUNK_SIZE words."""

    words = text.split()
    chunks = []
    start = 0
    chunk_id = 0

    while start < len(words):

        piece = " ".join(words[start:start + CHUNK_SIZE])
        chunks.append({"source": source, "chunk_id": chunk_id, "text": piece})
        chunk_id += 1

        # Stop when this chunk reached the end of the document
        if start + CHUNK_SIZE >= len(words):
            break

        # Move forward, but keep OVERLAP words from this chunk
        start += CHUNK_SIZE - OVERLAP

    return chunks


def create_embedding(text):
    """Turn text into a list of numbers that represents its meaning."""

    response = client.embeddings.create(model=EMBED_MODEL, input=text)

    return response.data[0].embedding


def cosine_similarity(vector1, vector2):
    """Compare two embeddings. Closer to 1 means more similar meaning."""

    dot = sum(a * b for a, b in zip(vector1, vector2))
    length1 = math.sqrt(sum(a * a for a in vector1))
    length2 = math.sqrt(sum(b * b for b in vector2))

    return dot / (length1 * length2)


def build_index():
    """Chunk the documents, embed every chunk and save everything in index.json."""

    chunks = []

    for source, text in load_documents().items():
        chunks.extend(create_chunks(text, source))

    if not chunks:
        raise ValueError("No .txt files found in the knowledge folder.")

    for number, chunk in enumerate(chunks, start=1):
        print(f"  embedding chunk {number} of {len(chunks)}")
        chunk["embedding"] = create_embedding(chunk["text"])

    with open(INDEX_FILE, "w", encoding="utf-8") as file:
        json.dump(chunks, file)

    return chunks


def load_index():
    """Load the saved index. If there is none yet, build it."""

    if not os.path.exists(INDEX_FILE):
        print("No saved index found. Building it now...")
        return build_index()

    with open(INDEX_FILE, "r", encoding="utf-8") as file:
        return json.load(file)


def get_words(text):
    """The set of lowercase words and numbers in a text, without stop words."""

    words = re.findall(r"[a-z0-9]+", text.lower())

    return {word for word in words if word not in STOP_WORDS}


def keyword_score(query, text):
    """Share of the query's words that also appear in the text (0 to 1)."""

    query_words = get_words(query)

    if not query_words:
        return 0.0

    return len(query_words & get_words(text)) / len(query_words)


def search(query, query_embedding, chunks, top_k=TOP_K, keyword_weight=KEYWORD_WEIGHT):
    """Score every chunk by meaning and by keywords. Return the best chunks first."""

    results = []

    for chunk in chunks:

        meaning = cosine_similarity(query_embedding, chunk["embedding"])
        keywords = keyword_score(query, chunk["text"])
        score = (1 - keyword_weight) * meaning + keyword_weight * keywords

        results.append(
            {
                "source": chunk["source"],
                "chunk_id": chunk["chunk_id"],
                "text": chunk["text"],
                "meaning": meaning,
                "keywords": keywords,
                "score": score
            }
        )

    results.sort(key=lambda item: item["score"], reverse=True)

    return results[:top_k]


def make_prompt(question, results):
    """Put the best chunks and the question into one prompt."""

    context = "\n\n".join(result["text"] for result in results)

    return f"""Answer the question using only the context below.
If the answer is not in the context, say: 'I couldn't find that in the runbooks.'
Answer in at most 3 short sentences.

Context:
{context}

Question: {question}"""


def ask_ai(prompt):
    """Send a prompt to the model and return its answer."""

    response = client.chat.completions.create(
        model=os.getenv("MODEL"),
        messages=[{"role": "user", "content": prompt + "\n/no_think"}],
        temperature=0
    )

    return response.choices[0].message.content.split("</think>")[-1].strip()
