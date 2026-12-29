"""Bounded discovery. Only persist a batch after all required requests succeed."""
import base64
from collections import Counter
import datetime as dt
import json
import re
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode, quote
from urllib.request import Request, urlopen

from evidence import NAME, citations, decisions, visible
from refresh import get

DAY = dt.datetime.now(dt.timezone.utc).date()
TODAY = DAY.isoformat()


def load(path):
    return json.loads(Path(path + ".json").read_text())


def search(task, api):
    q, lo, hi, page = task
    args = urlencode(dict(q=f"{q} archived:false fork:false created:{lo}..{hi}", per_page=100, page=page))
    data = api("search/repositories?" + args)
    if data["total_count"] > 1000 or data["incomplete_results"]:
        if lo == hi:
            return [], [task], True
        a, b = map(dt.date.fromisoformat, (lo, hi))
        mid = a + (b-a)//2
        return [], [[q, lo, mid.isoformat(), 1], [q, (mid+dt.timedelta(days=1)).isoformat(), hi, 1]], False
    more = [[q, lo, hi, page+1]] if page*100 < data["total_count"] else []
    return data["items"], more, False


def related(body):
    section = False
    for line in visible(body).splitlines():
        if line.startswith("#"):
            section = bool(re.search("related|integrations|extensions|acknowledg|built (on|upon)|supported|implementations", line, re.I))
        if section:
            yield from re.findall(r"github\.com/("+NAME+r")", line, re.I)


def feed(params):
    url = "https://export.arxiv.org/api/query?" + urlencode(params)
    req = Request(url, headers={"User-Agent":"arxilist/1.0 (https://github.com/noreno14/arxilist)"})
    with urlopen(req, timeout=40) as response:
        root = ET.fromstring(response.read())
    papers = {}
    for entry in root.findall("{*}entry"):
        pid = re.sub(r"v\d+$", "", entry.findtext("{*}id").split("/abs/")[-1])
        if "error" in pid:
            raise ValueError("arXiv query failed")
        papers[pid] = dict(title=" ".join(entry.findtext("{*}title").split()),
                           published=entry.findtext("{*}published")[:10],
                           links=re.findall(r"github\.com/("+NAME+r")", " ".join(entry.itertext()), re.I))
    return papers


def paper_jobs(state, cfg, accepted):
    papers = state.setdefault("papers", {})
    recent = feed(dict(search_query=" OR ".join("cat:"+c for c in cfg["categories"]),
                       sortBy="submittedDate", sortOrder="descending", max_results=40))
    papers.update(recent)
    missing = sorted(accepted - papers.keys())[:30]
    if missing:
        time.sleep(3.2)
        papers.update(feed(dict(id_list=",".join(missing), max_results=len(missing))))
    seen = state.setdefault("visits", {})
    for pid, row in papers.items():
        age = (DAY-dt.date.fromisoformat(row["published"])).days
        for name in row["links"]:
            if name.lower() not in state["ids"]:
                state["links"].setdefault(name, [0, "arxiv:"+pid])
        due = [d for d in (0,7,30,90) if seen.get(pid,-1) < d <= age]
        if due:
            state["reverse"].append([pid+" in:readme","2008-01-01",TODAY,1])
            seen[pid] = max(due)


def inspect(repo, api, old, depth, source, full=False):
    name = repo["full_name"]
    if not full and old and old.get("push")==repo["pushed_at"] and old.get("branch")==repo["default_branch"] and old["name"]==name:
        return dict(old, checked=TODAY, archived=repo["archived"], stars=repo["stargazers_count"]), []
    prefix = "repos/"+name
    tree = api(prefix+"/git/trees/"+quote(repo["default_branch"],safe="")+"?recursive=1")
    files = {f["path"]:f for f in tree["tree"] if f["type"]=="blob"}
    if tree.get("truncated"):
        raise ValueError("Incomplete tree for "+name)
    paths = sorted((p for p in files if re.match(r"^(readme(?:\.\w+)?|citation\.(cff|bib)|[^/]+\.bib|(?:docs|papers)/.*\.(?:md|bib|rst))$",p,re.I)),
                   key=lambda p:(not p.lower().startswith("readme"), "/" in p, p))
    paths = [p for p in paths if files[p].get("size",0)<500000]
    hits, links, cache = {}, [], {}
    for path in paths[:5]:
        sha = files[path]["sha"]
        cached = old.get("cache",{}).get(path,{})
        if cached.get("sha") != sha or full:
            raw = api(prefix+"/git/blobs/"+sha)
            body = base64.b64decode(raw["content"]).decode(errors="replace")
            cached = dict(sha=sha, evidence=citations(body,path), links=list(related(body))[:10])
        cache[path] = cached
        for pid, hit in cached["evidence"].items():
            hits.setdefault(pid,[]).append(hit)
        if depth<2:
            links.extend(cached["links"])
    software = any(re.search(r"\.(py|js|ts|java|cpp|cu|rs|go|jl|ipynb|sh|r)$",p,re.I) for p in files)
    tests = any(re.match("tests?/|benchmarks?/",p,re.I) for p in files)
    package = any(p in files for p in ("pyproject.toml","package.json","setup.py","Cargo.toml"))
    maturity = 25*sum((software,tests,package,any(p.lower().startswith("readme") for p in files)))
    return dict(name=name, created=repo.get("created_at"), branch=repo["default_branch"], push=repo["pushed_at"], checked=TODAY,
                stars=repo["stargazers_count"], archived=repo["archived"], source=source, depth=depth,
                software=software, tests=tests, maturity=maturity, cache=cache, revision=tree["sha"],
                first=old.get("first",TODAY), papers=sorted(hits), remaining=max(0,len(paths)-5)), links


