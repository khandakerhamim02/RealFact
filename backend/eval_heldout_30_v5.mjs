import fs from "node:fs/promises";
import { fuseV3 } from "./src/services/fusion_v3.js";

const sourcePath = "../python_service/fever_rank1_evaluation_300.jsonl";
const pilotPath = "./pilot_30_v3_results.jsonl";
const outputPath = "./heldout_30_v5_results.jsonl";

const sleep = (ms) => new Promise(resolve => setTimeout(resolve, ms));

const readJsonl = async (path) => {
  try {
    return (await fs.readFile(path, "utf8"))
      .split(/\r?\n/)
      .filter(Boolean)
      .map(line => JSON.parse(line.replace(/^\uFEFF/, "")));
  } catch {
    return [];
  }
};

const sourceRows = await readJsonl(sourcePath);
const pilotRows = await readJsonl(pilotPath);
const existingRows = await readJsonl(outputPath);

const pilotIds = new Set(pilotRows.map(r => String(r.id)));
const doneById = new Map(existingRows.map(r => [String(r.id), r]));

const labels = ["SUPPORTS", "REFUTES", "NOT ENOUGH INFO"];
const selected = [];

for (const targetLabel of labels) {
  const pool = sourceRows.filter(row => {
    const gold = row.gold_label ?? row.label;
    return !pilotIds.has(String(row.id)) && gold === targetLabel && row.claim;
  });
  if (pool.length < 10) {
    throw new Error(`Not enough unseen claims for ${targetLabel}: found ${pool.length}`);
  }
  selected.push(...pool.slice(0, 10));
}

console.log(`Selected ${selected.length} unseen held-out claims (already saved: ${doneById.size}).`);

for (let i = 0; i < selected.length; i++) {
  const item = selected[i];
  const idStr = String(item.id);
  const gold = item.gold_label ?? item.label;

  if (doneById.has(idStr)) {
    const prev = doneById.get(idStr);
    console.log(`[${i + 1}/30] ID ${idStr} (cached) | Gold: ${gold} | v5: ${prev.v5_prediction}`);
    continue;
  }

  let data = null;
  for (let attempt = 1; attempt <= 4; attempt++) {
    const res = await fetch("http://127.0.0.1:5000/api/verify", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        claim: item.claim,
        topK: 5,
        useLiveSearch: false
      })
    });

    if (res.status === 429) {
      console.log(`Rate limit hit on ID ${idStr} (attempt ${attempt}/4); waiting 65s...`);
      await sleep(65000);
      continue;
    }

    const raw = await res.text();
    try {
      data = JSON.parse(raw);
    } catch {
      throw new Error(`Non-JSON response (${res.status}) on ID ${idStr}: ${raw.slice(0, 120)}`);
    }

    if (!res.ok) {
      throw new Error(`Failed on ID ${idStr}: ${data.error || res.status}`);
    }
    break;
  }

  if (!data) {
    throw new Error(`Exhausted retries on ID ${idStr}`);
  }

  const v3Shadow = data.gpt
    ? fuseV3({ ml: data.ml, gpt: data.gpt, evidence: data.evidence })
    : { verdict: "NOT ENOUGH INFO", reason: "No evidence" };

  const record = {
    id: item.id,
    claim: item.claim,
    gold_label: gold,
    ml_prediction: data.ml?.predictedLabel ?? "NOT ENOUGH INFO",
    gpt_prediction: data.gpt?.verdict ?? "NOT ENOUGH INFO",
    gpt_confidence: data.gpt?.confidence ?? null,
    v3_shadow_prediction: v3Shadow.verdict,
    v5_prediction: data.verdict,
    v5_reason: data.fusion?.reason ?? data.message ?? "",
    ml_gpt_conflict: data.fusion?.diagnostics?.mlConflict ?? false,
    estimated_cost_usd: data.gpt?.usage?.estimatedCostUsd ?? 0,
    evidence_assessments: data.gpt?.evidence_assessments ?? []
  };

  doneById.set(idStr, record);
  const ordered = selected.filter(s => doneById.has(String(s.id))).map(s => doneById.get(String(s.id)));
  await fs.writeFile(outputPath, ordered.map(r => JSON.stringify(r)).join("\n") + "\n", "utf8");

  console.log(`[${i + 1}/30] ID ${idStr} | Gold: ${gold} | ML: ${record.ml_prediction} | GPT: ${record.gpt_prediction} | v5: ${record.v5_prediction}`);

  if (i < selected.length - 1) {
    await sleep(6500);
  }
}

console.log("Held-out v5 evaluation completed. Saved to:", outputPath);
