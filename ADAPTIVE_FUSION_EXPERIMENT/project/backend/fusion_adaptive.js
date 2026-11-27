const VALID = new Set(["SUPPORTS", "REFUTES", "NOT ENOUGH INFO"]);
const RELEVANT = new Set(["SUPPORTS", "REFUTES"]);

export function fuseAdaptive({ gpt, evidence = [] }) {
  const gptVerdict = VALID.has(gpt?.verdict) ? gpt.verdict : "NOT ENOUGH INFO";
  const assessments = Array.isArray(gpt?.evidence_assessments)
    ? gpt.evidence_assessments
    : [];

  const byRank = new Map(evidence.map(item => [Number(item.rank), item]));
  const valid = assessments.filter(item =>
    byRank.has(Number(item.rank)) &&
    ["SUPPORTS", "REFUTES", "IRRELEVANT", "UNCLEAR"].includes(
      String(item.stance).toUpperCase()
    )
  );

  const relevant = valid.filter(item =>
    RELEVANT.has(String(item.stance).toUpperCase())
  );

  const coverage = evidence.length ? valid.length / evidence.length : 0;

  if (!evidence.length || gptVerdict === "NOT ENOUGH INFO") {
    return {
      verdict: "NOT ENOUGH INFO",
      method: "adaptive_evidence_nli_gate_v1",
      requiresReview: true,
      reason: "No usable evidence or GPT returned insufficient information",
      diagnostics: { evidenceCount: evidence.length, assessmentCoverage: coverage }
    };
  }

  if (coverage < 0.6 || relevant.length === 0) {
    return {
      verdict: "NOT ENOUGH INFO",
      method: "adaptive_evidence_nli_gate_v1",
      requiresReview: true,
      reason: "Insufficient evidence-assessment coverage or no relevant evidence",
      diagnostics: {
        evidenceCount: evidence.length,
        validAssessments: valid.length,
        relevantAssessments: relevant.length,
        assessmentCoverage: coverage
      }
    };
  }

  const matching = relevant.filter(item =>
    String(item.stance).toUpperCase() === gptVerdict
  ).length;
  const stanceAlignment = matching / relevant.length;

  const targetScores = [];
  const opposingScores = [];

  for (const assessment of relevant) {
    const item = byRank.get(Number(assessment.rank));
    const probs = item?.nli_probabilities || {};
    const target = Number(probs[gptVerdict]);
    const oppositeLabel = gptVerdict === "SUPPORTS" ? "REFUTES" : "SUPPORTS";
    const opposite = Number(probs[oppositeLabel]);

    if (Number.isFinite(target) && Number.isFinite(opposite)) {
      targetScores.push(target);
      opposingScores.push(opposite);
    }
  }

  const meanTargetNli = targetScores.length
    ? targetScores.reduce((a, b) => a + b, 0) / targetScores.length
    : null;
  const meanOpposingNli = opposingScores.length
    ? opposingScores.reduce((a, b) => a + b, 0) / opposingScores.length
    : null;

  let verdict = gptVerdict;
  let reason = "GPT verdict retained; evidence assessments and per-item NLI do not show a strong contradiction";

  if (stanceAlignment < 0.6) {
    verdict = "NOT ENOUGH INFO";
    reason = "Evidence stances do not sufficiently align with GPT verdict";
  } else if (
    meanOpposingNli !== null &&
    meanTargetNli !== null &&
    meanOpposingNli >= 0.65 &&
    meanOpposingNli > meanTargetNli
  ) {
    verdict = "NOT ENOUGH INFO";
    reason = "Per-evidence NLI strongly opposes GPT verdict; human review recommended";
  }

  return {
    verdict,
    method: "adaptive_evidence_nli_gate_v1",
    requiresReview: verdict === "NOT ENOUGH INFO",
    reason,
    diagnostics: {
      gptVerdict,
      evidenceCount: evidence.length,
      validAssessments: valid.length,
      relevantAssessments: relevant.length,
      assessmentCoverage: Number(coverage.toFixed(4)),
      stanceAlignment: Number(stanceAlignment.toFixed(4)),
      meanTargetNli: meanTargetNli === null ? null : Number(meanTargetNli.toFixed(4)),
      meanOpposingNli: meanOpposingNli === null ? null : Number(meanOpposingNli.toFixed(4))
    },
    warning: "Exploratory rule-based gate; thresholds are heuristic and not calibrated."
  };
}
