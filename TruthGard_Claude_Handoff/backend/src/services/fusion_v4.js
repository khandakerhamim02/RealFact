export function fuseV4({ ml, gpt, evidence = [] }) {
  const valid = ["SUPPORTS", "REFUTES", "NOT ENOUGH INFO"];
  const allowedStances = ["SUPPORTS", "REFUTES", "IRRELEVANT", "UNCLEAR"];

  const mlVerdict = valid.includes(ml?.predictedLabel ?? ml?.verdict)
    ? (ml?.predictedLabel ?? ml?.verdict)
    : "NOT ENOUGH INFO";

  const gptVerdict = valid.includes(gpt?.verdict)
    ? gpt.verdict
    : "NOT ENOUGH INFO";

  const assessments = Array.isArray(gpt?.evidence_assessments)
    ? gpt.evidence_assessments
    : [];

  const evidenceRanks = new Set(evidence.map(item => Number(item.rank)));

  const validAssessments = assessments.filter(item =>
    evidenceRanks.has(Number(item.rank)) &&
    allowedStances.includes(item.stance)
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

  let verdict = "NOT ENOUGH INFO";
  let reason = "GPT found insufficient evidence";

  if (gptVerdict !== "NOT ENOUGH INFO") {
    if (coverage < 0.6 || relevant === 0) {
      reason = "Insufficient evidence assessment coverage";
    } else if (matching === 0) {
      reason = "Evidence assessments do not support GPT verdict";
    } else {
      verdict = gptVerdict;
      reason = "GPT decision passed evidence assessment gate";
    }
  }

  return {
    verdict,
    method: "gpt_priority_evidence_gated_fusion_v4",
    requiresReview: mlConflict || verdict === "NOT ENOUGH INFO",
    reason,
    diagnostics: {
      mlVerdict,
      gptVerdict,
      mlConflict,
      validAssessments: validAssessments.length,
      evidenceCount: evidence.length,
      matchingAssessments: matching,
      relevantAssessments: relevant,
      assessmentCoverage: coverage
    },
    warning: "Experimental GPT-priority rule. Requires independent validation; not a calibrated probability."
  };
}
