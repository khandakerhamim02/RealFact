# TruthGard — Full-stack research prototype

This ZIP contains a React frontend, Node.js/Express backend, and Python FastAPI evidence service.

## What it does
1. Accepts a claim in the frontend.
2. Retrieves up to five evidence sentences from your local Wikipedia BM25 SQLite FTS5 index.
3. Runs `cross-encoder/nli-MiniLM2-L6-H768` on the retrieved evidence.
4. Sends the same evidence to OpenRouter using `openai/gpt-6-luna`.
5. Combines the NLI and GPT outputs with a transparent, provisional fusion rule.
6. Displays verdict, evidence, model outputs, and estimated API cost.

## Important
This is a complete application scaffold, not a verified installation on your PC. It does not include your 7 GB Wikipedia corpus, BM25 database, model cache, or API key. Configure local paths and test before using it for research claims.

The Python retrieval service expects your existing FTS5 table:
`evidence(page_title, sentence, page_id UNINDEXED, sentence_id UNINDEXED)`
and the default database path `C:\FEVER_WIKI_CACHE\wikipedia_bm25_full.db`.

The NLI label mapping is 0=REFUTES, 1=SUPPORTS, 2=NOT ENOUGH INFO. ML aggregation currently uses Rank-1 only because that performed best in your exploratory 1,000-claim sample. This is not a validated general result. Fusion thresholds are provisional and require separate validation.

## Setup (Windows PowerShell)

### A. Python evidence service
```powershell
cd .\python_service
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```
Edit `python_service\.env` and set `WIKIPEDIA_BM25_DB` to your actual database path. Then:
```powershell
uvicorn app:app --host 127.0.0.1 --port 8001
```
Health: http://127.0.0.1:8001/health

### B. Node backend (new PowerShell window)
```powershell
cd .\backend
npm install
Copy-Item .env.example .env
```
Edit `backend\.env` locally and add your OpenRouter key. Never send the key in chat or commit `.env`.
```powershell
npm run dev
```
Health: http://127.0.0.1:5000/api/health

### C. React frontend (new PowerShell window)
```powershell
cd .\frontend
npm install
Copy-Item .env.example .env
npm run dev
```
Open the URL printed by Vite (normally http://localhost:5173).

## API
`POST http://127.0.0.1:5000/api/verify`
```json
{"claim":"Your claim to verify","topK":5}
```

## Cost and security
- The supplied screenshot showed $0.10/M input and $0.50/M output. Defaults use those values; re-check current OpenRouter pricing before use.
- `MAX_OUTPUT_TOKENS=300`, request rate limit 10/minute, claim length limit 1200.
- `MAX_API_COST_USD=3.90` is a local estimated cumulative guard stored in `backend/usage.json`. It is not a provider billing guarantee and may not account for all provider token categories. Keep the provider-side $4 key limit too.
- Test one claim first, then a 10-claim pilot. Do not launch 1,000 claims immediately.
- `.env` is gitignored. Keep API key only in backend `.env`; never in React/Vite frontend.
- Services bind to localhost. Do not expose them publicly without authentication and deployment hardening.

## Troubleshooting
- Database not found: correct `WIKIPEDIA_BM25_DB`.
- SQLite schema error: confirm the FTS5 table and column names before changing the query.
- 401 from OpenRouter: check the key locally.
- 402/429: check credit balance, key limit, rate limit, and provider availability.
- First NLI call may download model weights and take time on CPU.
