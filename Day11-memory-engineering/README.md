# Day 11: Memory Engineering (Saving and Recalling Facts)

## Goal
Give an assistant a long-term memory. An LLM forgets everything between runs, so the program saves useful facts in a file and puts the relevant ones back into the prompt when they are needed. For DevOps, this is incident memory: past root causes and facts about the environment.

## What I built
| File | Responsibility |
|------|----------------|
| `memory.py` | `remember()` saves a fact with its embedding, `recall()` finds the most relevant facts, `forget_all()` deletes everything, plus the embedding and similarity functions |
| `agent.py` | The chat loop with the commands `remember <fact>`, `memories`, `forget`, `quit`. Any other input is a question |

The memories are stored in `memory.json`, which is ignored by Git because it is local data.

## Tech used
Python, Ollama (a Qwen3 chat model set in `.env`, and `nomic-embed-text` for embeddings), `openai` library, `python-dotenv`, VS Code on WSL (Ubuntu)

## How to run
```bash
# from the repo root
source .venv/bin/activate
ollama pull nomic-embed-text
cd Day11-memory-engineering
cp ../.env.example .env   # first time only, then set MODEL in .env
python3 agent.py
```
Make sure Ollama is running. Type `quit` to exit.

Try:
- `remember The orders API slowness last time was caused by an exhausted database connection pool (20 of 20 connections in use).`
- `Why was the orders API slow last time?`
- `What is the capital of France?` (nothing should be recalled)
- `memories` to list the saved facts, and `forget` to delete them

## How it works

```mermaid
flowchart TD
    subgraph Save["Saving a fact"]
        A["remember fact"] --> B{"Sensitive word in it?"}
        B -- "Yes" --> C["Not saved"]
        B -- "No" --> D["Create embedding<br/>text to vector"]
        D --> E[("memory.json<br/>text, date, vector")]
    end

    subgraph Ask["Asking a question"]
        Q["Question"] --> R["Create question embedding"]
        R --> S["Compare with every saved vector<br/>cosine_similarity()"]
        E --> S
        S --> T{"Score at least MIN_SCORE?"}
        T -- "No" --> U["No memory is used"]
        T -- "Yes" --> V["Add the notes to the prompt"]
        U --> W["Ask the AI model"]
        V --> W
        W --> X["Short answer"]
    end
```

1. **Save:** `remember` refuses facts with words like "password" or "token", then stores the text, today's date and its embedding in `memory.json`. The embedding is made once, when saving.
2. **Ask:** the question is turned into an embedding in the same way and compared with every saved fact.
3. **Recall:** facts scoring at least `MIN_SCORE` are kept (at most 3). The top scores are printed so I can see what the search does.
4. **Answer:** the kept facts are added to the prompt as background notes with the date they were saved, and the model gives a short answer in its own words.

## Key concepts
| Term | Meaning in this project |
|------|--------------------------|
| Short-term memory | Variables that exist only while the program runs |
| Long-term memory | Facts saved in `memory.json` that survive a restart |
| Embedding | A list of numbers that captures the meaning of a text |
| Recall | Finding the saved facts most similar to the question |
| `MIN_SCORE` | The lowest similarity a fact needs to be used |
| Hint | A saved fact may be outdated, so it is used as a hint and not as the truth |

This is the Day 06 idea (embeddings, similarity, put the best text into the prompt), applied to facts the assistant has saved.

## Output

**1. Saving three facts, then asking questions.** The right fact scored 0.83 to 0.87. The unrelated question ("capital of France") scored only 0.28 to 0.32, so nothing was recalled and the model answered normally.

![save and recall](./screenshots/01-save-and-recall.png)

**2. After quitting and starting again.** The same question is answered from the saved file, so the memory survived the restart. With a limit of 0.5, all three facts were recalled, although only one answers the question. The answer also says "the saved note dated 2026-12-12", which makes the day I saved the note look like the day of the incident.

![after restart](./screenshots/02-after-restart.png)

**3. After the fixes.** With the limit at 0.7, only the right fact is recalled, and the model answers in its own words.

![fixed answer](./screenshots/03-fixed-answer.png)

## What I changed and tried
- Raised `MIN_SCORE` from 0.5 to 0.7. The right fact scored 0.83 to 0.87, and the other facts about the same service scored 0.52 to 0.63, so 0.7 keeps only the right one
- Rewrote the prompt: the question comes first, the notes come under a plain heading, the model must answer in its own words and not repeat the notes, and the date is described as the day the note was **saved**

## Debugging notes
- Printing the search scores showed every problem on this page: a related fact at 0.47 being dropped, and unrelated facts scoring above 0.5
- To inspect the search in VS Code, set a breakpoint on the `return` line inside `recall` (not on a `def` line), and type `[(round(score, 2), m["text"][:40]) for score, m in scored]` in the Debug Console

## What I learned
- A model has no memory of its own. Memory means saving facts and putting the relevant ones back into the prompt
- A good memory is a short, clear fact with the details inside it (service, cause, date), not a whole conversation
- The score limit must come from real numbers. A related memory scored 0.47 in my first attempt and was dropped by a limit of 0.5
- Facts about the same topic score high even when they do not answer the question, so the limit needs tuning
- Prompt order and wording matter, especially for a small model: it copied the notes until I put the question first
- Saved facts can go stale or be wrong, so they are hints: show the date, verify with live checks, and let a person see and delete them
- Decide what is worth saving. Never save secrets, live numbers or raw logs

## Limitations (honest notes)
- The model can add details that are not in the saved fact. In screenshot 3 it added that the problem "limited the API's ability to retrieve orders efficiently", which the note does not say. Answers must be checked against the saved fact
- The model does not reliably say where its information came from. Printing the source and date from code would be more reliable (possible improvement)
- The same fact saved twice is stored twice (there is no duplicate check)
- Every question is compared with every memory. That is fine for hundreds of facts, but not for millions, where a vector database is needed
- There is no expiry, and `forget` deletes everything
- It answers only from what I saved, and it does not use tools or logs
- A small local model on a CPU is slow, so each answer takes a while

## Problems I solved
- **First version was too slow and too complex.** It combined a planner, an MCP server, log tools and an AI that proposed lessons, which made about six model calls per run on a CPU-only laptop. I rebuilt it as two files, with one model call and one small embedding call per question, and saved facts by hand.
- **A vague lesson was not recalled.** "The database connection pool is saturated." scored 0.47 against "The orders API is slow again", below my limit of 0.5. The fix is facts that name the service and the cause, and a limit chosen from the printed scores.
- **The word "None" leaked into an answer.** The prompt said "None" for "no earlier findings" and the model repeated it. The final version leaves the memory part out of the prompt when nothing is recalled.
- **Too many facts were recalled.** With a limit of 0.5, all three facts came back (screenshot 2). Setting it to 0.7, from the printed scores, kept only the right one (screenshot 3).
- **The model repeated the saved notes instead of answering.** The prompt put the notes before the question under a header that looked like an answer. I moved the question first and told the model to answer in its own words.
- **The date was misleading.** The note date was the day I saved it, not the incident date. The prompt now says "saved on", and the incident date goes inside the fact itself.

## Next
Day 12: advanced RAG, where search finds better pieces of larger documents.
