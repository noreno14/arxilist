"""Public paper mentions and conservative, explainable triage."""
import re

ID = r"(?:\d{2}(?:0[1-9]|1[0-2])\.\d{4,5}|[a-z][a-z.-]*/\d{7})"
CITE = re.compile(r"(?:arxiv\.org/(?:abs|pdf|html)/|\barxiv\s*[:.]\s*|eprint\s*=\s*[{\x22 ]*)("+ID+r")(v\d+)?\b", re.I)
NAME = r"[a-zA-Z0-9-]+/[a-zA-Z0-9_.-]+"
TYPES = "official_implementation independent_implementation reproduction extension integration framework benchmark dataset language_port optimization".split()


def visible(body):
    return re.sub(r"<!--.*?(?:-->|$)", " ", body, flags=re.S)


def citations(body, path="README.md"):
    body = visible(body)
    result = {}
    headings = iter(re.finditer(r"(?m)^#{1,6}\s+(.+)$",body))
    heading = next(headings,None)
    section = ""
    for match in CITE.finditer(body):
        while heading and heading.start()<match.start():
            section = heading[1][:120]
            heading = next(headings,None)
        paper = match[1]
        snippet = " ".join(body[max(0, match.start()-160):match.end()+160].split())
        rules = {}
        if match.start() < 3000 and path.lower().startswith("readme"):
            rules["prominent"] = 10
        if re.search(r"official (?:code|implementation)", snippet, re.I):
            rules["official"] = 35
        if re.search(r"implement(?:s|ation)|based on|reproduc|adapted from|builds on", snippet, re.I):
            rules["implementation"] = 25
        if path.lower().startswith("citation.") or "eprint" in match[0].lower():
            rules["structured"] = 15
        if re.search(r"examples? from|sample (?:paper|input)", snippet, re.I):
            rules["sample"] = -50
        if path.lower().endswith(".bib") and not path.lower().startswith("citation."):
            rules["bibliography"] = -25
        if re.search(r"^#.*awesome.*papers", body[:500], re.I | re.M):
            rules["reading_list"] = -60
        item = dict(section=section, path=path, context=snippet, version=match[2], rules=rules)
        if paper not in result or sum(rules.values()) > sum(result[paper]["rules"].values()):
            result[paper] = item
    return result


def decisions(config, extra):
    pairs = {(n.lower(), v["paper"]): dict(v, name=n, status="approved", kind=v.get("kind","legacy"))
             for n, v in config["approved"].items()}
    banned = {n.lower() for n in config["rejected"]}
    for item in extra:
        key = item["name"].lower(), item["paper"]
        allowed = TYPES + (["unrelated"] if item["status"] == "rejected" else [])
        if key in pairs or item.get("kind") not in allowed or item["status"] not in ("approved", "rejected"):
            raise ValueError(key)
        pairs[key] = item
    for (name, paper), item in pairs.items():
        if not re.fullmatch(NAME, name) or not re.fullmatch(ID, paper) or name in banned:
            raise ValueError(name)
        if item["status"] == "approved":
            for field in ("summary","category"):
                if not item[field].strip() or re.search(r"[|\r\n]", item[field]):
                    raise ValueError(field)
    return pairs
