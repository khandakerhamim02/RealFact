import assert from "node:assert/strict";
import { fuseV5 } from "./src/services/fusion_v5.js";

const evidence = [{ rank: 1 }, { rank: 2 }];

const base = {
  ml: { verdict: "SUPPORTS" },
  gpt: {
    verdict: "SUPPORTS",
    component_assessments: [
      { componentId: "1", stance: "SUPPORTS", evidenceRanks: [1] },
      { componentId: "2", stance: "SUPPORTS", evidenceRanks: [2] }
    ]
  },
  evidence,
  claimComponents: [
    { id: "1", entityResolved: true },
    { id: "2", entityResolved: true }
  ]
};

const supported = fuseV5(base);
assert.equal(supported.verdict, "SUPPORTS");

const refuted = fuseV5({
  ...base,
  gpt: {
    ...base.gpt,
    component_assessments: [
      { componentId: "1", stance: "SUPPORTS", evidenceRanks: [1] },
      { componentId: "2", stance: "REFUTES", evidenceRanks: [2] }
    ]
  }
});
assert.equal(refuted.verdict, "REFUTES");

const unresolved = fuseV5({
  ...base,
  gpt: { verdict: "SUPPORTS", component_assessments: [] }
});
assert.equal(unresolved.verdict, "NOT ENOUGH INFO");

console.log("PASS: All 3 V5 component tests passed.");
console.log("SUPPORTS:", supported.verdict);
console.log("REFUTES:", refuted.verdict);
console.log("UNRESOLVED:", unresolved.verdict);

// Additional edge-case tests

const unresolvedEntity = fuseV5({
  ...base,
  claimComponents: [
    { id: "1", entityResolved: false },
    { id: "2", entityResolved: true }
  ]
});
assert.equal(unresolvedEntity.verdict, "NOT ENOUGH INFO");
assert.equal(unresolvedEntity.requiresReview, true);

const missingEvidence = fuseV5({
  ...base,
  gpt: {
    ...base.gpt,
    component_assessments: [
      { componentId: "1", stance: "SUPPORTS", evidenceRanks: [99] },
      { componentId: "2", stance: "SUPPORTS", evidenceRanks: [2] }
    ]
  }
});
assert.equal(missingEvidence.verdict, "NOT ENOUGH INFO");

const conflictingEvidence = fuseV5({
  ...base,
  gpt: {
    ...base.gpt,
    component_assessments: [
      { componentId: "1", stance: "SUPPORTS", evidenceRanks: [1] },
      { componentId: "1", stance: "REFUTES", evidenceRanks: [1] },
      { componentId: "2", stance: "SUPPORTS", evidenceRanks: [2] }
    ]
  }
});
assert.equal(conflictingEvidence.verdict, "NOT ENOUGH INFO");

const mlConflictTest = fuseV5({
  ...base,
  ml: { verdict: "REFUTES" }
});
assert.equal(mlConflictTest.verdict, "SUPPORTS");
assert.equal(mlConflictTest.requiresReview, true);

console.log("PASS: All 4 additional edge-case tests passed.");

// Fallback mode tests using existing evidence_assessments format

const fallbackPass = fuseV5({
  ml: { verdict: "SUPPORTS" },
  gpt: {
    verdict: "SUPPORTS",
    evidence_assessments: [
      { rank: 1, stance: "SUPPORTS" },
      { rank: 2, stance: "SUPPORTS" }
    ]
  },
  evidence,
  claimComponents: []
});
assert.equal(fallbackPass.verdict, "SUPPORTS");

const fallbackInsufficient = fuseV5({
  ml: { verdict: "SUPPORTS" },
  gpt: {
    verdict: "SUPPORTS",
    evidence_assessments: [
      { rank: 99, stance: "SUPPORTS" }
    ]
  },
  evidence,
  claimComponents: []
});
assert.equal(fallbackInsufficient.verdict, "NOT ENOUGH INFO");

const fallbackNEI = fuseV5({
  ml: { verdict: "REFUTES" },
  gpt: {
    verdict: "NOT ENOUGH INFO",
    evidence_assessments: []
  },
  evidence,
  claimComponents: []
});
assert.equal(fallbackNEI.verdict, "NOT ENOUGH INFO");

console.log("PASS: All 3 fallback tests passed.");
