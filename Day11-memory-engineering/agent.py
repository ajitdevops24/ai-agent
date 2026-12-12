from openai import OpenAI
from dotenv import load_dotenv
from memory import remember, recall, load_memories, forget_all
import os

# Load configuration
load_dotenv()

# Create AI client (this talks to Ollama)
client = OpenAI(
    base_url=os.getenv("BASE_URL"),
    api_key=os.getenv("API_KEY")
)


def ask_ai(question, memories):
    """Answer the question briefly, using the recalled memories as hints."""

    prompt = f"Answer in at most 2 short sentences.\n\nQuestion: {question}"

    if memories:
        notes = "\n".join(f"- (saved on {m['date']}) {m['text']}" for m in memories)

        prompt = f"""Answer the question below in at most 2 short sentences, in your own words.

Question: {question}

Background notes saved earlier (they may be outdated, so treat them as hints):
{notes}

Use the notes only if they help answer the question. Do not repeat the notes word for word.
If you use a note, say it comes from a note saved on that date."""

    response = client.chat.completions.create(
        model=os.getenv("MODEL"),
        messages=[{"role": "user", "content": prompt + "\n/no_think"}],
        temperature=0
    )

    return response.choices[0].message.content.split("</think>")[-1].strip()


print("=" * 40)
print("      My DevOps Assistant with Memory")
print("=" * 40)
print("\nCommands:")
print("  remember <fact>   save a fact")
print("  memories          show saved facts")
print("  forget            delete all saved facts")
print("  quit")
print("Anything else is a question.")

while True:

    user_input = input("\nYou : ").strip()

    if user_input == "":
        continue

    if user_input.lower() == "quit":
        print("\nAI  : Goodbye! Have a great day.")
        break

    try:
        # Command: remember <fact>
        if user_input.lower().startswith("remember "):
            print("\nMemory:", remember(user_input[9:].strip()))
            continue

        # Command: memories
        if user_input.lower() == "memories":
            saved = load_memories()

            if not saved:
                print("\nNo memories saved yet.")

            for number, memory in enumerate(saved, start=1):
                print(f"  {number}. ({memory['date']}) {memory['text']}")

            continue

        # Command: forget
        if user_input.lower() == "forget":
            print(f"\nDeleted {forget_all()} memories.")
            continue

        # Anything else is a question: RECALL, then ANSWER
        memories = recall(user_input)

        print("\nRecalled from memory:")

        if memories:
            for memory in memories:
                print(f"  ({memory['date']}) {memory['text']}")
        else:
            print("  nothing relevant")

        print("\nAI :", ask_ai(user_input, memories))

    except Exception as error:
        print("\nSomething went wrong:", error)
