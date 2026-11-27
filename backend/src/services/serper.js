import { config } from "../config.js";

function normalizeUrl(rawUrl) {
  if (!rawUrl || typeof rawUrl !== "string") return "";
  try {
    const u = new URL(rawUrl.trim());
    u.hash = "";
    return u.toString().replace(/\/$/, "");
  } catch {
    return rawUrl.trim();
  }
}

function buildSearchQuery(claim) {
  const lines = String(claim || "")
    .split(/\r?\n/)
    .map(l => l.replace(/[“”"]/g, "").trim())
    .filter(l => l.length >= 15 && !/^(published|updated|share|tap here|governance|star online)/i.test(l));

  const candidate = lines.slice(0, 2).join(" ") || String(claim || "").replace(/\s+/g, " ").trim();
  return candidate.slice(0, 180).trim();
}

export async function searchSerper({ claim, topK = config.serperTopK }) {
  if (!config.serperApiKey) {
    return {
      enabled: false,
      status: "disabled_missing_key",
      error: "SERPER_API_KEY is not configured in backend/.env",
      retrievedAt: null,
      items: []
    };
  }

  const retrievedAt = new Date().toISOString();
  const limit = Math.min(10, Math.max(1, Number(topK) || 6));
  const searchQuery = buildSearchQuery(claim);

  const headers = {
    "X-API-KEY": config.serperApiKey,
    "Content-Type": "application/json"
  };

  try {
    const [newsRes, webRes] = await Promise.allSettled([
      fetch("https://google.serper.dev/news", {
        method: "POST",
        headers,
        body: JSON.stringify({ q: searchQuery, num: limit }),
        signal: AbortSignal.timeout(config.serperTimeoutMs)
      }),
      fetch("https://google.serper.dev/search", {
        method: "POST",
        headers,
        body: JSON.stringify({ q: searchQuery, num: limit }),
        signal: AbortSignal.timeout(config.serperTimeoutMs)
      })
    ]);

    const newsBody = newsRes.status === "fulfilled" && newsRes.value.ok
      ? await newsRes.value.json().catch(() => ({}))
      : {};
    const webBody = webRes.status === "fulfilled" && webRes.value.ok
      ? await webRes.value.json().catch(() => ({}))
      : {};

    const rawItems = [];

    if (Array.isArray(newsBody.news)) {
      for (const entry of newsBody.news) {
        rawItems.push({
          title: entry.title || "Live News Result",
          snippet: entry.snippet || "",
          link: entry.link || "",
          date: entry.date ? ` (${entry.date}${entry.source ? ` - ${entry.source}` : ""})` : ""
        });
      }
    }

    if (webBody.knowledgeGraph && (webBody.knowledgeGraph.description || webBody.knowledgeGraph.title)) {
      const kg = webBody.knowledgeGraph;
      const attrs = kg.attributes ? Object.entries(kg.attributes).map(([k, v]) => `${k}: ${v}`).join("; ") : "";
      rawItems.push({
        title: `${kg.title || "Google Knowledge Graph"}${kg.type ? ` (${kg.type})` : ""}`,
        snippet: [kg.description, attrs].filter(Boolean).join(" | "),
        link: kg.descriptionLink || kg.website || "",
        date: ""
      });
    }

    if (webBody.answerBox && (webBody.answerBox.snippet || webBody.answerBox.answer)) {
      rawItems.push({
        title: webBody.answerBox.title || "Google Answer Box",
        snippet: webBody.answerBox.snippet || webBody.answerBox.answer || "",
        link: webBody.answerBox.link || "",
        date: ""
      });
    }

    if (Array.isArray(webBody.organic)) {
      for (const entry of webBody.organic) {
        rawItems.push({
          title: entry.title || "Web Search Result",
          snippet: entry.snippet || "",
          link: entry.link || "",
          date: entry.date ? ` (${entry.date})` : ""
        });
      }
    }

    const seenUrls = new Set();
    const seenTexts = new Set();
    const items = [];

    for (const entry of rawItems) {
      const baseText = String(entry.snippet || "").replace(/\s+/g, " ").trim();
      if (!baseText) continue;

      const text = `${baseText}${entry.date || ""}`;
      const url = normalizeUrl(entry.link);
      const textKey = baseText.toLowerCase();

      if ((url && seenUrls.has(url)) || seenTexts.has(textKey)) continue;
      if (url) seenUrls.add(url);
      seenTexts.add(textKey);

      items.push({
        page_title: String(entry.title || "Live Web Result").trim(),
        evidence: text,
        url: url || null,
        source_type: "live_web_serper",
        retrieval_source: "serper_live_search",
        retrieved_at: retrievedAt,
        is_snippet_only: true
      });

      if (items.length >= limit) break;
    }

    return {
      enabled: true,
      status: items.length > 0 ? "ok" : "empty",
      queryUsed: searchQuery,
      error: null,
      retrievedAt,
      items
    };
  } catch (err) {
    return {
      enabled: true,
      status: "error",
      queryUsed: searchQuery,
      error: err?.message || "Serper request failed",
      retrievedAt,
      items: []
    };
  }
}



