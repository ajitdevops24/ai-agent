from tools import (
    load_index,
    build_index,
    create_embedding,
    search,
    make_prompt,
    ask_ai
)

print("=" * 40)
print("      My DevOps Runbook Assistant")
print("=" * 40)

# Load the saved index (it is built the first time)
try:
    chunks = load_index()
except Exception as error:
    print("Could not load the knowledge base:", error)
    exit()

sources = {chunk["source"] for chunk in chunks}

print(f"\nReady. {len(chunks)} chunks from {len(sources)} documents.")
print("\nCommands:")
print("  search <question>   show the best chunks only (fast, no AI answer)")
print("  rebuild             rebuild the index after you change a document")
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
        # Command: rebuild
        if user_input.lower() == "rebuild":
            chunks = build_index()
            print(f"\nRebuilt. {len(chunks)} chunks.")
            continue

        # Command: search <question> shows the chunks only
        only_search = user_input.lower().startswith("search ")
        question = user_input[7:].strip() if only_search else user_input

        # Find the best chunks
        question_embedding = create_embedding(question)
        results = search(question, question_embedding, chunks)

        print("\nBest chunks:")

        for result in results:
            print(
                f"  {result['score']:.2f}  {result['source']} (chunk {result['chunk_id']})"
                f"   meaning {result['meaning']:.2f}, keywords {result['keywords']:.2f}"
            )

        if only_search:
            continue

        # Answer from those chunks only
        print("\nAI :", ask_ai(make_prompt(question, results)))

    except Exception as error:
        print("\nSomething went wrong:", error)
