const VALID_VERDICTS = ["SUPPORTS", "REFUTES", "NOT ENOUGH INFO"];
const VALID_STANCES = ["SUPPORTS", "REFUTES"];

function getVerdict(value) {
  return VALID_VERDICTS.includes(value) ? value : "NOT ENOUGH INFO";
}

export function fuseV5({
  ml,
  gpt,
  evidence = [],
  claimComponents = []
}) {
  const mlVerdict = getVerdict(ml?.predictedLabel ?? ml?.verdict);
  const gptVerdict = getVerdict(gpt?.verdict);

  const evidenceRanks = new Set(
    evidence.map(item => Number(item.rank)).filter(Number.isFinite)
  );

  const mlConflict =
    mlVerdict !== "NOT ENOUGH INFO" &&
    gptVerdict !== "NOT ENOUGH INFO" &&
    mlVerdict !== gptVerdict;

  // Component-level verification
  if (Array.isArray(claimComponents) && claimComponents.length > 0) {
    const assessments = Array.isArray(gpt?.component_assessments)
      ? gpt.component_assessments
      : [];

    const componentResults = claimComponents.map(component => {
      const componentId = String(component.id);

      if (component.entityResolved === false) {
        return { componentId, verdict: "NOT ENOUGH INFO", reason: "Entity unresolved" };
      }

      const valid = assessments.filter(item =>
        String(item.componentId) === componentId &&
        VALID_STANCES.includes(item.stance) &&
        Array.isArray(item.evidenceRanks) &&
        item.evidenceRanks.some(rank => evidenceRanks.has(Number(rank)))
      );

      const stances = [...new Set(valid.map(item => item.stance))];

      if (stances.length !== 1) {
        return {
          componentId,
          verdict: "NOT ENOUGH INFO",
          reason: valid.length === 0
            ? "No evidence-linked assessment"
            : "Conflicting component assessments"
        };
      }

      return {
        componentId,
        verdict: stances[0],
        reason: "Evidence-linked component assessment"
      };
    });

    const hasRefutedComponent = componentResults.some(
      item => item.verdict === "REFUTES"
    );

    const allSupported = componentResults.every(
      item => item.verdict === "SUPPORTS"
    );

    let verdict = "NOT ENOUGH INFO";
    let reason = "At least one claim component remains unresolved";

    if (hasRefutedComponent) {
      verdict = "REFUTES";
      reason = "At least one claim component is evidence-supported as refuted";
    } else if (allSupported) {
      verdict = "SUPPORTS";
      reason = "All claim components are evidence-supported";
    }

    return {
      verdict,
      method: "component_evidence_fusion_v5",
      requiresReview: verdict === "NOT ENOUGH INFO" || mlConflict,
      reason,
      diagnostics: {
        mlVerdict,
        gptVerdict,
        mlConflict,
        componentCount: claimComponents.length,
        componentResults
      },
      warning: "Experimental rule. Requires independent validation."
    };
  }

  // Whole-claim fallback when component assessments are unavailable
  const assessments = Array.isArray(gpt?.evidence_assessments)
    ? gpt.evidence_assessments
    : [];

  const validAssessments = assessments.filter(item =>
    evidenceRanks.has(Number(item.rank)) &&
    [...VALID_STANCES, "IRRELEVANT", "UNCLEAR"].includes(item.stance)
  );

  const relevant = validAssessments.filter(item =>
    VALID_STANCES.includes(item.stance)
  );

  const matching = relevant.filter(item =>
    item.stance === gptVerdict
  );

  const coverage = evidence.length > 0
    ? validAssessments.length / evidence.length
    : 0;

  let verdict = "NOT ENOUGH INFO";
  let reason = "Insufficient evidence assessment";

  if (
    gptVerdict !== "NOT ENOUGH INFO" &&
    coverage >= 0.6 &&
    relevant.length > 0 &&
    matching.length > 0
  ) {
    verdict = gptVerdict;
    reason = "Whole-claim verdict passed evidence gate";
  }

  return {
    verdict,
    method: "whole_claim_evidence_fallback_v5",
    requiresReview: verdict === "NOT ENOUGH INFO" || mlConflict,
    reason,
    diagnostics: {
      mlVerdict,
      gptVerdict,
      mlConflict,
      evidenceCount: evidence.length,
      validAssessments: validAssessments.length,
      relevantAssessments: relevant.length,
      matchingAssessments: matching.length,
      assessmentCoverage: coverage
    },
    warning: "Fallback mode: claim decomposition was not available. Experimental rule."
  };
}
