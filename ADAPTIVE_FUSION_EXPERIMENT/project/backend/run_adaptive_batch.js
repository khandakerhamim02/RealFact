import fs from "node:fs/promises";
import path from "node:path";
import { config } from "./src/config.js";
import { gptReason } from "./src/services/gpt.js";
import { fuseV3 } from "./src/services/fusion_v3.js";
import { fuseAdaptive } from "./fusion_adaptive.js";

function parseCsv(text) {
  const rows = [];
  let row = [], field = "", quoted = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (quoted) {
      if (c === '"' && text[i + 1] === '"') { field += '"'; i++; }
      else if (c === '"') quoted = false;
      else field += c;
    } else if (c === '"') quoted = true;
    else if (c === ",") { row.push(field); field = ""; }
    else if (c === "\n") {
      row.push(field.replace(/\r$/, ""));
      if (row.some(v => v.trim() !== "")) rows.push(row);
      row = []; field = "";
    } else field += c;
  }
  row.push(field.replace(/\r$/, ""));
  if (row.some(v => v.trim() !== "")) rows.push(row);
  const headers = rows.shift() || [];
  return rows.map(values => Object.fromEntries(
    headers.map((h, i) => [h.trim(), (values[i] ?? "").trim()])
  ));
}

function expectedVerdict(label) {
  const x = String(label || "").trim().toUpperCase();
  if (x === "REAL" || x === "SUPPORTS") return "SUPPORTS";
  if (x === "FALSE" || x === "FAKE" || x === "REFUTES") return "REFUTES";
  return null;
}

function scoreRows(rows, key) {
  const labels = ["SUPPORTS", "REFUTES"];
  const confusion = Object.fromEntries(labels.map(actual => [
    actual,
    Object.fromEntries([...labels, "NOT ENOUGH INFO", "ERROR"].map(pred => [pred, 0]))
  ]));
  let correct = 0, total = 0, nei = 0, errors = 0;
  for (const r of rows) {
    if (!r.expectedVerdict) continue;
    const pred = r[key] || "ERROR";
    total++;
    if (pred === r.expectedVerdict) correct++;
    if (pred === "NOT ENOUGH INFO") nei++;
    if (pred === "ERROR") errors++;
    confusion[r.expectedVerdict][pred] = (confusion[r.expectedVerdict][pred] || 0) + 1;
  }
  const perClass = {};
  for (const label of labels) {
    const tp = confusion[label][label];
    const fp = labels.filter(a => a !== label).reduce((n, a) => n + confusion[a][label], 0);
    const fn = Object.entries(confusion[label]).filter(([p]) => p !== label).reduce((n, [, v]) => n + v, 0);
    const precision = tp + fp ? tp / (tp + fp) : 0;
    const recall = tp + fn ? tp / (tp + fn) : 0;
    const f1 = precision + recall ? 2 * precision * recall / (precision + recall) : 0;
    perClass[label] = { precision, recall, f1, support: tp + fn };
  }
  const macroF1 = (perClass.SUPPORTS.f1 + perClass.REFUTES.f1) / 2;
  return {
    evaluated: total,
    accuracy: total ? correct / total : null,
    macroF1,
    notEnoughInfoRate: total ? nei / total : null,
    errors,
    confusionMatrix: confusion,
    perClass
  };
}

const backendDir = process.cwd();
const experimentRoot = path.resolve(backendDir, "..", "..");
const inputPath = process.argv[2]
  ? path.resolve(process.argv[2])
  : path.join(experimentRoot, "data", "claims_input.csv");
const resultsDir = path.join(experimentRoot, "results");
const expectedDb = path.join(experimentRoot, "data", "wikipedia_bm25_full.db");

if (!config.apiKey) throw new Error("OPENROUTER_API_KEY is missing in backend/.env");
if (!config.pythonUrl) throw new Error("PYTHON_SERVICE_URL is missing.");

const healthResponse = await fetch(`${config.pythonUrl}/health`, {
  signal: AbortSignal.timeout(5000)
});
if (!healthResponse.ok) throw new Error(`Python health check failed: HTTP ${healthResponse.status}`);
const health = await healthResponse.json();
const norm = p => path.resolve(String(p)).toLowerCase();
if (!health.databaseConfigured || norm(health.databasePath) !== norm(expectedDb)) {
  throw new Error(
    `Wrong Python database. Expected experiment copy: ${expectedDb}. ` +
    `Service reports: ${health.databasePath}. Stop and restart Python on port 8002 with WIKIPEDIA_BM25_DB set to the experiment copy.`
  );
}

const csvText = await fs.readFile(inputPath, "utf8");
const allClaims = parseCsv(csvText);
const validClaims = allClaims.filter(r => r.claim && r.claim.length >= 8 && expectedVerdict(r.expected_label));
const skipped = allClaims.filter(r => !r.claim || r.claim.length < 8);

