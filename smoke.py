"""Run viewer assertions using Chrome on GitHub's Ubuntu runners."""
from pathlib import Path
import tempfile
import subprocess
import json

content = Path("index.html").read_text()
count = len(json.loads(content.split("const data=",1)[1].split(";\n",1)[0]))
checks = """
<script>
const size=()=>document.querySelectorAll("article").length;
if(!size()||size()!==EXPECTED)throw Error("row count");
const paper=data[0].paper;
el("query").value=paper;
el("query").dispatchEvent(new Event("input",{bubbles:true}));
if(size()!==data.filter(v=>Object.values(v).join(" ").includes(paper)).length)throw Error("search");
el("query").value="";
el("category").value=data[0].category;draw();
if(size()!==data.filter(v=>v.category===data[0].category).length)throw Error("category");
el("kind").value=data[0].kind;draw();
if(size()!==data.filter(v=>v.category===data[0].category&&v.kind===data[0].kind).length)throw Error("combined");
el("category").value=el("kind").value="";
el("query").value="https://arxiv.org/pdf/"+paper+"v2.pdf";draw();
if(size()!==data.filter(v=>v.paper===paper).length)throw Error("paper URL");
el("query").value="no-results-374962";draw();
if(size()||el("empty").hidden)throw Error("empty");
el("query").value="";draw();
for(const view of ["list","grid"]){
 el(view).click();
 if(document.documentElement.scrollWidth>innerWidth)throw Error(view+" overflow");
}
const sample=document.querySelector(".art");
landscape(sample,3);
if(!sample.style.maskImage)throw Error("pixel scene");
if(document.documentElement.scrollWidth>innerWidth)throw Error("horizontal overflow");
document.body.dataset.verified="yes";
</script>
""".replace("EXPECTED",str(count))
with tempfile.TemporaryDirectory() as tmp:
    page = Path(tmp)/"viewer.html"
    page.write_text(content.replace("</html>",checks+"</html>"))
    for width in (375,1280):
        result = subprocess.check_output(["google-chrome","--headless","--disable-gpu",
            "--window-size="+str(width)+",800","--dump-dom",page.as_uri()],timeout=45,text=True)
        if 'data-verified="yes"' not in result:
            raise RuntimeError(f"Viewer failed at {width}px")
        print(width,count,"entries passed")

if Path("analytics.html").exists():
    report=Path("analytics.html").read_text()
    verify="""
    <script>
    if(snapshot.current.links!==EXPECTED)throw Error("catalogue mismatch");
    if(document.querySelectorAll("#actions .line").length!==5)throw Error("actions");
    if(document.querySelectorAll("#backlog .line").length!==4)throw Error("backlog");
    el("measure").value="links";drawGrowth();
    if(!el("change").textContent.includes(EXPECTED+" links"))throw Error("links");
    if(snapshot.runs.length){
      el("series").value="queued";drawDiscovery();
      el("discovery").firstElementChild.click();
      if(!el("run").textContent.includes(snapshot.runs[0].queued+" queued"))throw Error("trend");
    }
    if(document.documentElement.scrollWidth>innerWidth)throw Error("overflow");
    document.body.dataset.verified="yes";
    </script>
    """.replace("EXPECTED",str(count))
    with tempfile.TemporaryDirectory() as tmp:
        page=Path(tmp)/"analytics.html"
        page.write_text(report.replace("</html>",verify+"</html>"))
        for width in (375,1280):
            output=subprocess.check_output(["google-chrome","--headless","--disable-gpu",
                "--window-size="+str(width)+",800","--dump-dom",page.as_uri()],timeout=45,text=True)
            if 'data-verified="yes"' not in output:
                raise RuntimeError(f"Analytics failed at {width}px")
            print(width,"analytics passed")
