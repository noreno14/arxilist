"""Generate a draft for humans. Pending decisions cannot pass validation."""
import json
from pathlib import Path
from evidence import decisions
from publish import score
from scout import load


def propose():
    config, extra, state = load("catalogue"),load("decisions"),load("discovery")
    known = decisions(config,extra)
    suggestions = []
    for row in state.get("repos",{}).values():
        name = row["name"]
        if row.get("missing") or row["archived"] or not row["software"] or name in config["rejected"]:
            continue
        for pid in row["papers"]:
            if (name.lower(),pid) in known:
                continue
            value,_,rules = score(row,pid,state.get("papers",{}).get(pid,{}))
            if value>=75 and ("official" in rules or "implementation" in rules):
                suggestions.append((value,name,pid))
    for value,name,pid in sorted(suggestions,reverse=True)[:12]:
        extra.append(dict(name=name,paper=pid,status="pending",score=value))
    if suggestions:
        Path("decisions.json").write_text(json.dumps(extra,indent=2)+"\n")


if __name__=="__main__":
    propose()
