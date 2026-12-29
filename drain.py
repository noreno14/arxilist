"""Drain a fixed pending cohort. No new discovery or execution of candidate code."""
import base64
import hashlib
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import urlopen
from urllib.error import HTTPError
from urllib.parse import quote
from scout import load, inspect, TODAY, get


def process(item):
    key, entry, old = item
    name, source, depth = entry[:3]
    calls = 0
    files = {}
    def api(path):
        nonlocal calls
        if "/git/blobs/" in path:
            sha = path.split("/")[-1]
            url = "https://raw.githubusercontent.com/"+repo["full_name"]+"/"+quote(repo["default_branch"],safe="")+"/"+quote(files[sha])
            try:
                with urlopen(url,timeout=20) as res:
                    data = res.read(500001)
                if hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()==sha:
                    return {"content":base64.b64encode(data)}
            except OSError:
                pass
        calls+=1
        value=get(path)
        if "/git/trees/" in path:
            files.update({f["sha"]:f["path"] for f in value["tree"] if f["type"]=="blob"})
        return value
    for attempt in range(3):
        try:
            repo=api("repositories/"+key)
            if repo["private"] or repo["fork"] or not repo["size"] or repo["archived"]:
                return key,"archived" if repo["archived"] else "ineligible",None,[],calls
            row,links=inspect(repo,api,old,depth,source,True)
            return key,"inspected",row,links,calls
        except HTTPError as e:
            if e.code in (404,409) and calls==1:
                return key,"unavailable",None,[],calls
            error=str(e)
        except (OSError,ValueError) as e:
            error=str(e)
        time.sleep(2**attempt)
    return key,"retry: "+error,None,[],calls


def main():
    s=load("discovery")
    manifest=s.setdefault("drain",{})
    items=[(k,v,s["repos"].get(k,{})) for k,v in s["pending"].items()]
    calls=0
    with ThreadPoolExecutor(max_workers=5) as pool:
        for i,(k,status,row,links,n) in enumerate(pool.map(process,items)):
            calls+=n
            entry=s["pending"][k]
            manifest[k]=[entry[0],status]
            if status.startswith("retry"):
                print(k,status,flush=True)
                continue
            del s["pending"][k]
            if row:
                s["repos"][k]=row
                s["ids"][row["name"].lower()]=k
                for name in links if row["papers"] and row["software"] else []:
                    if name.lower() not in s["ids"]:
                        s["links"].setdefault(name,[row["depth"]+1,row["name"]])
            elif k in s["repos"]:
                s["repos"][k]["archived" if status=="archived" else "missing"]=True
            if i%20==0:
                print(i,len(items),calls,flush=True)
    s["history"].append(dict(day=TODAY,mode="drain",requests=calls,scanned=len(s["repos"]),queued=len(s["pending"]),matches=sum(bool(r["papers"]) for r in s["repos"].values())))
    Path("discovery.json").write_text(json.dumps(s,ensure_ascii=False,indent=2)+"\n")
    Path("backlog.json").write_text(json.dumps(manifest,indent=2)+"\n")


if __name__=="__main__":
    main()
