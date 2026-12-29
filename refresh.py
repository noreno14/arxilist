import base64
import datetime as dt
import json
import os
import re
import sys
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ID = r"\d{2}(?:0[1-9]|1[0-2])\.\d{4,5}"
CITE = re.compile(r"(?:\barxiv\.org/(?:abs|pdf|html)/|\barxiv\s*:\s*|eprint\s*=\s*[{\" ]*)(" + ID + r")(?:v\d+)?\b", re.I)


def extract(body):
    matches = list(CITE.finditer(body))
    # A paper badge near the top is a useful review priority, never proof.
    papers = list(dict.fromkeys(m[1] for m in matches))
    return papers, bool(matches and matches[0].start() < 3000)


def get(path):
    req = Request("https://api.github.com/" + path,
                  headers={"Authorization": "Bearer " + os.environ["GH_TOKEN"]})
    for attempt in range(4):
        try:
            with urlopen(req, timeout=30) as response:
                return json.load(response)
        except HTTPError as err:
            if attempt == 3 or err.code not in (429, 500, 502, 503, 504):
                raise
            time.sleep(int(err.headers.get("Retry-After", 2 ** attempt)))


def scan(config, state, full=False):
    old = state["repos"]
    current = {}
    changed = new = 0
    for org in config["organizations"]:
        if not re.fullmatch("[a-zA-Z0-9-]+", org):
            raise ValueError(org)
        page = 1
        while True:
            batch = get(f"orgs/{org}/repos?type=public&per_page=100&page={page}")
            for repo in batch:
                if repo["fork"] or repo["private"]:
                    continue
                name = repo["full_name"]
                prev = old.get(name, {})
                pushed = repo["pushed_at"]
                row = dict(prev)
                if full or "push" not in prev or pushed != prev["push"] or repo["default_branch"] != prev.get("branch"):
                    try:
                        doc = get(f"repos/{name}/readme")
                    except HTTPError as err:
                        if err.code != 404:
                            raise
                        doc = {"content": "", "sha": None}
                    body = base64.b64decode(doc["content"]).decode(errors="replace")
                    papers, early = extract(body)
                    row = dict(papers=papers, early=early, sha=doc["sha"])
                    changed += int(bool(prev) and prev.get("sha") != doc["sha"])
                    new += int(bool(papers) and not prev.get("papers"))
                row.update(push=pushed, branch=repo["default_branch"], archived=repo["archived"],
                           stars=repo["stargazers_count"])
                current[name] = row
            if len(batch) < 100:
                break
            page += 1
    if not current:
        raise ValueError("Empty inventory; keeping previous snapshot")
    state["repos"] = current
    state["history"] = (state["history"] + [dict(
        utc=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        full=full, run=os.getenv("GITHUB_RUN_ID"), scanned=len(current), new=new, changed=changed,
        matches=sum(bool(r["papers"]) for r in current.values()))])[-12:]


def bar(label, count, total):
    filled = round(16 * count / total) if total else 0
    return f"{label:19} [{('#' * filled).ljust(16, '.')}] {count}/{total}" if total else f"{label:19} [----------------] n/a"


def render(config, state):
    approved = config["approved"]
    rejected = set(config["rejected"])
    if rejected.intersection(approved):
        raise ValueError("Conflicting decisions")
    rows = state["repos"]
    hits = {n for n, r in rows.items() if r["papers"]}
    decided = hits.intersection(set(approved) | rejected)
    queue = sorted(hits - decided, key=lambda n: (not rows[n].get("early"), n.lower()))
    issues = []
    entries = []
    for name, item in sorted(approved.items(), key=lambda p: (p[1]["category"], p[0])):
        paper = item["paper"]
        if not re.fullmatch(ID, paper):
            raise ValueError(paper)
        row = rows.get(name, {})
        flags = []
        if not row:
            flags.append("missing")
        elif paper not in row["papers"]:
            flags.append("citation missing")
        if row.get("archived"):
            flags.append("archived")
        if flags:
            issues.append(f"- [{name}](https://github.com/{name}) — {', '.join(flags)}")
        status = " *review*" if flags else ""
        entries.append(f"| {item['category']} | [{name}](https://github.com/{name}){status} | {item['summary']} | [{paper}](https://arxiv.org/abs/{paper}) |")
    history = state["history"]
    root = "https://github.com/noreno14/arxilist/actions"
    bars = [bar("Reviewed matches", len(decided), len(hits)),
            bar("Live citations*", len(approved)-len(issues), len(approved))]
    stamp = "Seed snapshot · first full scan pending"
    if history:
        last = history[-1]
        stamp = "Last scan " + last["utc"]
        if last["run"]:
            stamp += f" · [run]({root}/runs/{last['run']})"
        cutoff = dt.datetime.fromisoformat(last["utc"]) - dt.timedelta(days=30)
        active = sum(bool(rows[n].get("push")) and dt.datetime.fromisoformat(rows[n]["push"]) >= cutoff for n in hits)
        bars += [bar("With arXiv IDs", len(hits), len(rows)), bar("Pushed in 30d", active, len(hits)),
                 f"New matches +{last['new']}   README changes {last['changed']}"]
    readme = ["# arxilist", "", "Software that implements or builds on research it explicitly cites on arXiv.", "",
              "| Area | Repository | What it does | Paper |", "|---|---|---|---|", *entries, "",
              f"## Maintenance · [Review queue ({len(queue)})](REVIEW.md)", "",
              f"[![Refresh]({root}/workflows/refresh.yml/badge.svg)]({root}/workflows/refresh.yml)", "",
              stamp, "", "~~~text", *bars, "~~~", "",
              "*Live citations count unarchived projects whose README still contains the selected ID. Paper availability is unchecked.", "",
              "Review covers matching repositories with an approval or rejection. Activity covers all matches. [How to contribute](CONTRIBUTING.md)"]
    review = ["# Review queue", "", "## Recheck approved entries", "", *(issues or ["None."]), "",
              "## Candidates", "", "Early mentions appear first. Verify the software implements the cited work before approving.", ""]
    for name in queue:
        r = rows[name]
        papers = r["papers"]
        links = " ".join(f"[{p}](https://arxiv.org/abs/{p})" for p in papers[:3])
        review.append(f"- [{name}](https://github.com/{name}#readme) {'(archived)' if r.get('archived') else ''} — {links} ({len(papers)} IDs)")
    if not queue:
        review.append("No pending matches in this snapshot.")
    review += ["", "## Recent scans", "", "| UTC | Scanned | Matches | New matches | README changes |", "|---|---:|---:|---:|---:|"]
    for h in reversed(history):
        review.append("| {utc} | {scanned} | {matches} | {new} | {changed} |".format(**h))
    return "\n".join(readme)+"\n", "\n".join(review)+"\n"


if __name__ == "__main__":
    config = json.loads(Path("catalogue.json").read_text())
    state = json.loads(Path("state.json").read_text())
    if "--scan" in sys.argv:
        scan(config, state, full="--full" in sys.argv or os.getenv("GITHUB_EVENT_NAME") in ("workflow_dispatch", "schedule") or not any(h.get("full") for h in state["history"]))
    readme, review = render(config, state)
    Path("README.md").write_text(readme)
    Path("REVIEW.md").write_text(review)
    Path("state.json").write_text(json.dumps(state, indent=2, sort_keys=True)+"\n")
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as out:
            out.write(readme.split("## Maintenance")[1].split("~~~text")[1].split("~~~")[0].strip().replace("\n", "  \n"))
