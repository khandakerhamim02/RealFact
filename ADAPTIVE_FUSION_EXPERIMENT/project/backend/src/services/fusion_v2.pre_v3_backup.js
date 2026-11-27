const LABELS = ["SUPPORTS", "REFUTES", "NOT ENOUGH INFO"];

const WEIGHTS = {
  gpt: 0.50,
  ml: 0.30,
  evidence: 0.20
};

function normalizeProbabilities(probabilities = {}) {
  const values = LABELS.map(label => {
    const value = Number(probabilities[label]);
    return Number.isFinite(value) && value >= 0 ? value : 0;
  });

  const total = values.reduce((sum, value) => sum + value, 0);

  if (total <= 0) {
    return Object.fromEntries(LABELS.map(label => [label, 1 / 3]));
  }

  return Object.fromEntries(
    LABELS.map((label, index) => [label, values[index] / total])
  );
}

function getGptScores(gpt) {
  const confidence = Number(gpt.confidence);
  const verdict = gpt.verdict;

  if (!LABELS.includes(verdict) ||
      !Number.isFinite(confidence) ||
      confidence < 0 || confidence > 1) {
    throw new Error("Invalid GPT verdict or confidence.");
  }

  const remaining = (1 - confidence) / 2;

  return Object.fromEntries(
    LABELS.map(label => [
      label,
      label === verdict ? confidence : remaining
    ])
  );
}

function getEvidenceScores(gpt, evidence = []) {
  const assessments = Array.isArray(gpt.evidence_assessments)
    ? gpt.evidence_assessments
    : [];

  const validRanks = new Set(
    evidence.map(item => Number(item.rank)).filter(Number.isFinite)
  );

  const valid = assessments.filter(item =>
    validRanks.has(Number(item.rank)) &&
    ["SUPPORTS", "REFUTES", "IRRELEVANT", "UNCLEAR"]
      .includes(String(item.stance).toUpperCase())
  );

  const counts = {
    SUPPORTS: 0,
    REFUTES: 0,
    IRRELEVANT: 0,
    UNCLEAR: 0
  };

  for (const item of valid) {
    counts[String(item.stance).toUpperCase()]++;
  }

  const total = valid.length;

  if (total === 0) {
    return {
      scores: Object.fromEntries(LABELS.map(label => [label, 0.5])),
      assessmentCount: 0,
      counts
    };
  }

  return {
    scores: {
      SUPPORTS: (counts.SUPPORTS + 0.5 * (counts.IRRELEVANT + counts.UNCLEAR)) / total,
      REFUTES: (counts.REFUTES + 0.5 * (counts.IRRELEVANT + counts.UNCLEAR)) / total,
      "NOT ENOUGH INFO": 0.5
    },
    assessmentCount: total,
    counts
  };
}

export function fuseV2({ ml, gpt, evidence = [] }) {
  if (!ml || !gpt) {
    throw new Error("Both ML and GPT results are required.");
  }

  const mlScores = normalizeProbabilities(ml.probabilities);
  const gptScores = getGptScores(gpt);
  const evidenceResult = getEvidenceScores(gpt, evidence);

  const scores = {};

  for (const label of LABELS) {
    scores[label] =
      WEIGHTS.gpt * gptScores[label] +
      WEIGHTS.ml * mlScores[label] +
      WEIGHTS.evidence * evidenceResult.scores[label];
  }

  const ranked = LABELS
    .map(label => ({ label, score: scores[label] }))
    .sort((a, b) => b.score - a.score);

  const margin = ranked[0].score - ranked[1].score;

  let verdict = ranked[0].label;
  let rationale = "Weighted GPT-led evidence fusion selected the highest-scoring verdict.";

  if (margin < 0.05) {
    verdict = "NOT ENOUGH INFO";
    rationale = "The leading verdict scores were too close; fusion abstained.";
  }

  const evidenceCount = evidenceResult.assessmentCount;
  const matchingEvidenceCount =
    verdict === "SUPPORTS" ? evidenceResult.counts.SUPPORTS :
    verdict === "REFUTES" ? evidenceResult.counts.REFUTES : 0;

  const requiresReview =
    ml.predictedLabel !== gpt.verdict ||
    evidenceCount < 2 ||
    margin < 0.05 ||
    (verdict !== "NOT ENOUGH INFO" && matchingEvidenceCount === 0);

  return {
    verdict,
    rationale,
    requiresReview,
    method: "experimental_weighted_evidence_fusion_v2",
    weights: WEIGHTS,
    scores,
    scoreBreakdown: {
      gpt: gptScores,
      ml: mlScores,
      evidence: evidenceResult.scores
    },
    evidenceAssessmentCount: evidenceCount,
    evidenceAssessmentCounts: evidenceResult.counts,
    scoreMargin: margin,
    warning: "Experimental scoring method. Weights and decision rules require validation. GPT confidence is not a calibrated probability."
  };
}
