import spacy

nlp = spacy.load("en_core_web_sm")
doc = nlp("Rio sequel released on April 11, 2012.")

print("Noun chunks:", [c.text for c in doc.noun_chunks])
print("Named entities:", [(e.text, e.label_) for e in doc.ents])
