# Day 12: Advanced RAG (Chunking, Hybrid Search and Testing the Search)

## Goal
Improve the Day 6 RAG system. Documents are cut into small chunks, the search combines meaning and keywords, and a small test measures how well the search finds the right chunk. The use case is a DevOps runbook assistant: ask about an error, and it finds the right section.

## What I built
| File | Responsibility |
|------|----------------|
| `tools.py` | Reads the documents, cuts them into chunks, makes and saves the embeddings, scores chunks by meaning and by keywords, builds the prompt and calls the model |
| `rag.py` | The chat loop: questions, `search <question>` (chunks only, fast), `rebuild` and `quit` |
| `evaluate.py` | A retrieval test: 12 questions, and the rank of the right chunk for several keyword weights |
| `knowledge/` | Three fictional DevOps runbooks: Kubernetes troubleshooting, CI/CD and deployment, monitoring and alerts |

The saved index (`index.json`) is generated from the documents and is ignored by Git.

**Left out on purpose:** a vector database (ChromaDB) and an LLM reranker. For 11 chunks, a JSON file is enough, and the reranker needs one model call per candidate, which is too slow on a CPU. The test shows whether a reranker would be needed.

## Tech used
Python, Ollama (a Qwen3 chat model set in `.env`, and `nomic-embed-text` for embeddings), `openai` library, `python-dotenv`, VS Code on WSL (Ubuntu)

## How to run
```bash
# from the repo root
source .venv/bin/activate
ollama pull nomic-embed-text
cd Day12-advanced-rag
cp ../.env.example .env   # first time only, then set MODEL in .env
python3 rag.py            # the first start builds the index
python3 evaluate.py       # the retrieval test
```
Make sure Ollama is running. Type `quit` to exit.

Try:
- `What does exit code 137 mean?`
- `A pod is running but receives no traffic`
- `How do I roll back a bad deployment?`
- `search why is my pod stuck in Pending` (prints the best chunks only, with no AI answer)
- `rebuild` after you change a document

## How it works

```mermaid
flowchart TD
    subgraph Build["Build the index (once)"]
        A["knowledge/*.txt"] --> B["create_chunks()<br/>100 words, 20 shared"]
        B --> C["create_embedding()<br/>one vector per chunk"]
        C --> D[("index.json")]
    end

    subgraph Ask["Ask a question"]
        Q["Question"] --> E["create_embedding()"]
        E --> F["search(): score every chunk<br/>0.9 x meaning + 0.1 x keywords"]
        D --> F
        F --> G["Keep the best 3 chunks"]
        G --> H["make_prompt()<br/>3 chunks + question"]
        H --> I["ask_ai()"]
        I --> J["Answer, and the sources printed by the code"]
    end

    subgraph Test["Test the search"]
        T["evaluate.py<br/>12 questions"] --> F
        T --> R["Rank of the right chunk<br/>for each keyword weight"]
    end
```

