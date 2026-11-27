import json

path = "../python_service/fever_rank1_evaluation_300.jsonl"
pilot_path = "pilot_5_results.jsonl"

with open(path, encoding="utf-8") as f:
    dataset = {r["id"]: r for r in map(json.loads, f)}

with open(pilot_path, encoding="utf-8") as f:
    pilot = [json.loads(line) for line in f if line.strip()]

for row in pilot:
    source = dataset[row["id"]]
    evidence = source["api_response"]["evidence"]

    retrieved = {
        (e["page_id"], str(e["sentence_id"]))
        for e in evidence
    }

    gold_groups = source["gold_evidence"]
    hit = any(
        all(
            (item[2], str(item[3])) in retrieved
            for item in group
        )
        for group in gold_groups
    ) if gold_groups else False

    print(
        f"ID: {row['id']} | "
        f"Gold: {row['gold_label']} | "
        f"Gold evidence Hit@5: {hit}"
    )