def run(mode):
    cfg, state = load("sources"), load("discovery")
    pairs = decisions(load("catalogue"),load("decisions"))
    accepted = {p for (_,p),v in pairs.items() if v["status"]=="approved"}
    for field in ("ids","repos","links","pending","cursors"):
        state.setdefault(field,{})
    for field in ("reverse","search","history","blocked"):
        state.setdefault(field,[])
    requests = 0

    def api(path):
        nonlocal requests
        requests += 1
        return get(path)

    def enqueue(repo, source, depth=0):
        if repo["private"] or repo["fork"] or not repo["size"]:
            return
        key = str(repo["id"])
        state["ids"][repo["full_name"].lower()] = key
        if key in state["repos"] or key in state["pending"]:
            state["duplicates"] = state.get("duplicates",0)+1
        else:
            state["pending"][key] = [repo["full_name"], source, depth]

    if mode=="weekly":
        state["search"].extend(state["blocked"])
        state["blocked"] = []
    if mode=="papers":
        paper_jobs(state,cfg,accepted)
    if mode=="weekly":
        for pid in sorted(accepted):
            task = [pid+" in:readme","2008-01-01",TODAY,1]
            if not any(t[0]==task[0] for t in state["reverse"]):
                state["reverse"].append(task)
    if mode=="discover" and len(state["pending"])<500:
        labs = cfg["labs"]
        lab = labs[state.get("lab",0)%len(labs)]
        page = state["cursors"].get(lab,1)
        batch = api(f"orgs/{lab}/repos?type=public&sort=created&direction=asc&per_page=100&page={page}")
        for repo in batch:
            enqueue(repo,lab)
        state["cursors"][lab] = page+1 if len(batch)==100 else 1
        state["lab"] = (state.get("lab",0)+1)%len(labs)
        if not state["search"]:
            queries = cfg["queries"]+["arxiv in:readme topic:"+t for t in cfg["topics"]]
            state["search"] = [[q,"2008-01-01",TODAY,1] for q in queries]
    for lane in ("reverse","search"):
        if mode not in ("weekly","discover","papers"):
            break
        for _ in range(3):
            if not state[lane] or len(state["pending"])>=600:
                break
            task = state[lane].pop(0)
            batch, more, blocked = search(task,api)
            if blocked:
                state["blocked"].append(task)
            else:
                state[lane].extend(more)
            for repo in batch:
                enqueue(repo,task[0])
            time.sleep(2.2)
    for name in list(state["links"])[:6]:
        depth, source = state["links"].pop(name)
        if name.lower() in state["ids"] or not re.fullmatch(NAME,name) or name.split("/")[-1] in (".",".."):
            continue
        try:
            enqueue(api("repos/"+name),source,depth)
        except HTTPError as err:
            if err.code != 404:
                raise
    if mode in ("daily","weekly"):
        order = sorted(state["repos"],key=lambda k:state["repos"][k]["checked"])
        for k in order:
            row = state["repos"][k]
            if mode=="weekly" or row["checked"]<TODAY:
                state["pending"][k] = [row["name"],row["source"],row["depth"],mode=="weekly"]
    for k in list(state["pending"])[:cfg["batch"]]:
        name, source, depth, *force = state["pending"].pop(k)
        old = state["repos"].get(k,{})
        try:
            repo = api("repositories/"+k)
            if repo["private"] or repo["fork"] or not repo["size"] or (repo["archived"] and not old):
                if old:
                    old["missing"] = True
                continue
            row, links = inspect(repo,api,old,depth,source,any(force) or bool(old.get("missing")))
        except HTTPError as err:
            if err.code not in (404,409):
                raise
            if old:
                old["missing"] = True
            continue
        state["ids"][row["name"].lower()] = k
        state["repos"][k] = row
        if row["papers"] and row["software"]:
            for link in links:
                if link.lower() not in state["ids"]:
                    state["links"].setdefault(link,[depth+1,name])
    state["history"].append(dict(day=TODAY,mode=mode,requests=requests,scanned=len(state["repos"]),
                                 areas=dict(Counter(v["category"] for v in pairs.values() if v["status"]=="approved")),
                                 queued=len(state["pending"]),matches=sum(bool(r["papers"]) for r in state["repos"].values())))
    Path("discovery.json").write_text(json.dumps(state,indent=2,ensure_ascii=False)+"\n")


if __name__=="__main__":
    run(sys.argv[1])