1. **Chunk:** each document is cut into pieces of 100 words. Neighbouring chunks share 20 words, so an answer is not cut in half at a boundary.
2. **Embed and save:** every chunk gets its own embedding, and the list is saved in `index.json`. It is built once and rebuilt only with `rebuild`.
3. **Search:** the question is embedded and every chunk gets a score: meaning (cosine similarity) mixed with a keyword score (the share of the question's words found in the chunk).
4. **Answer:** the best 3 chunks and the question go into one prompt, and the program prints which chunks were used.
5. **Test:** `evaluate.py` measures where the right chunk ranks for each setting.

## What changed from Day 6
| | Day 6 | Day 12 |
|--|-------|--------|
| Unit searched | A whole document | A chunk of about 100 words |
| Search | Meaning only | Meaning + keywords |
| Result | One document | The best 3 chunks, from any document |
| Index | Rebuilt at every start | Built once and saved |
| Quality check | By eye | A test with 12 questions |

## Key concepts
| Term | Meaning in this project |
|------|--------------------------|
| Chunk | A small piece of a document, with its own embedding |
| Overlap | Words shared by neighbouring chunks, so an answer is not cut in half |
| Hybrid search | Meaning and keyword scores combined with weights |
| Keyword weight | How much the keywords count (0 = meaning only) |
| Rank | The position of the right chunk in the results (1 is best) |
| Index | The saved chunks and their embeddings (`index.json`) |
| Stale index | An index that no longer matches the documents, fixed with `rebuild` |

## Output

**1. Questions with answers, and the `search` command.** Exit code 137 found the right chunk (score 0.75) and the answer mentions SIGKILL and OOMKilled. For "A pod is running but receives no traffic", another chunk had a higher *meaning* score (0.65 against 0.59), but the right chunk matched every important word (keywords 1.00), and that lifted it to first place. The `search` command prints the chunks only, with no AI answer.

![questions and answers](./screenshots/01-questions-and-answers.png)

**2. My first test was too easy.** All 8 questions scored HIT in both modes (8 of 8), so it could not show any difference between the settings. The test only checked whether the right chunk was in the top 3 of just 11 chunks.

![first test](./screenshots/02-first-test-too-easy.png)

**3. A harder test: the rank of the right chunk.** With 12 questions, the modes were close, but two questions differed. "A pod is running but receives no traffic" went from rank 3 (meaning only) to rank 1 (with keywords). "My application keeps rebooting over and over" went from rank 1 to rank 4.

![rank test](./screenshots/03-rank-test.png)

**4. Why keywords hurt one question.** For "My application keeps rebooting over and over", all three top chunks had keywords 0.25 (one of four words matched, probably the generic word "application"), and the scores were bunched together (0.48, 0.47, 0.45). The runbook says "restarted" and not "rebooting", so the right chunk had no keyword match. (The keyword weight was 0.3 at that time.)

![rebooting search](./screenshots/04-rebooting-search.png)

**5. Choosing the keyword weight from data.** I compared four weights. Only the top 3 chunks reach the model, and weights 0.2 and 0.3 lost one right chunk from the top 3. I chose 0.1.

| Setting | First place | Top 3 | Average rank |
|---------|-------------|-------|--------------|
| meaning only | 11 of 12 | 12 of 12 | 1.17 |
| keywords 0.1 | 11 of 12 | 12 of 12 | 1.17 |
| keywords 0.2 | 11 of 12 | 11 of 12 | 1.25 |
| keywords 0.3 | 11 of 12 | 11 of 12 | 1.25 |

![weight comparison](./screenshots/05-weight-comparison.png)

**6. The test caught a silent bug.** I removed `reverse=True` from the sort in `search` on purpose. There was no error, but first place fell to 0 of 12 and the average rank rose to about 10 (with 11 chunks). The test found it without anyone reading an answer.

![sort bug caught](./screenshots/06-sort-bug-caught.png)

## What I changed and tried
- Replaced the first test (8 questions, "is the right chunk in the top 3?") with a rank-based test of 12 questions that compares several keyword weights
- Compared keyword weights 0, 0.1, 0.2 and 0.3, and set `KEYWORD_WEIGHT` to 0.1
- Printed the average rank with two decimals, because one decimal showed 1.2 for two settings that were really 1.17 and 1.25

## Debugging notes
- Breaking the sort order on purpose (drill) showed that a test can catch a bug that gives no error message
- To inspect a search in VS Code, set a breakpoint on the `return` line inside `search` (not on a `def` line) and type `[(round(r["score"], 2), r["source"], r["chunk_id"]) for r in results]` in the Debug Console
- The `search <question>` command shows the best chunks and their scores without calling the chat model, which is the fastest way to check retrieval on a CPU

## What I learned
- Small chunks give sharper scores than whole documents, and they let the answer come from the right section
- Meaning search handles paraphrases, and keyword search handles exact words and codes. Combining them is not automatically better: it helped one question and hurt another
- Only the top 3 chunks reach the model, so the first rule is that the right chunk stays in the top 3
- A test that always passes (8 of 8) shows nothing. A good test has questions that can fail and measures a rank, not only a pass or fail
- Choose settings from numbers on a test, not from a guess. 12 questions is small, so I can say that 0.2 and 0.3 were worse, but not that 0.1 is better than meaning only
- When the scores of the top chunks are close together, the search is guessing
- An index is like a build artifact: it must be rebuilt when the documents change

## Limitations (honest notes)
- The test has only 12 questions, written by me together with the runbooks, so it is easier than real questions
- A test word that appears in more than one chunk makes the test more lenient
- Chunks are cut by word count, which can cut a sentence. Cutting at section headings would suit runbooks better
- The keyword score is crude: it matches exact words only ("rebooting" does not match "restarted"), and a common word counts as much as a rare one. A method such as BM25 weights rare words more
- I did not tune the chunk size (100 words, 20 shared words)
- The model can add details that are not in the chunks, so answers must be checked against the printed sources
- A JSON index is fine for dozens of chunks, not for thousands, where a vector database makes sense
- There is no reranker. I would add one only if the test showed the right chunk is found but ranked too low

## Problems I solved
- **The first test could not tell the settings apart.** It scored 8 of 8 in both modes. I replaced it with a rank-based test of 12 questions, including exact identifiers and paraphrases.
- **Keyword search made one question worse.** The `search` output showed why: only a generic word matched, and the scores were bunched together. I picked the keyword weight with a four-way comparison.
- **A rounding problem hid a difference.** Two settings both printed "average rank 1.2". Printing two decimals showed 1.17 and 1.25.

## Next
Day 13: MCP in depth, with more advanced tool patterns for the agent.
