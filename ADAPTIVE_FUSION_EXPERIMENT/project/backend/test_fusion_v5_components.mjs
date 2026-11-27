import assert from "node:assert/strict";
import { fuseV5 } from "./src/services/fusion_v5.js";

const evidence = [
  { rank: 1, evidence: "Evidence one" },
  { rank: 2, evidence: "Evidence two" }
];

const components = [
  { id: "C1", text: "Claim component one", entityResolved: true },
  { id: "C2", text: "Claim component two", entityResolved: true }
];

const ml = { predictedLabel: "SUPPORTS" };

function run(assessments, claimComponents = components, mlInput = ml) {
  return fuseV5({
    ml: mlInput,
    evidence,
    claimComponents,
    gpt: {
      verdict: "SUPPORTS",
      component_assessments: assessments
    }
  });
}

const support = run([
  { componentId: "C1", stance: "SUPPORTS", evidenceRanks: [1] },
  { componentId: "C2", stance: "SUPPORTS", evidenceRanks: [2] }
]);
assert.equal(support.verdict, "SUPPORTS");

const refute = run([
  { componentId: "C1", stance: "SUPPORTS", evidenceRanks: [1] },
  { componentId: "C2", stance: "REFUTES", evidenceRanks: [2] }
]);
assert.equal(refute.verdict, "REFUTES");

const unresolved = run([
  { componentId: "C1", stance: "SUPPORTS", evidenceRanks: [1] },
  { componentId: "C2", stance: "SUPPORTS", evidenceRanks: [2] }
], [
  components[0],
  { ...components[1], entityResolved: false }
]);
assert.equal(unresolved.verdict, "NOT ENOUGH INFO");

const invalidRank = run([
  { componentId: "C1", stance: "SUPPORTS", evidenceRanks: [99] },
  { componentId: "C2", stance: "SUPPORTS", evidenceRanks: [2] }
]);
assert.equal(invalidRank.verdict, "NOT ENOUGH INFO");

const conflict = run([
  { componentId: "C1", stance: "SUPPORTS", evidenceRanks: [1] },
  { componentId: "C1", stance: "REFUTES", evidenceRanks: [1] },
  { componentId: "C2", stance: "SUPPORTS", evidenceRanks: [2] }
]);
assert.equal(conflict.verdict, "NOT ENOUGH INFO");

const mlConflict = run([
  { componentId: "C1", stance: "SUPPORTS", evidenceRanks: [1] },
  { componentId: "C2", stance: "SUPPORTS", evidenceRanks: [2] }
], components, { predictedLabel: "REFUTES" });
assert.equal(mlConflict.verdict, "SUPPORTS");
assert.equal(mlConflict.requiresReview, true);

console.log("PASS: All components SUPPORTS");
console.log("PASS: One component REFUTES");
console.log("PASS: Unresolved entity returns NEI");
console.log("PASS: Invalid evidence rank returns NEI");
console.log("PASS: Conflicting assessments return NEI");
console.log("PASS: ML disagreement triggers human review");
console.log("ALL 6 COMPONENT TESTS PASSED");