console.log(`CSV rows: ${allClaims.length}`);
console.log(`Runnable claims: ${validClaims.length}`);
console.log(`Skipped blank/invalid rows: ${skipped.map(x => x.claim_id).join(", ") || "none"}`);
console.log(`Python DB confirmed: ${health.databasePath}`);
console.log(`OpenRouter model: ${config.model}`);
console.log("Starting sequential batch. Each runnable claim makes at most one GPT call.");

const results = [];
for (let i = 0; i < validClaims.length; i++) {
  const row = validClaims[i];
  const result = {
    claim_id: row.claim_id,
    claim: row.claim,
    expected_label: row.expected_label,
    expectedVerdict: expectedVerdict(row.expected_label),
    source_url: row.source_url || "",
    status: "started"
  };

  console.log(`[${i + 1}/${validClaims.length}] ${row.claim_id}: ${row.claim.slice(0, 110)}`);

  try {
    const pyResponse = await fetch(`${config.pythonUrl}/analyze`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ claim: row.claim, top_k: 5 }),
      signal: AbortSignal.timeout(180000)
    });
    const pyData = await pyResponse.json().catch(() => ({}));
    if (!pyResponse.ok) throw new Error(`Python HTTP ${pyResponse.status}: ${pyData.detail || "unknown error"}`);

    result.evidenceCount = pyData.evidence?.length || 0;
    result.ml = pyData.ml || null;
    result.evidence = pyData.evidence || [];

    if (!result.evidenceCount) {
      result.gpt = null;
      result.v3 = { verdict: "NOT ENOUGH INFO", reason: "No evidence retrieved; GPT not called" };
      result.adaptive = { verdict: "NOT ENOUGH INFO", reason: "No evidence retrieved; GPT not called" };
    } else {
      const gpt = await gptReason({ claim: row.claim, evidence: result.evidence });
      result.gpt = gpt;
      result.v3 = fuseV3({ ml: pyData.ml, gpt, evidence: result.evidence });
      result.adaptive = fuseAdaptive({ gpt, evidence: result.evidence });
    }
    result.status = "completed";
  } catch (error) {
    result.status = "error";
    result.error = error.message;
    result.v3 = { verdict: "ERROR" };
    result.adaptive = { verdict: "ERROR" };
    console.error(`  ERROR: ${error.message}`);
  }

  result.v3Verdict = result.v3?.verdict || "ERROR";
  result.adaptiveVerdict = result.adaptive?.verdict || "ERROR";
  console.log(`  V3=${result.v3Verdict} | Adaptive=${result.adaptiveVerdict} | evidence=${result.evidenceCount ?? 0}`);
  results.push(result);

  await fs.mkdir(resultsDir, { recursive: true });
  await fs.writeFile(path.join(resultsDir, "adaptive_batch_results.json"),
    JSON.stringify({
      generatedAt: new Date().toISOString(),
      model: config.model,
      pythonDatabase: health.databasePath,
      totalCsvRows: allClaims.length,
      runnableClaims: validClaims.length,
      skippedClaimIds: skipped.map(x => x.claim_id),
      results
    }, null, 2));
}

const v3Metrics = scoreRows(results, "v3Verdict");
const adaptiveMetrics = scoreRows(results, "adaptiveVerdict");
const summary = {
  generatedAt: new Date().toISOString(),
  note: "Exploratory pilot. Labels are treated as SUPPORTS=REAL and REFUTES=FALSE. NEI counts as not correct. The source URLs in the CSV are not fetched by this Wikipedia-only retrieval pipeline.",
  totalCsvRows: allClaims.length,
  runnableClaims: validClaims.length,
  skippedClaimIds: skipped.map(x => x.claim_id),
  v3: v3Metrics,
  adaptive: adaptiveMetrics,
  results
};

await fs.writeFile(path.join(resultsDir, "adaptive_batch_summary.json"), JSON.stringify(summary, null, 2));
const csvHeader = ["claim_id","expectedVerdict","v3Verdict","adaptiveVerdict","evidenceCount","status","error"];
const csvEscape = v => `"${String(v ?? "").replace(/"/g, '""')}"`;
const csvOut = [
  csvHeader.join(","),
  ...results.map(r => [
    r.claim_id, r.expectedVerdict, r.v3Verdict, r.adaptiveVerdict,
    r.evidenceCount ?? 0, r.status, r.error || ""
  ].map(csvEscape).join(","))
].join("\n");
await fs.writeFile(path.join(resultsDir, "adaptive_batch_comparison.csv"), csvOut, "utf8");

console.log("\n===== BATCH COMPLETE =====");
console.log(JSON.stringify({ v3: v3Metrics, adaptive: adaptiveMetrics }, null, 2));
console.log(`Saved results to: ${resultsDir}`);
