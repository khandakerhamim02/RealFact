from pathlib import Path

path = Path(r"..\python_service\app.py")
text = path.read_text(encoding="utf-8")

functions = [
    "def raw_tokens(",
    "def tokens(",
    "def fts_query(",
    "def extract_subject(",
    "def title_phrases("
]

for name in functions:
    start = text.find(name)

    print("\n" + "=" * 60)
    print(name)

    if start == -1:
        print("NOT FOUND")
        continue

    end = text.find("\ndef ", start + 5)
    if end == -1:
        end = len(text)

    print(text[start:end])

