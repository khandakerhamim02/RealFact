import json

pilot_path = "pilot_30_v3_results.jsonl"
source_path = r"..\python_service\fever_rank1_evaluation_300.jsonl"

def load_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]

def flatten(items):
    result = []
    if isinstance(items, list):
        for item in items:
            if (
                isinstance(item, list)
                and len(item) >= 4
                and isinstance(item[2], str)
                and isinstance(item[3], (int, str))
            ):
                result.append((item[2], str(item[3])))
            else:
                result.extend(flatten(item))
    return result

pilot = load_jsonl(pilot_path)
source = load_jsonl(source_path)

source_by_id = {str(row["id"]): row for row in source}

page_hits = 0
exact_hits = 0
claims_with_gold = 0
total_gold = 0

print("Pilot claims:", len(pilot))

for item in pilot:
    cid = str(item["id"])
    original = source_by_id.get(cid)

    if original is None:
        print("MISSING SOURCE:", cid)
        continue

    gold_items = set(flatten(original.get("gold_evidence", [])))
    retrieved = original.get("api_response", {}).get("evidence", [])

    retrieved_pages = {
        str(e.get("page_id", ""))
        for e in retrieved
    }

    retrieved_exact = {
        (str(e.get("page_id", "")), str(e.get("sentence_id", "")))
        for e in retrieved
    }

    if gold_items:
        claims_with_gold += 1
        total_gold += len(gold_items)

        if any(page in retrieved_pages for page, _ in gold_items):
            page_hits += 1

        if any(g in retrieved_exact for g in gold_items):
            exact_hits += 1

    print(
        f"ID {cid} | Gold evidence={len(gold_items)} | "
        f"Gold page found={'YES' if any(p in retrieved_pages for p, _ in gold_items) else 'NO'} | "
        f"Exact sentence found={'YES' if any(g in retrieved_exact for g in gold_items) else 'NO'}"
    )

print("\n" + "=" * 55)
print("Claims with gold evidence:", claims_with_gold)
print("Gold evidence items:", total_gold)
print(
    "Claims with at least one gold page in existing Top-5:",
    page_hits, "/", claims_with_gold
)
print(
    "Claims with at least one exact gold sentence in existing Top-5:",
    exact_hits, "/", claims_with_gold
)
print("Note: Claim-level coverage, not full evidence recall.")
