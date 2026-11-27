from pathlib import Path

path = Path(r"..\python_service\app.py")
text = path.read_text(encoding="utf-8")

start = text.find("def retrieve(")

if start == -1:
    print("ERROR: retrieve() not found")
else:
    end = text.find("\ndef ", start + 5)
    if end == -1:
        end = len(text)

    print("ACTIVE FILE:", path.resolve())
    print("FUNCTION: retrieve()")
    print("=" * 70)
    print(text[start:end])
