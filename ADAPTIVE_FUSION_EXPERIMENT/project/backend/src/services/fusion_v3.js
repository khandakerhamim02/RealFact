function normalizeProbabilities(probabilities = {}) {
  const labels = ["SUPPORTS", "REFUTES", "NOT ENOUGH INFO"];
  const values = labels.map(label => Math.max(0, Number(probabilities[label] ?? 0)));
  const total = values.reduce((sum, value) => sum + value, 0);

  if (total === 0) {
    return { SUPPORTS: 0, REFUTES: 0, "NOT ENOUGH INFO": 1 };
  }

  return Object.fromEntries(
    labels.map((label, index) => [label, values[index] / total])
  );
}

export function fuseV3({ ml, gpt, evidence = [] }) {
  const valid = ["SUPPORTS", "REFUTES", "NOT ENOUGH INFO"];

  const mlScores = normalizeProbabilities(ml?.probabilities);
  const mlPrediction = ml?.predictedLabel ?? ml?.verdict;
  const mlVerdict = valid.includes(mlPrediction)
    ? mlPrediction
    : "NOT ENOUGH INFO";

  const gptVerdict = valid.includes(gpt?.verdict)
    ? gpt.verdict
    : "NOT ENOUGH INFO";

  const assessments = Array.isArray(gpt?.evidence_assessments)
    ? gpt.evidence_assessments
    : [];

  const evidenceByRank = new Map(
    evidence.map(item => [Number(item.rank), item])
  );

  const validAssessments = assessments.filter(item =>
    evidenceByRank.has(Number(item.rank)) &&
    ["SUPPORTS", "REFUTES", "IRRELEVANT", "UNCLEAR"].includes(item.stance)
  );

  const matching = validAssessments.filter(item =>
    item.stance === gptVerdict
  ).length;

  const relevant = validAssessments.filter(item =>
    item.stance === "SUPPORTS" || item.stance === "REFUTES"
  ).length;

  const coverage = evidence.length
    ? validAssessments.length / evidence.length
    : 0;

  const mlConflict =
    mlVerdict !== "NOT ENOUGH INFO" &&
    gptVerdict !== "NOT ENOUGH INFO" &&
    mlVerdict !== gptVerdict;

  let verdict = gptVerdict;
  let reason = "GPT-led decision";

  if (gptVerdict === "NOT ENOUGH INFO") {
    verdict = "NOT ENOUGH INFO";
    reason = "GPT found insufficient evidence";
  } else if (coverage < 0.6 || relevant === 0) {
    verdict = "NOT ENOUGH INFO";
    reason = "Insufficient evidence assessment coverage";
  } else if (matching === 0) {
    verdict = "NOT ENOUGH INFO";
    reason = "Evidence assessments do not support GPT verdict";
  } else if (mlConflict) {
    verdict = "NOT ENOUGH INFO";
    reason = "GPT and ML disagree; human review recommended";
  }

  return {
    verdict,
    method: "gpt_led_evidence_aware_fusion_v3",
    requiresReview: mlConflict || verdict === "NOT ENOUGH INFO",
    reason,
    diagnostics: {
      mlVerdict,
      gptVerdict,
      validAssessments: validAssessments.length,
      evidenceCount: evidence.length,
      matchingAssessments: matching,
      relevantAssessments: relevant,
      assessmentCoverage: coverage
    },
    warning: "Experimental fusion rule. Requires validation; not a calibrated probability." 
  };
}