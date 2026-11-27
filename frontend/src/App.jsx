import {useState} from "react";
const API=import.meta.env.VITE_API_BASE_URL||"http://127.0.0.1:5000";
function Bar({label,value}){let n=Math.max(0,Math.min(100,(Number(value)||0)*100));return <div className="bar"><div><span>{label}</span><b>{n.toFixed(1)}%</b></div><i><em style={{width:n+"%"}}/></i></div>}
export default function App(){
 const [claim,setClaim]=useState("");const [busy,setBusy]=useState(false);const [result,setResult]=useState(null);const [error,setError]=useState("");
 async function submit(e){e.preventDefault();setBusy(true);setError("");setResult(null);try{let r=await fetch(`${API}/api/verify`,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({claim,topK:5})});let d=await r.json();if(!r.ok)throw Error(d.error||d.detail||"Request failed");setResult(d)}catch(x){setError(x.message)}finally{setBusy(false)}}
 const cls=v=>v==="SUPPORTS"?"green":v==="REFUTES"?"red":"amber";
 return <main className="wrap">
  <header><div className="logo">TG</div><div><b>TruthGard</b><small>Evidence-based claim verification</small></div><span className="tag">RESEARCH PROTOTYPE</span></header>
  <section className="hero"><label>AI + MACHINE LEARNING</label><h1>Check the claim.<br/><span>Follow the evidence.</span></h1><p>TruthGard retrieves evidence from Wikipedia BM25 and live web search, scores every item with an NLI model, and uses GPT-led evidence-gated fusion.</p></section>
  <section className="card"><form onSubmit={submit}><label htmlFor="claim">Claim to verify</label><textarea id="claim" value={claim} onChange={e=>setClaim(e.target.value)} minLength="8" maxLength="1200" required placeholder="Enter a claim to verify..."/><div className="actions"><small>{claim.length}/1200</small><button disabled={busy||claim.trim().length<8}>{busy?"Analyzing...":"Verify claim →"}</button></div></form>{error&&<p className="error">{error}</p>}</section>
  {busy&&<p className="muted">Retrieving evidence and running analysis. CPU inference may take a little time.</p>}
  {result&&<section className="card output"><div className="row"><div><label>FUSED VERDICT</label><h2>Verification result</h2></div><strong className={`verdict ${cls(result.verdict)}`}>{result.verdict}</strong></div><p>{result.explanation||result.message}</p>
   {result.retrieval?.liveSearch?.status==="error"&&<p className="amberText">Live web search warning: {result.retrieval.liveSearch.error} (proceeded with available evidence)</p>}
   {result.ml&&<div className="cols"><div className="sub"><h3>ML / NLI (Rank-1 Diagnostic)</h3><b>{result.ml.predictedLabel}</b><Bar label="REFUTES" value={result.ml.probabilities.REFUTES}/><Bar label="SUPPORTS" value={result.ml.probabilities.SUPPORTS}/><Bar label="NOT ENOUGH INFO" value={result.ml.probabilities["NOT ENOUGH INFO"]}/></div><div className="sub"><h3>GPT reasoning</h3><b>{result.gpt.verdict}</b><p>{result.gpt.explanation}</p><small>Confidence {(result.gpt.confidence*100).toFixed(1)}% · Est. ${result.gpt.usage.estimatedCostUsd.toFixed(6)}</small></div></div>}
   {result.fusion&&<div className="sub"><b>Fusion rationale ({result.fusion.method})</b><p>{result.fusion.reason||result.fusion.rationale}</p>{result.fusion.requiresReview&&<p className="amberText">Flagged for manual review (disagreement or abstention).</p>}<small>{result.fusion.warning}</small></div>}
   <h3>Retrieved evidence ({result.evidence?.length||0})</h3>{(result.evidence||[]).map((x,i)=>{
     const isLive=x.source_type==="live_web_serper";
     return <article className="evidence" key={i}>
       <div className="row"><b>Rank {x.rank} · {x.page_title}</b><span className="tag">{isLive?"LIVE WEB SNIPPET":"WIKIPEDIA BM25"}</span></div>
       <p>{x.evidence}</p>
       {x.nli_predicted_label&&<small>NLI auxiliary: {x.nli_predicted_label} (S: {((x.nli_probabilities?.SUPPORTS||0)*100).toFixed(0)}%, R: {((x.nli_probabilities?.REFUTES||0)*100).toFixed(0)}%, NEI: {((x.nli_probabilities?.["NOT ENOUGH INFO"]||0)*100).toFixed(0)}%)</small>}
       {x.url&&<div><small><a href={x.url} target="_blank" rel="noreferrer">{x.url}</a></small></div>}
       {x.retrieved_at&&<div><small>Retrieved: {x.retrieved_at}</small></div>}
     </article>;
   })}<small>{result.disclaimer}</small>
  </section>}
  <footer>TruthGard · Research prototype · Automated results require human review.</footer>
 </main>
}
