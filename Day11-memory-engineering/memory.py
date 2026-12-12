from openai import OpenAI
from dotenv import load_dotenv
from datetime import date
import json
import math
import os

# Load configuration
load_dotenv()

# Create AI client (this talks to Ollama)
client = OpenAI(
    base_url=os.getenv("BASE_URL"),
    api_key=os.getenv("API_KEY")
)

# Model that turns text into numbers
EMBED_MODEL = os.getenv("EMBED_MODEL", "nomic-embed-text")

# The memory file is stored next to this script
MEMORY_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "memory.json")

# A memory must score at least this to be recalled. Check the printed scores and tune it.
MIN_SCORE = 0.7

# Facts that contain these words are never saved
SENSITIVE_WORDS = ("password", "token", "secret", "api_key", "apikey", "private key")


def load_memories():
    """Read all memories from the file. Return an empty list if there is no file yet."""

    if not os.path.exists(MEMORY_FILE):
        return []

    with open(MEMORY_FILE, "r", encoding="utf-8") as file:
        return json.load(file)


def save_memories(memories):
    """Write all memories to the file."""

    with open(MEMORY_FILE, "w", encoding="utf-8") as file:
        json.dump(memories, file)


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


def remember(text):
    """SAVE one fact. Return a short status text."""

    lowered = text.lower()

    for word in SENSITIVE_WORDS:
        if word in lowered:
            return "not saved (it looks sensitive)"

    memories = load_memories()

    memories.append(
        {
            "text": text,
            "date": str(date.today()),
            "embedding": create_embedding(text)
        }
    )

    save_memories(memories)

    return f"saved ({len(memories)} memories stored)"


def recall(question, top_k=3):
    """FIND the saved facts most relevant to the question."""

    memories = load_memories()

    if not memories:
        return []

    question_embedding = create_embedding(question)

    scored = []

    for memory in memories:
        score = cosine_similarity(question_embedding, memory["embedding"])
        scored.append((score, memory))

    scored.sort(key=lambda pair: pair[0], reverse=True)

    print("\nMemory search scores:")

    for score, memory in scored[:top_k]:
        print(f"  {score:.2f}  {memory['text'][:70]}")

    return [memory for score, memory in scored[:top_k] if score >= MIN_SCORE]


def forget_all():
    """Delete every memory. Return how many were deleted."""

    count = len(load_memories())

    save_memories([])

    return count
