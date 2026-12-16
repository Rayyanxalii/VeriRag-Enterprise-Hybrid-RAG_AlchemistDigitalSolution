# VeriRag

VeriRag answers questions about company documents and proves every statement with a link to the passage it comes from. If the documents do not contain the answer, it says so instead of guessing.

- **Live app:** _added after deployment_
- **How the code works and why:** [explain.md](explain.md)

## What it does

- Reads PDF, DOCX, Markdown and TXT files up to 20 MB, and keeps headings, tables and page numbers.
- Finds passages by exact words (BM25) and by meaning (vectors), then reranks them with a cross-encoder.
- Links every statement to its source, for example `[IT Security Policy, Page 3]`.
- Refuses to answer when the evidence is too weak, and removes statements that the sources do not prove.
- Defends against prompt injection in documents and questions.
- Records every question with its outcome, sources, response times and token usage.

## Architecture

```mermaid
flowchart TB
    UI["React frontend<br/>Ask, Documents, Activity"] --> API["FastAPI backend"]

    subgraph Ingestion
        P["Parse file"] --> S["Remove injected<br/>instructions"] --> C["Chunk by structure"] --> E["Embed<br/>bge-small, ONNX"]
    end

    subgraph Answering
        Q["Injection check"] --> B["BM25 search"] & V["Vector search"]
        B & V --> R["RRF fusion"] --> X["Reranker<br/>MiniLM, ONNX"] --> G{"Relevant<br/>enough?"}
        G -- yes --> L["Groq writes claims<br/>with source ids"] --> F{"Claims<br/>proven?"}
        F -- yes --> A["Cited answer"]
        G -- no --> N["Insufficient information"]
        F -- none --> N
    end

    API --> P
    API --> Q
    E --> DB[("Supabase Postgres<br/>pgvector")]
    DB --> B & V
    A & N --> LOG[("Audit log")]
```

## How retrieval works

**Hybrid search.** BM25 compares words, so it finds exact codes such as `MW-4090` or `PRO-22`. Vector search compares meaning, so "paid holiday" finds "annual leave". Each is weak where the other is strong.

**Reciprocal Rank Fusion (RRF).** The two searches produce scores on different scales that cannot be added. RRF uses only the positions: each search adds `1 / (60 + rank)` to a passage. Passages that both searches rank well come out on top.

**Reranking.** A cross-encoder reads the question together with each of the 15 best passages and scores how well they fit. The best 5 go to the language model.

Every search can be limited to one department or one document.

## How hallucinations are prevented

| Step | Check | If it fails |
|---|---|---|
| 1 | Does the question try to manipulate the assistant? | The question is blocked |
| 2 | Is any passage relevant enough, by reranker score or by vector similarity? | Refusal, without asking the model |
| 3 | Does the model find the answer in the passages? | Refusal |
| 4 | Does each claim cite a passage that was really retrieved? | The claim is removed |
| 5 | Does every number in the claim appear in its cited passage? | The claim is removed |
| 6 | Does a second model confirm the claim against its cited passage? | The claim is removed |

If no claim is left, the answer is "Insufficient information in the provided documents."

These checks make unsupported statements unlikely, not impossible.

## Benchmark

`evaluate_rag.py` asks 27 questions about the sample documents. 20 can be answered, including some in casual wording. 7 are traps, such as a made-up error code, a missing type of leave and a prompt injection.

| Metric | Result | Meaning |
|---|---|---|
| Context Recall | 100.0% | Expected text snippets that were found by retrieval |
| Answer Faithfulness | 100.0% | Claims that the retrieved passages prove, according to the judge |
| Citation Accuracy | 100.0% | Citations that point to a passage which proves the claim |
| Abstention Accuracy | 100.0% | Questions correctly answered or correctly refused |

See the [full report](backend/evaluation/reports/benchmark.md) for every question. All 7 trap questions were refused.

An earlier run also scored 100% for faithfulness, although one answer was wrong: the app said that no doctor's note was mentioned, because the search had missed the table that requires one. Both the search and the prompts were corrected afterwards. The metrics check answers against the passages that were found, so they cannot notice what was not found.

Two things to know when reading the numbers: the judge is a different model from the two that write and verify answers, and the relevance limits were chosen with the help of these same questions. The test set is also small. Expect lower results on unfamiliar documents.

## Screenshots

**Cited answer with the evidence drawer**

![A cited answer next to the source passage](screenshots/cited-answer.png)

**Refusal when the documents do not contain the answer, and a blocked injection attempt**

![Refused and blocked questions](screenshots/refusal.png)

**Document library**

![Documents page](screenshots/documents.png)

## Run it locally

You need Python 3.13, Node.js 22 or newer, a [Supabase](https://supabase.com) project and a [Groq](https://console.groq.com/keys) API key. Both have free plans.

### 1. Backend

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate          # macOS and Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
copy .env.example .env          # macOS and Linux: cp .env.example .env
```

Fill in `.env`. For `DATABASE_URL`, open your Supabase project, click **Connect** and copy the **Session pooler** address. Then run:

```bash
python -m scripts.download_models   # about 60 MB, once
python -m scripts.seed_samples      # indexes the sample documents
uvicorn app.main:app --reload
```

The database tables are created automatically. The API documentation is at http://localhost:8000/docs.

### 2. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173.

### 3. Tests and benchmark

```bash
cd backend
pytest                              # needs no API key and no database
python evaluate_rag.py --retrieval-only
python evaluate_rag.py              # full benchmark, waits for Groq's rate limits
```

## Deploy on Render

1. Push the repository to GitHub.
2. In Render, choose **New > Blueprint** and select the repository. [render.yaml](render.yaml) describes both services.
3. Enter `DATABASE_URL`, `GROQ_API_KEY` and `ADMIN_PASSWORD`. Without `ADMIN_PASSWORD`, every visitor can upload and delete documents.
4. Enter the two addresses. They are normally `https://verirag-api.onrender.com` for `VITE_API_URL` and `https://verirag-web.onrender.com` for `CORS_ORIGINS`.
5. After the first deployment, compare them with the real addresses. Render adds a suffix if a name is taken. If they differ, correct both values and redeploy both services.
6. Run `python -m scripts.seed_samples` on your computer with the same `DATABASE_URL`. Free Render servers have no shell.

A free server sleeps after 15 minutes without visitors. The next visit takes about a minute.

## Project structure

```
backend/
  app/             API, ingestion, retrieval, guardrails, answering, storage
  evaluation/      test questions, metrics, judge, reports
  scripts/         model download and sample indexing
  tests/
  evaluate_rag.py
frontend/
  src/             api, hooks, features (ask, documents, activity), components, styles
sample_docs/       five fictional company policies in four formats
screenshots/       images for this README
render.yaml        deployment
explain.md         design decisions and code guide
```
