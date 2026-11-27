import os, re, sqlite3, unicodedata
from pathlib import Path
from contextlib import contextmanager
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
import numpy as np

load_dotenv()
DB_PATH = os.getenv("WIKIPEDIA_BM25_DB", r"C:\FEVER_WIKI_CACHE\wikipedia_bm25_full.db")
MODEL_NAME = os.getenv("NLI_MODEL_NAME", "cross-encoder/nli-MiniLM2-L6-H768")
DEVICE = os.getenv("NLI_DEVICE", "cpu")
app = FastAPI(title="TruthGard Python Evidence Service")
_model = None

class AnalyzeRequest(BaseModel):
    claim: str = Field(min_length=8, max_length=1200)
    top_k: int = Field(default=5, ge=1, le=5)

def tokens(text):
    text = unicodedata.normalize("NFC", text.lower())
    return list(dict.fromkeys(re.findall(r"[^\W_]+", text, flags=re.UNICODE)))[:20]

def fts_query(claim):
    ts = [t for t in tokens(claim) if len(t)>1]
    return " OR ".join('"' + t.replace('"','') + '"' for t in ts)

@contextmanager
def connect():
    if not Path(DB_PATH).exists():
        raise FileNotFoundError(f"BM25 database not found: {DB_PATH}")
    con = sqlite3.connect(DB_PATH, timeout=30)
    con.row_factory = sqlite3.Row
    try: yield con
    finally: con.close()

def retrieve(claim, top_k):
    q = fts_query(claim)
    if not q: return []
    with connect() as con:
        rows = con.execute("""
            SELECT page_title, page_id, sentence_id, sentence,
                   bm25(evidence, 5.0, 1.0) AS score
            FROM evidence
            WHERE evidence MATCH ?
            ORDER BY score
            LIMIT ?
        """, (q, top_k)).fetchall()
    return [{
        "rank":i+1,"page_title":r["page_title"],"page_id":r["page_id"],
        "sentence_id":r["sentence_id"],"bm25_score":float(r["score"]),
        "evidence":r["sentence"]
    } for i,r in enumerate(rows)]

def model():
    global _model
    if _model is None:
        from sentence_transformers import CrossEncoder
        _model = CrossEncoder(MODEL_NAME, device=DEVICE)
    return _model

def nli(claim, evidence):
    logits = np.asarray(model().predict([(x["evidence"],claim) for x in evidence],batch_size=8,show_progress_bar=False))
    if logits.ndim != 2 or logits.shape[1] != 3:
        raise RuntimeError(f"Unexpected NLI output shape: {logits.shape}")
    shifted=logits-np.max(logits,axis=1,keepdims=True)
    ex=np.exp(shifted); probs=ex/np.sum(ex,axis=1,keepdims=True)
    labels=["REFUTES","SUPPORTS","NOT ENOUGH INFO"]
    rows=[]
    for item,p in zip(evidence,probs):
        rows.append({**item,"nli_predicted_label":labels[int(np.argmax(p))],
          "nli_probabilities":{"REFUTES":float(p[0]),"SUPPORTS":float(p[1]),"NOT ENOUGH INFO":float(p[2])}})
    p=probs[0]  # rank-1 only; exploratory baseline, not validated universal aggregation
    return {"aggregation":"rank1_only","predictedLabel":labels[int(np.argmax(p))],
      "probabilities":{"REFUTES":float(p[0]),"SUPPORTS":float(p[1]),"NOT ENOUGH INFO":float(p[2])},
      "note":"Rank-1-only was best in one exploratory sample; validate independently."},rows

@app.get("/health")
def health():
    exists=Path(DB_PATH).exists()
    return {"status":"ok" if exists else "needs_configuration","databaseConfigured":exists,
            "databasePath":DB_PATH,"modelLoaded":_model is not None}

@app.post("/analyze")
def analyze(req:AnalyzeRequest):
    try:
        ev=retrieve(req.claim,req.top_k)
        if not ev: return {"evidence":[],"ml":None,"message":"No evidence retrieved"}
        ml,ev=nli(req.claim,ev)
        return {"evidence":ev,"ml":ml}
    except FileNotFoundError as e: raise HTTPException(503,str(e))
    except Exception as e: raise HTTPException(500,str(e))
