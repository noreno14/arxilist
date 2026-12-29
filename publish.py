"""Generate review, analytics and an offline catalogue from local snapshots."""
import datetime as dt
import statistics
import json
import re
from collections import Counter
from pathlib import Path
from urllib.parse import quote

from evidence import decisions
from refresh import bar
from scout import load


TITLES = load("titles")


def score(row, pid, meta):
    evidence = [(p,e["evidence"][pid]) for p,e in row["cache"].items() if pid in e["evidence"]]
    path, best = max(evidence,key=lambda x:sum(x[1]["rules"].values()))
    rules = best["rules"].copy()
    if row["tests"]:
        rules["test_or_benchmark"] = 10
    if row["name"].lower() in [n.lower() for n in meta.get("links",[])]:
        rules["backlink"] = 25
    name = re.sub("[^a-z0-9]","",row["name"].split("/")[-1].lower())
    title = meta.get("title") or TITLES.get(pid,"")
    if len(name)>3 and name in re.sub("[^a-z0-9]","",title.lower()):
        rules["title"] = 20
    context = best["context"]
    label = re.search(r"\[([^\[\]]{2,110})\]\(https?://(?:www\.)?arxiv\.org/(?:abs|pdf|html)/"+re.escape(pid)+r"\b",context,re.I)
    if row["software"]:
        if "implementation" in rules and "official" not in rules:
            rules["implementation_with_code"] = 50
        if re.search(r"white paper|our (?:research )?paper|paper (?:for|describing) this",context,re.I):
            rules["project_paper"] = 65
        if "structured" in rules and ("title" in rules or re.search(r"please cite|cite (?:us|this)",context,re.I)):
            rules["project_citation"] = 50
        if label and re.search(r"supported (?:algorithms|methods|models)|algorithms supported|implemented methods",best.get("section",""),re.I):
            rules["supported_method"] = 75
            brand = title.partition(":")[0]
            if ":" in title and re.fullmatch(r"[A-Za-z0-9-]{4,}",brand) and brand.lower() not in label[1].lower():
                rules["check_method_name"] = -65
        if "official" in rules:
            rules["official"] = max(35,75-sum(v for k,v in rules.items() if k!="official" and v>0))
        # Bind evidence to this link, not a second paper elsewhere in the snippet.
        before, _, after = context.partition(pid)
        prefix = before[-140:]
        if re.search(r"\]\((?!https?://)[\w./-]+\.(?:py|cpp|rs|cu)\),?\s*\[paper\]\(https?://arxiv\.org/abs/$",prefix,re.I):
            rules["linked_source"] = 75
        if re.search(r"\[code\]\(\./[^)]+\)\s*\|\s*\[[^]]+\]\(https?://arxiv.org/abs/$",prefix,re.I):
            rules["linked_source"] = 75
        if path.lower().startswith("readme") and "prominent" in rules:
            if re.search(r"(?:img\.shields\.io/.*(?:paper|arxiv)|\[\[?paper\]?\]\(https?://arxiv\.org/\w+/$|\[!\[arxiv)",prefix,re.I):
                rules["paper_badge"] = 65
        if path.lower().startswith("readme") and "structured" in rules and len(row.get("papers",[]))==1:
            rules["single_project_citation"] = 60
        if re.search(r"## News|\|(?:arXiv|ICLR) \[paper\]|sample input|paper examples|similar to the approach of|thrilled to announce|reported by authors|congratulations!",prefix,re.I):
            rules["indirect_reference"] = -60
    total = sum(rules.values())
    if not row["software"] or any(v<0 for v in rules.values()):
        total = min(total,49)
    return max(0,min(100,total)),path,rules


def eligible(value,rules):
    return value>=75 and bool(set(rules)&{"official","implementation","project_paper","project_citation","supported_method","linked_source","paper_badge","single_project_citation"})


def site(items):
    data = json.dumps(items,ensure_ascii=False).replace("<",r"\u003c")
    template = Path("site.html").read_text()
    Path("index.html").write_text(template.replace("/*DATA*/",data))


