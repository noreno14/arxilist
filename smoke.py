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
