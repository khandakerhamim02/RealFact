import fs from "node:fs";
import assert from "node:assert/strict";
import { fuseV5 } from "./src/services/fusion_v5.js";

const rows = fs.readFileSync(
  "../python_service/fever_rank1_evaluation_300.jsonl",
  "utf8"
).trim().split(/\r?\n/).map(JSON.parse);

const source = rows.find(row => String(row.id) === "1076");

assert.ok(source, "Claim 1076 not found.");

const gpt = {
  verdict: "NOT ENOUGH INFO",
  confidence: 0.97,
  components: [
    {
      id: "1",
      text: "James Jones missed the finals once.",
      entityResolved: false
    }
  ],
  component_assessments: [
    {
      componentId: "1",
      stance: "UNCLEAR",
      evidenceRanks: [1, 3],
      reason: "The intended James Jones is ambiguous."
    }
  ]
};

const fusion = fuseV5({
  ml: source.api_response.ml,
  gpt,
  evidence: source.api_response.evidence,
  claimComponents: gpt.components
});

console.log("===== V5 SINGLE CLAIM INTEGRATION TEST =====");
console.log("Claim ID:", source.id);
console.log("Gold label:", source.gold_label);
console.log("GPT verdict:", gpt.verdict);
console.log("Fusion verdict:", fusion.verdict);
console.log("Fusion method:", fusion.method);
console.log("Requires review:", fusion.requiresReview);
console.log("Diagnostics:");
console.log(JSON.stringify(fusion.diagnostics, null, 2));

assert.equal(fusion.verdict, "NOT ENOUGH INFO");
assert.equal(fusion.method, "component_evidence_fusion_v5");
assert.equal(fusion.requiresReview, true);

console.log("\nPASS: GPT V5 response integrated with Fusion V5.");
console.log("PASS: Unresolved entity correctly produced NOT ENOUGH INFO.");
console.log("ALL SINGLE CLAIM INTEGRATION TESTS PASSED");
