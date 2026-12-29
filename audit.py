"""Replay draft eligibility without using review outcomes as inputs."""
from collections import Counter
from publish import eligible, score
from scout import load


def audit():
    state=load("discovery")
    base={(c["name"],c["paper"]) for c in load("calibration")}
    groups={"original":Counter(),"additional":Counter()}
    for item in load("decisions"):
        n,p=item["name"],item["paper"]
        row=state["repos"].get(state["ids"].get(n.lower()))
        group=groups["original" if (n,p) in base else "additional"]
        if not row or p not in row["papers"] or row.get("archived") or row.get("missing"):
            group["unavailable"]+=1
            continue
        v,_,rules=score(row,p,state.get("papers",{}).get(p,{}))
        group[("draft " if eligible(v,rules) else "queue ")+item["status"]]+=1
    return groups


if __name__=="__main__":
    for name,counts in audit().items():
        print(name,dict(counts))
