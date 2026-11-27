import re
import app

def extract_subject_v2(claim):
    text = claim.strip().rstrip(".?!")

    patterns = [
        r"\b(?:orbits|revolves around|rotates around)\b",
        r"\b(?:freezes|boils|melts|evaporates)\b",
        r"\b(?:is|are|was|were|has|have|does|do)\b"
    ]

    for pattern in patterns:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            return text[:match.start()].strip().lower()

    return text.lower()

claims = [
    "The Earth orbits the Sun.",
    "Paris is the capital of France.",
    "Water freezes at zero degrees Celsius."
]

for claim in claims:
    subject = extract_subject_v2(claim)
    print("\nClaim:", claim)
    print("V1 Subject:", app.extract_subject(claim))
    print("V2 Subject:", subject)
    print("V2 Tokens:", app.tokens(subject))
