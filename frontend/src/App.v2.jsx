import { useState } from "react";

const API = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:5000";

function Bar({ label, value }) {
  const n = Math.max(0, Math.min(100, (Number(value) || 0) * 100));
  return (
    <div className="bar">
      <div><span>{label}</span><b>{n.toFixed(1)}%</b></div>
      <i><em style={{ width: `${n}%` }} /></i>
    </div>
  );
}

function Assessment({ assessment }) {
  if (!assessment) return <small>GPT assessment not available.</small>;

  const stance = assessment.stance || "UNCLEAR";
  const cls = stance === "SUPPORTS" ? "green" : stance === "REFUTES" ? "red" : "amber";

  return (
    <div className="assessment">
      <span className={`verdict ${cls}`}>{stance}</span>
      {assessment.reason && <p>{assessment.reason}</p>}
    </div>
  );
}

export default function App() {
  const [claim, setClaim] = useState("");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    setResult(null);

    try {
      const response = await fetch(`${API}/api/verify`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ claim, topK: 5 })
      });

      const data = await response.json();
      if (!response.ok) throw new Error(data.error || data.detail || "Request failed");
      setResult(data);
    } catch (err) {
      setError(err.message || "Something went wrong.");
    } finally {
      setBusy(false);
    }
  }

  const cls = value => value === "SUPPORTS" ? "green" : value === "REFUTES" ? "red" : "amber";
  const assessments = result?.gpt?.evidence_assessments || [];
  const assessmentByRank = new Map(assessments.map(item => [Number(item.rank), item]));

  return (
    <main className="wrap">
      <header>
        <div className="logo">TG</div>
        <div>
          <b>TruthGard</b>
          <small>Evidence-based claim verification</small>
        </div>
        <span className="tag">RESEARCH PROTOTYPE V2</span>
      </header>

      <section className="hero">
        <label>AI + MACHINE LEARNING</label>
        <h1>Check the claim.<br /><span>Follow the evidence.</span></h1>
        <p>TruthGard retrieves evidence, evaluates it using an NLI model, and independently asks GPT to assess the same evidence.</p>
      </section>

      <section className="card">
        <form onSubmit={submit}>
          <label htmlFor="claim">Claim to verify</label>
          <textarea
            id="claim"
            value={claim}
            onChange={e => setClaim(e.target.value)}
            minLength={8}
            maxLength={1200}
            required
            placeholder="Enter a claim to verify..."
          />
          <div className="actions">
            <small>{claim.length}/1200</small>
            <button disabled={busy || claim.trim().length < 8}>
              {busy ? "Analyzing..." : "Verify claim →"}
            </button>
          </div>
        </form>
        {error && <p className="error">{error}</p>}
      </section>

      {busy && <p className="muted">Retrieving evidence and running analysis. CPU inference may take a little time.</p>}

      {result && (
        <section className="card output">
          <div className="row">
            <div>
              <label>FINAL FUSED VERDICT</label>
              <h2>Verification result</h2>
            </div>
            <strong className={`verdict ${cls(result.verdict)}`}>{result.verdict}</strong>
          </div>

          <p>{result.explanation || result.message}</p>

          {result.fusion && (
            <div className="sub">
              <h3>Evidence Fusion</h3>
              <p>{result.fusion.rationale}</p>
              <div className="cols">
                <div>
                  <small>ML confidence</small>
                  <h3>{(Number(result.fusion.mlConfidence) * 100).toFixed(1)}%</h3>
                </div>
                <div>
                  <small>GPT confidence</small>
                  <h3>{(Number(result.fusion.gptConfidence) * 100).toFixed(1)}%</h3>
                </div>
              </div>
              <span className={`verdict ${result.fusion.requiresReview ? "amber" : "green"}`}>
                {result.fusion.requiresReview ? "MANUAL REVIEW RECOMMENDED" : "MODELS AGREE"}
              </span>
              <p><small>Method: {result.fusion.method}</small></p>
              <p><small>{result.fusion.warning}</small></p>
            </div>
          )}

          <div className="cols">
            {result.ml && (
              <div className="sub">
                <h3>ML / NLI Analysis</h3>
                <strong className={`verdict ${cls(result.ml.predictedLabel)}`}>{result.ml.predictedLabel}</strong>
                <p><small>Aggregation: {result.ml.aggregation || "Not specified"}</small></p>
                <Bar label="SUPPORTS" value={result.ml.probabilities?.SUPPORTS} />
                <Bar label="REFUTES" value={result.ml.probabilities?.REFUTES} />
                <Bar label="NOT ENOUGH INFO" value={result.ml.probabilities?.["NOT ENOUGH INFO"]} />
              </div>
            )}

            {result.gpt && (
              <div className="sub">
                <h3>GPT Reasoning</h3>
                <strong className={`verdict ${cls(result.gpt.verdict)}`}>{result.gpt.verdict}</strong>
                <p>{result.gpt.explanation}</p>
                <p><small>Confidence: {(Number(result.gpt.confidence) * 100).toFixed(1)}%</small></p>
                <p><small>Model: {result.gpt.model || "Not specified"}</small></p>
              </div>
            )}
          </div>

          <h3>Retrieved Evidence & GPT Assessment</h3>

          {(result.evidence || []).map((item, index) => {
            const assessment = assessmentByRank.get(Number(item.rank));
            const probabilities = item.nli_probabilities || {};
            const values = Object.values(probabilities).map(Number);
            const confidence = values.length ? Math.max(...values) : null;

            return (
              <article className="evidence" key={`${item.rank}-${index}`}>
                <b>Rank {item.rank} · {item.page_title}</b>
                <p>{item.evidence}</p>

                <div className="evidence-details">
                  <h4>ML / NLI Assessment</h4>
                  {item.nli_predicted_label ? (
                    <>
                      <span className={`verdict ${cls(item.nli_predicted_label)}`}>{item.nli_predicted_label}</span>
                      {confidence !== null && <p><small>Confidence: {(confidence * 100).toFixed(1)}%</small></p>}
                    </>
                  ) : <small>NLI assessment not available.</small>}

                  <h4>GPT Evidence Assessment</h4>
                  <Assessment assessment={assessment} />
                </div>
              </article>
            );
          })}

          {result.gpt && (
            <div className="sub">
              <h3>GPT Assessment Summary</h3>
              <p>Available assessments: {assessments.length}</p>
              <small>Assessments are matched by evidence rank. Missing assessments are not inferred.</small>
            </div>
          )}

          <p><small>{result.disclaimer}</small></p>
        </section>
      )}

      <footer>TruthGard · Research prototype · Automated results require human review.</footer>
    </main>
  );
}
