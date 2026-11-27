from pathlib import Path

path = Path(r"..\python_service\app.py")
text = path.read_text(encoding="utf-8")

for name in ["def model(", "def nli("]:
    start = text.find(name)

    print("\n" + "=" * 65)
    print(name)

    if start == -1:
        print("NOT FOUND")
        continue

    end = text.find("\ndef ", start + 5)
    if end == -1:
        end = len(text)

    print(text[start:end])

