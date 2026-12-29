"""Build the public analytics page from reviewed data, Git history and public run metadata."""
import datetime as dt
import json
import os
from pathlib import Path
import subprocess
from urllib.request import urlopen, Request

from evidence import decisions
from scout import load

REPO = "noreno14/arxilist"
WORKFLOWS = {"discovery":"Discovery","drain":"Backlog processing","validate":"PR validation",
             "refresh":"Catalogue refresh","pages":"Publish Pages"}


def totals(catalogue, extra):
    # The initial search-tool directory had no paper identifiers.
    if any(isinstance(item,list) for item in catalogue["approved"].values()):
        return None
    approved = {(n.lower(),item["paper"]) for n,item in catalogue["approved"].items()}
    approved.update((d["name"].lower(),d["paper"]) for d in extra if d["status"]=="approved")
    return dict(projects=len({n for n,p in approved}),papers=len({p for n,p in approved}),links=len(approved))


def git(*args):
    return subprocess.check_output(["git",*args],text=True).strip()


def growth():
    history = []
    if not Path(".git").exists() or subprocess.run(["git","rev-parse","--verify","HEAD"],capture_output=True).returncode:
        return history
    lines = git("log","--first-parent","--reverse","--format=%H %cI","--","catalogue.json","decisions.json")
    for line in lines.splitlines():
        sha, date = line.split()
        paths = git("ls-tree","--name-only",sha,"--","catalogue.json","decisions.json").splitlines()
        if "catalogue.json" not in paths:
            continue
        config = json.loads(git("show",sha+":catalogue.json"))
        extra = json.loads(git("show",sha+":decisions.json")) if "decisions.json" in paths else []
        counts = totals(config,extra)
        if counts is None:
            continue
        if not history or any(history[-1][k]!=v for k,v in counts.items()):
            history.append(dict(counts,sha=sha,date=date))
    return history


def backlog(config,base,state,pairs):
    excluded = {n.lower() for n in config["rejected"]}
    waiting = []
    for row in state.get("repos",{}).values():
        name = row["name"].lower()
        if row.get("missing") or row["archived"] or name in excluded:
            continue
        waiting.extend((name,p) for p in row["papers"] if (name,p) not in pairs)
    baseline = sum(bool(r["papers"]) and name not in config["approved"] and name.lower() not in excluded
                   for name,r in base["repos"].items())
    return dict(pairs=len(waiting),baseline=baseline,inspect=len(state.get("pending",{})),
                blocked=len(state.get("blocked",[])))


def statuses():
    token = os.environ.get("GH_TOKEN")
    result = {}
    if not token:
        return result
    for slug in WORKFLOWS:
        url=f"https://api.github.com/repos/{REPO}/actions/workflows/{slug}.yml/runs?status=completed&per_page=1"
        try:
            with urlopen(Request(url,headers={"Authorization":"Bearer "+token}),timeout=10) as response:
                runs=json.load(response)["workflow_runs"]
            if runs:
                result[slug]={k:runs[0][k] for k in ("id","updated_at","status","conclusion")}
        except (OSError,ValueError,KeyError):
            print("No saved status available for",slug)
    return result


def build():
    config,extra,state=load("catalogue"),load("decisions"),load("discovery")
    pairs=decisions(config,extra)
    current=totals(config,extra)
    history=growth()
    now=dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes")
    if not history or any(history[-1][k]!=v for k,v in current.items()):
        history.append(dict(current,sha="",date=now))
    payload=dict(current=current,growth=history[-12:],runs=state.get("history",[])[-12:],
                 backlog=backlog(config,load("state"),state,pairs),generated=now,
                 workflows=WORKFLOWS,saved=statuses())
    # Share the catalogue typography, navigation, corner treatment and pixel sky.
    source=Path("site.html").read_text()
    head=source.split("</style>")[0].replace("Research software","Analytics")
    nav=source.split("<body>")[1].split("<header>")[0].replace('href="analytics.html">Analytics','href="./">Search')
    sky=source[source.index("function landscape"):source.index("const observer=")]
    template=Path("analytics.template.html").read_text()
    page=head+template.replace("<!--NAV-->",nav).replace("/*SKY*/",sky).replace(
        "/*SNAPSHOT*/",json.dumps(payload,ensure_ascii=False).replace("<",r"\u003c"))
    Path("analytics.html").write_text(page)


if __name__=="__main__":
    build()
