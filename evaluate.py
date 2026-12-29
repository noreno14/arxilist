"""Offline semantic triage experiment. Never writes editorial decisions."""
import argparse
import json
from collections import Counter
from pathlib import Path
from evidence import TYPES


def evaluate(rows, vectors):
    train = [i for i,r in enumerate(rows) if r["split"]=="train"]
    test = [i for i,r in enumerate(rows) if r["split"]=="test"]
    if not train or not test or len(train)+len(test)!=len(rows) or len(rows)!=len(vectors):
        raise ValueError("Both train and test splits required")
    for field in ("name","paper"):
        if {rows[i][field].lower() for i in train} & {rows[i][field].lower() for i in test}:
            raise ValueError("Overlapping "+field)
    gold, predicted, correct = Counter(), Counter(), Counter()
    for i in test:
        nearest = max(train,key=lambda j:sum(x*y for x,y in zip(vectors[i],vectors[j],strict=True)))
        label, guess = rows[i]["label"], rows[nearest]["label"]
        gold[label]+=1
        predicted[guess]+=1
        correct[label]+=int(label==guess)
    return {k:dict(support=gold[k],predictions=predicted[k],
                   precision=correct[k]/predicted[k] if predicted[k] else None,
                   recall=correct[k]/gold[k] if gold[k] else None)
            for k in sorted(set(gold)|set(predicted))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("labels",type=Path)
    parser.add_argument("model",type=Path)
    args = parser.parse_args()
    rows = json.loads(args.labels.read_text())
    for r in rows:
        if r["label"] not in TYPES+["unrelated"] or not r["context"].strip():
            raise ValueError("Invalid reviewed example")
    from sentence_transformers import SentenceTransformer
    encoder = SentenceTransformer(str(args.model.resolve(strict=True)),local_files_only=True,
                                  trust_remote_code=False,model_kwargs={"use_safetensors":True})
    vectors = encoder.encode([r["context"] for r in rows],normalize_embeddings=True)
    print(json.dumps(evaluate(rows,vectors.tolist()),indent=2))


if __name__=="__main__":
    main()
