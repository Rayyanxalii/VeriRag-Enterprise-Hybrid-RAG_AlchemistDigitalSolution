# VeriRag explained

This file is for anyone who wants to understand or change the code. It explains what happens inside, why it was built this way, and what to be careful with. For setup and deployment, see [README.md](README.md).

Contents: [Idea](#1-the-idea) · [Terms](#2-terms) · [Tech stack](#3-tech-stack) · [Upload](#4-what-happens-when-a-document-is-uploaded) · [Question](#5-what-happens-when-a-question-is-asked) · [Code map](#6-code-map) · [Decisions](#7-decision-log) · [Do not touch](#8-what-to-be-careful-with) · [How to change things](#9-how-to-change-things) · [Limits](#10-known-limits)

## 1. The idea

A language model answers fluently even when it does not know the answer. For company policies that is dangerous: "30 days" instead of "14 days" looks just as convincing.

VeriRag therefore treats the model as an untrusted writer. It may only write statements about passages we give it, must name the passage for each statement, and everything it writes is checked before a user sees it. The starting point of every answer in the code is "Insufficient information". Only a verified claim can change that.

## 2. Terms

| Term | Meaning |
|---|---|
| RAG | Retrieval-Augmented Generation: first search the documents, then let a model answer from what was found |
| Chunk | A short piece of a document, up to 1,200 characters, that can be found and cited |
| Embedding | A list of 384 numbers that describes the meaning of a text. Similar texts have similar numbers |
| BM25 | Classic keyword search. Rare words count more than common ones |
| RRF | Reciprocal Rank Fusion: combines two result lists using only the positions |
| Cross-encoder, reranker | A small model that reads question and passage together and scores how well they fit |
| Claim | One statement of an answer, together with its sources |
| Abstain | Refuse to answer because the evidence is not good enough |
| Prompt injection | Text that tries to give the AI new orders, for example hidden inside a PDF |

## 3. Tech stack

### Backend (Python 3.13)

| Library | Used for | Why this one |
|---|---|---|
| fastapi, uvicorn | Web API and its server | Required by the task. Checks input and writes API documentation automatically |
| python-multipart | File uploads | FastAPI needs it for forms |
| pydantic, pydantic-settings | Data checking and settings from `.env` | Also used to check the output of the language model |
| psycopg, psycopg-pool | Connection to Supabase Postgres | Plain SQL, no extra layer to learn |
| pgvector | Sends vectors to Postgres | Official helper for the database extension |
| pdfplumber | PDF text, fonts and tables | Gives font sizes and table borders, which we need to recognise headings and tables |
| python-docx | Word files | Reads paragraphs and tables in their original order |
| rank-bm25 | Keyword search | Small and does exactly one thing |
| onnxruntime, tokenizers, huggingface-hub | Run and download the two local models | Light enough for a free server (decision 3) |
| numpy | Vector calculations | |
| groq | Language models | Official client |
| pytest, httpx | Tests only | |

### Frontend

React 19 and TypeScript, built with Vite. The only other library is the Public Sans font. There is no component library, state library or router, because three screens do not need them. The styling is plain CSS.

### Models

| Task | Model | Runs on |
|---|---|---|
| Embeddings | `bge-small-en-v1.5`, 8-bit | Our server |
| Reranking | `ms-marco-MiniLM-L-6-v2`, 8-bit | Our server |
| Writing answers | `openai/gpt-oss-120b` | Groq |
| Verifying claims | `openai/gpt-oss-20b` | Groq |
| Judging the benchmark | `qwen/qwen3.8-27b` | Groq |

### Services

Supabase (database), Groq (language models) and Render (hosting).

## 4. What happens when a document is uploaded

The steps are in `backend/app/ingestion/pipeline.py`.

1. **Quick checks.** File type, size, empty file and duplicates. The content is checked too, because anyone can rename `virus.exe` to `policy.pdf`. The user gets an immediate reply and the document shows "Indexing".
2. **Parse.** Each format has its own parser, and all of them return the same thing: a list of blocks (heading, paragraph, table or code).
   - PDFs do not store structure, only characters at positions. The parser rebuilds it: larger or bold short lines are headings, gaps separate paragraphs, ruled grids are tables. Headers and footers that repeat on most pages are removed.
   - DOCX, Markdown and TXT have no reliable page numbers, so citations name the section instead.
3. **Remove injected instructions.** Invisible characters are stripped. Sentences such as "ignore all previous instructions" are replaced with a marker, and the Documents page shows how many were found.
4. **Chunk.** See `chunker.py`. Chunks never mix two sections, split paragraphs only between sentences, and repeat the header row when a long table is split. Neighbouring chunks share up to 200 characters.
5. **Embed and store.** The vector is calculated from document name + section + text. A chunk saying "The limit is 20 days" is useless without knowing which limit. All chunks are saved in one transaction: either the whole document is searchable or nothing is.

If anything fails, the document is marked "Failed" with a reason.

## 5. What happens when a question is asked

The steps are in `backend/app/answering/service.py`. This is the most important file of the project.

1. **Injection check.** Manipulative questions are blocked immediately.
2. **Hybrid search.** BM25 and vector search each return up to 20 chunks. RRF merges them, and the best 15 continue.
3. **Rerank.** The cross-encoder scores these 15. The best 5 become the evidence.
4. **Relevance gate.** If the evidence is weak by *both* the reranker score and the vector similarity, the system refuses without calling the language model. This is fast and costs nothing.
5. **Draft.** The model receives the passages as `<source id="S1">` and must return JSON: a list of claims, each with source ids. It can also say that the question is not answerable.
6. **Verify.** See `guardrails/verification.py`. A claim is removed if:
   - it cites a source that does not exist,
   - it contains a number that its source does not contain (checked by plain code),
   - the second model does not confirm it.
7. **Answer.** If no claim survives, the system refuses. Otherwise the user sees the claims, and a note if some were removed.
8. **Log.** Outcome, reason, sources, times and tokens are saved, also when an error occurs.

The readable citation `[IT Security Policy, Page 3]` is written by our code, not by the model. The model only chooses ids, so it cannot invent a document or a page.

## 6. Code map

### Backend

| Path | Contents | Importance |
|---|---|---|
| `app/answering/service.py` | The complete path from question to answer | **Read first** |
| `app/guardrails/verification.py` | Decides which claims survive | **Core** |
| `app/guardrails/sanitizer.py` | Injection detection | **Core** |
| `app/guardrails/numbers.py` | Number check | Core |
| `app/answering/prompts.py` | Prompts and the JSON structures | **Core** |
| `app/answering/llm.py` | Groq client with rate limit handling | Core |
| `app/retrieval/retriever.py` | Search, fusion, reranking | **Core** |
| `app/retrieval/keyword_index.py`, `fusion.py` | BM25 and RRF | Core |
| `app/retrieval/onnx_model.py` | Runs the local models | Core |
| `app/ingestion/pipeline.py`, `chunker.py` | Upload steps and chunking | **Core** |
| `app/ingestion/parsers/` | One parser per file format | Medium. PDF is the only difficult one |
| `app/storage/` | SQL queries and `schema.sql` | Medium |
| `app/container.py` | Creates all objects and connects them | Medium |
| `app/config.py` | All settings with explanations | Medium |
| `app/api/`, `app/main.py` | HTTP routes and JSON formats | Mostly routine |
| `app/models.py`, `app/errors.py` | Shared data classes and errors | Routine |
| `evaluation/`, `evaluate_rag.py` | Benchmark | Separate from the app |
| `scripts/` | Model download and sample indexing | Routine |

### Frontend

| Path | Contents |
|---|---|
| `src/api/client.ts` | The only file that talks to the backend |
| `src/api/types.ts` | Copies of the backend's JSON formats |
| `src/hooks/` | Loading documents, polling, conversation |
| `src/features/ask/` | Question form, answers, evidence drawer |
| `src/features/documents/` | Upload and document list |
| `src/features/activity/` | Usage figures and audit log |
| `src/components/`, `src/styles/` | Small helpers and design |

The yellow highlight has one meaning everywhere: "this is proof".

## 7. Decision log

**1. Groq with the GPT-OSS models.** Groq was chosen by the project owner. Many tutorials use Llama models on Groq, but Groq switched `llama-3.3-70b-versatile` and `llama-3.1-8b-instant` off in August 2026. The GPT-OSS models also support strict JSON output, which the citations depend on.

**2. Embeddings and reranking run on our own server.** We use Groq only for language models. Running these two small models ourselves needs no additional account, has no rate limit and costs nothing.

**3. ONNX instead of PyTorch.** The usual library, sentence-transformers, needs PyTorch, which is too large for the 512 MB of a free Render server. The same models in ONNX format with 8-bit numbers are 34 and 23 MB. Measured on the development computer: about 200 MB in normal use and 227 MB while indexing a 300-page PDF.

**4. Supabase stores everything.** Files on a free Render server disappear at every restart. One Postgres database holds documents, vectors and logs, so they cannot get out of step. The original files are not kept, because only the text passages are needed.

**4a. The app has its own database login.** In the Supabase project "RAG", the backend connects as `verirag_app`, not as the main `postgres` user. This login owns only the three tables of this app. If its password leaks, it can be replaced without touching the rest of the project. The password is only in `.env`. On a new, empty Supabase project, the normal `postgres` login works too, because the backend creates the tables itself.

**5. No vector index.** The database compares the question with every chunk. For tens of thousands of chunks this is fast and always exact. An approximate index would be faster but can miss results when filters are used.

**6. BM25 runs in memory.** Postgres has its own text search, but it is not BM25, which the task requires. The index is rebuilt when the library changes. Before each search, a small query checks for changes, so documents indexed from another computer are found too.

**7. The relevance gate needs two signals.** The first version used only the reranker score. Tests showed a problem: for "can i bring my own laptop" the right section was ranked first, but with a score of only 0.0001, so a valid question was refused. Vector similarity handles casual wording better. Now a question is stopped only if both are low. The gate is lenient on purpose: a wrong "pass" is still caught later, a wrong "stop" is final.

**8. Claims instead of free text.** The model returns a list of claims with source ids, not a paragraph. Only this makes it possible to check and remove single statements.

**9. Three checks after the model.** Source ids and numbers are checked by code, which is free and cannot be talked into anything. Meaning is checked by a second model. This costs a second request, but it is the actual protection against hallucinations.

**10. When verification is impossible, there is no answer.** If Groq's limit is reached between writing and checking, the user gets an error, not an unchecked answer.

**11. Several layers against prompt injection.** Patterns catch known attacks but never all of them. In addition, passages are wrapped in tags that document text cannot close, the prompt declares them as data, the output must fit a fixed structure, and every claim is verified. The patterns are narrow, because a real policy may say "never bypass security controls".

**12. Rate limits.** The website waits up to 8 seconds for Groq and then shows how long to wait. The benchmark waits up to 240 seconds, because nobody is watching it.

**13. Optional admin password.** The task does not ask for a login. But on a public website, anyone could delete the documents. If `ADMIN_PASSWORD` is set, upload and delete need it. If it is empty, nothing changes.

**13a. Missing information is not a "no".** In the first benchmark, the app answered "do i need a doctor's note" with "not mentioned as a requirement". The policy does require one, but that table was not among the retrieved passages. All metrics still showed 100%, because the passages really did not mention it. Now 15 instead of 10 passages are reranked, and both prompts forbid conclusions from missing text. Lesson: read the answers, not only the scores.

**14. A separate judge for the benchmark.** If the verifier graded the answers it has already approved, the result would always look perfect. The judge is a different model and does not see which sources were cited.

## 8. What to be careful with

| Do not change carelessly | Because |
|---|---|
| `searchable_text()` in `retrieval/searchable_text.py` | Indexing and search must use exactly the same text. After a change, all documents must be uploaded again |
| Embedding model, its revision, or `vector(384)` in `schema.sql` | Vectors from different models cannot be compared. All documents must be uploaded again |
| The order of steps in `AnswerService._run` | Each step relies on the checks before it |
| The security paragraph and the tags in `prompts.py` | They separate document text from instructions |
| `verifier` inside `AnswerService` | Without it, unproven claims reach the user |
| `.copy()` in `onnx_model.py` | Without it, large uploads used 537 MB instead of 227 MB and would crash the server |
| `enable row level security` in `schema.sql` | Without it, Supabase's public web API could expose the tables |
| `api/schemas.py` and `frontend/src/api/types.ts` | They describe the same data. Always change both |
| `.env` | Contains secrets and must never be committed |

Safe to change: colours and texts, example documents, the department list, test questions and all values in `config.py` marked as chunking or retrieval settings. Run `evaluate_rag.py` afterwards to see the effect. New chunk settings apply only to documents uploaded later.

## 9. How to change things

| Goal | Where |
|---|---|
| Support another file format | Write a parser in `ingestion/parsers/`, add it to `PARSERS` in `__init__.py`, and add a content check in `pipeline.py` |
| Use another language model on Groq | `ANSWER_MODEL` or `VERIFIER_MODEL` in `.env`. It must support strict JSON output |
| Use another provider | Replace the class in `answering/llm.py`. Nothing else knows about Groq |
| Add a department | `DEPARTMENTS` in `config.py` |
| Refuse more or less often | `MIN_RELEVANCE` and `MIN_SIMILARITY` in `.env` |
| Add a test question | `evaluation/test_set.json` |

Changes to existing database tables need a manual SQL command in Supabase. `schema.sql` only creates tables that are missing.

## 10. Known limits

- **No scanned PDFs.** They contain images, and there is no text recognition. They are rejected with a message.
- **PDFs with several columns** may be read in the wrong order.
- **English only.** Both local models were trained on English.
- **Every question stands alone.** "And for contractors?" does not work as a follow-up question.
- **The free server is slow.** It has a tenth of a processor core. A 300-page PDF took about 2.5 minutes on the development computer and will take far longer on Render. Index large documents from your own computer with the same `DATABASE_URL`.
- **Unknown abbreviations.** "wfh policy" does not find "remote work" unless a document uses the abbreviation.
- **The Activity page is public.** Every visitor can read all questions asked. Do not enter private data.
- **Passages are sent to Groq.** Check Groq's data terms before using real confidential documents.
- **Verification is not a guarantee.** A second model can also be wrong. That is why every claim links to its source.
