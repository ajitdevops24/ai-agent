from tools import load_index, create_embedding, search

# Each test: a question, and a word that must appear in the right chunk
TESTS = [
    ("What does exit code 137 mean?", "SIGKILL"),
    ("How do I roll back a bad deployment?", "undo"),
    ("Why is my pod stuck in Pending?", "scheduler"),
    ("The registry says unauthorized when pushing the image", "credentials"),
    ("I get 502 Bad Gateway from the proxy", "balancer"),
    ("The server disk is almost full", "rotation"),
    ("A pod is running but receives no traffic", "readiness"),
    ("Latency increased, what should I check?", "queries"),
    ("What does initialDelaySeconds do?", "initialDelaySeconds"),
    ("What is HTTP 429?", "retry"),
    ("My application keeps rebooting over and over", "CrashLoopBackOff"),
    ("Which command increases the number of replicas?", "scale"),
]

# The search settings to compare: (name, keyword weight)
MODES = [
    ("meaning only", 0.0),
    ("keywords 0.1", 0.1),
    ("keywords 0.2", 0.2),
    ("keywords 0.3", 0.3),
]

chunks = load_index()

print(f"Testing {len(TESTS)} questions against {len(chunks)} chunks.")
print("Rank = position of the first chunk that contains the expected word (1 is best).\n")

ranks = {name: [] for name, weight in MODES}

for question, word in TESTS:

    # One embedding per question, reused for every mode
    embedding = create_embedding(question)

    print(question)

    for name, weight in MODES:

        # Rank ALL chunks, then look for the right one
        results = search(question, embedding, chunks, top_k=len(chunks), keyword_weight=weight)

        rank = len(chunks) + 1    # means: not found at all

        for position, result in enumerate(results, start=1):
            if word.lower() in result["text"].lower():
                rank = position
                break

        ranks[name].append(rank)

        print(f"   {name:20} rank {rank}")

print("\nResult")
print("------")

for name, weight in MODES:

    all_ranks = ranks[name]
    first = sum(1 for rank in all_ranks if rank == 1)
    top3 = sum(1 for rank in all_ranks if rank <= 3)
    average = sum(all_ranks) / len(all_ranks)

    print(f"{name:20} first place {first} of {len(TESTS)}, top 3: {top3} of {len(TESTS)}, average rank {average:.2f}")
