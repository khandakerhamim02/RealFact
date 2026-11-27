import { Router } from "express";
import { z } from "zod";
import { config } from "../config.js";
import { searchSerper } from "../services/serper.js";
import { gptReason } from "../services/gpt.js";
import { fuseV5 } from "../services/fusion_v5.js";

const router = Router();

router.post("/", async (req, res, next) => {
  try {
    const parsed = z.object({
      claim: z.string().trim().min(8).max(config.maxClaimChars),
      topK: z.number().int().min(1).max(10).optional().default(5),
      useLiveSearch: z.boolean().optional().default(true)
    }).safeParse(req.body);

    if (!parsed.success) {
      return res.status(400).json({
        error: "Invalid request",
        details: parsed.error.flatten()
      });
    }

    const { claim, topK, useLiveSearch } = parsed.data;

    const serperResult = useLiveSearch
      ? await searchSerper({ claim, topK: 6 })
      : {
          enabled: false,
          status: "disabled_by_request",
          error: null,
          retrievedAt: null,
          items: []
        };

    // Python-এ top_k: 5 পাঠানো হচ্ছে যাতে NLI স্কোরিংয়ের সময় কোনো Serper আইটেম বাদ না পড়ে
    const py = await fetch(`${config.pythonUrl}/analyze`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        claim,
        top_k: 5,
        external_evidence: serperResult.items
      }),
      signal: AbortSignal.timeout(180000)
    });

    const data = await py.json().catch(() => ({}));

    if (!py.ok) {
      const e = new Error(data.detail || "Python service failed");
      e.status = 502;
      throw e;
    }

    let finalEvidence = Array.isArray(data.evidence) ? data.evidence : [];
    if (useLiveSearch && serperResult.items.length > 0) {
      const liveUrls = new Set(serperResult.items.map(i => i.url).filter(Boolean));
      const liveTitles = new Set(serperResult.items.map(i => i.page_title.toLowerCase()));

      const liveMatched = finalEvidence.filter(
        item =>
          item.source_type === "live_web_serper" ||
          (item.url && liveUrls.has(item.url)) ||
          liveTitles.has(String(item.page_title || "").toLowerCase())
      ).map(item => ({ ...item, source_type: "live_web_serper" }));

      const wikiOthers = finalEvidence.filter(
        item => !liveMatched.includes(item)
      );

      finalEvidence = [...liveMatched, ...wikiOthers]
        .slice(0, topK)
        .map((item, idx) => ({ ...item, rank: idx + 1 }));
    } else {
      finalEvidence = finalEvidence.slice(0, topK).map((item, idx) => ({ ...item, rank: idx + 1 }));
    }

    const retrievalDiagnostics = {
      liveSearch: {
        provider: "serper.dev (news + web)",
        enabled: serperResult.enabled,
        status: serperResult.status,
        queryUsed: serperResult.queryUsed || claim,
        error: serperResult.error,
        retrievedAt: serperResult.retrievedAt,
        retrievedCount: serperResult.items.length
      },
      totalMergedEvidence: finalEvidence.length,
      wikipediaCount: finalEvidence.filter(item => item.source_type === "wikipedia_bm25").length,
      liveWebCount: finalEvidence.filter(item => item.source_type === "live_web_serper").length
    };

    if (!finalEvidence.length) {
      return res.json({
        claim,
        verdict: "NOT ENOUGH INFO",
        message: "No evidence retrieved from Wikipedia BM25 or live web search; GPT was not called.",
        evidence: [],
        retrieval: retrievalDiagnostics
      });
    }

    const gpt = await gptReason({ claim, evidence: finalEvidence });

    const fusion = fuseV5({
      ml: data.ml,
      gpt,
      evidence: finalEvidence
    });

    res.json({
      claim,
      verdict: fusion.verdict,
      explanation: gpt.explanation,
      evidence: finalEvidence,
      ml: data.ml,
      gpt,
      fusion,
      retrieval: retrievalDiagnostics,
      disclaimer: "Research prototype. Live search items are search snippets, not full articles. Automated verdicts can be wrong; inspect evidence and diagnostics."
    });

  } catch (e) {
    next(e);
  }
});

export default router;