def publish(readme, review, config, baseline):
    s = load("discovery")
    pairs = decisions(config, load("decisions"))
    approved = [v for v in pairs.values() if v["status"]=="approved"]
    rejected = {n.lower() for n in config["rejected"]}
    items = sorted(approved,key=lambda v:(v["category"],v["name"].lower()))
    site(items)
    extra = []
    for v in items:
        n,p = v["name"],v["paper"]
        if config["approved"].get(n,{}).get("paper") != p:
            status = " *(archived)*" if v.get("maintenance") else ""
            proof = f" [Source](https://github.com/{n}/blob/HEAD/{quote(v['evidence'])})" if v.get("evidence") else ""
            extra.append(f"| {v['category']} | [{n}](https://github.com/{n}){status} | {v['summary']}{proof} | [{p}](https://arxiv.org/abs/{p}) |")
            row = s.get("repos",{}).get(s.get("ids",{}).get(n.lower()),baseline["repos"].get(n,{}))
            if p not in row.get("papers",[]) or row.get("missing") or row.get("archived"):
                review += f"\n- Recheck {n} ({p}) — missing, archived or citation changed.\n"
    if extra:
        readme = readme.replace("\n\n## Maintenance","\n"+"\n".join(extra)+"\n\n## Maintenance")
    readme = readme.replace("# arxilist\n","# arxilist\n\n[Browse catalogue](https://noreno14.github.io/arxilist/) · [Roadmap](ROADMAP.md) · [Analytics](ANALYTICS.md) · [Discovery](DISCOVERY.md) · [Offline viewer](index.html)\n")
    readme = readme.replace("## Maintenance ·","## HKUDS baseline ·")
    queue, alerts = [], []
    sources = {}
    meta = s.get("papers",{})
    lags = []
    for k,row in s.get("repos",{}).items():
        n = row["name"]
        source = row["source"]
        stats = sources.setdefault(source,Counter())
        stats["repos"] += 1
        if row.get("missing") or row["archived"]:
            alerts.append(n)
            continue
        if n.lower() in rejected:
            continue
        for pid in row["papers"]:
            stats["pairs"] += 1
            decision = pairs.get((n.lower(),pid))
            if decision and decision["status"]=="approved" and row.get("created") and meta.get(pid,{}).get("published"):
                lags.append((dt.date.fromisoformat(row["created"][:10])-dt.date.fromisoformat(meta[pid]["published"])).days)
            if decision:
                stats[decision["status"]] += 1
                continue
            value,path,rules = score(row,pid,meta.get(pid,{}))
            url = f"https://github.com/{n}/blob/{quote(row['branch'],safe='')}/{quote(path)}"
            age = (dt.date.today()-dt.date.fromisoformat(row["first"])).days
            health = max(0,100-(dt.date.today()-dt.date.fromisoformat(row["push"][:10])).days//4)
            marker = "verify code" if not row["software"] else "review"
            queue.append((value,f"| {value} | [{n}]({url}) | [{pid}](https://arxiv.org/abs/{pid}) | {marker} | {row['maturity']} | {health} | {age} | {', '.join(rules)} |"))
    q = ["# Discovery", "", "Scores prioritize inspection. Confirm visible attribution and usable software before approving. Age is days since first inspection. See [policy](CONTRIBUTING.md).","","| Score | Evidence | Paper | Action | Maturity | Activity | Age | Signals |","|---:|---|---|---|---:|---:|---:|---|"]
    q.extend(line for _,line in sorted(queue,reverse=True))
    q.extend(["","## Archived or unavailable","",*("- "+n for n in alerts)])
    Path("DISCOVERY.md").write_text("\n".join(q)+"\n")
    review += f"\n[Cross-source queue ({len(queue)} pairs)](DISCOVERY.md)\n"
    counts = Counter(v["paper"] for v in items)
    areas = Counter(v["category"] for v in items)
    history = s.get("history",[])
    stats = ["# Catalogue analytics","",f"{len(set(v['name'].lower() for v in items))} projects · {len(items)} approved pairs · {len(counts)} distinct papers","",
             "~~~text",*(bar(a,c,len(items)) for a,c in areas.most_common()),"~~~","","## Discovery","",
             f"{len(queue)} pending pairs · {len(s.get('pending',{}))} repos awaiting inspection · {len(s.get('blocked',[]))} unresolved search windows","",
             "| Source | Inspected | Pairs | Approved | Rejected |","|---|---:|---:|---:|---:|"]
    for source,c in sorted(sources.items()):
        stats.append(f"| {source} | {c['repos']} | {c['pairs']} | {c['approved']} | {c['rejected']} |")
    stats.extend(["","## Recent runs","","| UTC day | Job | GitHub calls | Inventory | Matches | Backlog |","|---|---|---:|---:|---:|---:|"])
    stats.extend("| {day} | {mode} | {requests} | {scanned} | {matches} | {queued} |".format(**h) for h in history[-30:])
    stats.extend(["","## Papers with multiple projects",""])
    stats.extend(f"- [{p}](https://arxiv.org/abs/{p}) · {c}" for p,c in counts.most_common() if c>1)
    calls = sum(h["requests"] for h in history)
    accepted = sum(c["approved"] for c in sources.values())
    rejected_count = sum(c["rejected"] for c in sources.values())
    total = accepted+rejected_count
    stats.extend(["","## Cross-source quality","",
                  f"- GitHub calls per active approval: {calls/accepted:.1f} ({calls}/{accepted})" if accepted else "- GitHub calls per approval pending the first reviewed discovery.",
                  f"- Rejected among reviewed pairs: {rejected_count}/{total}" if total else "- No discovery decisions yet.",
                  f"- Median repository creation relative to publication: {statistics.median(lags):g} days ({len(lags)} pairs)" if lags else "- Publication timing unavailable until matched metadata arrives.",
                  f"- Archived or unavailable repositories: {len(alerts)}",
                  f"- Duplicate discovery events: {s.get('duplicates',0)} since tracking began."])
    if history and history[-1].get("areas"):
        base = next((h for h in reversed(history[:-1]) if h.get("areas") and h["day"]<history[-1]["day"]),None)
        if base:
            stats.extend(["","## Change since "+base["day"],""])
            for area in sorted(set(areas)|set(base["areas"])):
                stats.append(f"- {area} {areas[area]-base['areas'].get(area,0):+d}")
    Path("ANALYTICS.md").write_text("\n".join(stats)+"\n")
    return readme,review
