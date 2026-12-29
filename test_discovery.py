import json
import unittest
from unittest.mock import Mock
from evidence import citations, decisions
from scout import search, related, inspect
from publish import score


class Discovery(unittest.TestCase):
    def test_normalization(self):
        rows = citations("<!-- arXiv:2501.12345 --> 10.48550/arXiv.2410.05779v2 arXiv:2410.05779 https://arxiv.org/pdf/hep-th/9901001.pdf")
        self.assertEqual(list(rows),["2410.05779","hep-th/9901001"])
        self.assertEqual(rows["2410.05779"]["version"],"v2")

    def test_search(self):
        task = ["arxiv","2026-01-01","2026-01-02",1]
        api = Mock(return_value=dict(total_count=1001,incomplete_results=False))
        _, children, blocked = search(task,api)
        self.assertFalse(blocked)
        self.assertEqual(children[1][1],"2026-01-02")
        self.assertTrue(search(children[0],api)[2])
        api.return_value = dict(total_count=101,items=[],incomplete_results=False)
        self.assertEqual(search(task,api)[1][0][-1],2)
        api.return_value["incomplete_results"] = True
        self.assertEqual(len(search(task,api)[1]),2)

    def test_pairs(self):
        cfg = dict(approved={},rejected=[])
        a = dict(name="Org/Repo",paper="2410.05779",kind="integration",status="approved",summary="Uses graphs.",category="Graph")
        self.assertEqual(len(decisions(cfg,[a,dict(a,paper="2410.05778"),dict(a,name="Org/Other")])),3)
        with self.assertRaises(ValueError):
            decisions(cfg,[a,a])
        with self.assertRaises(ValueError):
            decisions(cfg,[dict(a,status="pending")])

    def test_links(self):
        self.assertEqual(list(related("## Extensions\nhttps://github.com/Lab/Repo\n# Other\ngithub.com/Ignore/Me")),["Lab/Repo"])

    def test_inspection(self):
        import base64
        body = b"Official implementation arXiv:2410.05779\n## Related\ngithub.com/Lab/Other"
        api = Mock(side_effect=[dict(tree=[dict(type="blob",path=p,sha=p) for p in ("README.md","model.py","tests/test.py")],sha="abc"),
                                dict(content=base64.b64encode(body))])
        repo = dict(full_name="Org/Repo",default_branch="main",pushed_at="2026-01-01",archived=False,stargazers_count=0)
        row,links = inspect(repo,api,{},2,"test")
        self.assertEqual(links,[])
        self.assertEqual(score(row,"2410.05779",{})[0],80)
        inspect(repo,api,row,2,"test")
        self.assertEqual(api.call_count,2)
        with self.assertRaises(ValueError):
            inspect(repo,lambda p:dict(tree=[],truncated=True),row,2,"test",True)

    def test_semantic_holdout(self):
        from evaluate import evaluate
        rows = [dict(name="Org/A",paper="2410.05779",label="integration",split="train"),
                dict(name="Org/B",paper="2410.05778",label="unrelated",split="train"),
                dict(name="Org/C",paper="2410.05777",label="integration",split="test")]
        vectors = [[1,0],[0,1],[1,0]]
        self.assertEqual(evaluate(rows,vectors)["integration"]["precision"],1)
        rows[-1]["paper"]=rows[0]["paper"]
        with self.assertRaises(ValueError):
            evaluate(rows,vectors)

    def test_missing_evidence(self):
        from scout import run
        from urllib.error import HTTPError
        with unittest.mock.patch("scout.load",side_effect=[{"labs":["Lab"]},{},{"approved":{},"rejected":[]},[]]), \
             unittest.mock.patch("scout.get",side_effect=HTTPError("test",503,"offline",{},None)), \
             unittest.mock.patch("scout.Path.write_text") as write:
            with self.assertRaises(HTTPError):
                run("discover")
            write.assert_not_called()

    def test_reviewed_cohort(self):
        from publish import eligible
        from scout import load
        cohort=load("calibration")
        self.assertEqual(len(cohort),22)
        for case in cohort:
            pid=case["paper"]
            row=dict(name=case["name"],software=True,tests=case["tests"],
                     cache={"README.md":{"evidence":{pid:case}}})
            value,_,rules=score(row,pid,{})
            self.assertEqual(eligible(value,rules),case["approved"],pid)

    def test_weak_evidence(self):
        from publish import eligible
        for software,body in [(False,"Official implementation arXiv:2410.05779"),
                              (True,"Official implementation sample input arXiv:2410.05779"),
                              (True,"# Related work\n[Other](https://arxiv.org/abs/2410.05779)")]:
            row=dict(name="Org/Repo",software=software,tests=True,cache={"README.md":{"evidence":citations(body)}})
            value,_,rules=score(row,"2410.05779",{})
            self.assertFalse(eligible(value,rules))

    def test_adjacent_evidence(self):
        from publish import eligible
        pid="2410.05779"
        for body,expected in [
            ("[source](models/example.py), [paper](https://arxiv.org/abs/"+pid+")",True),
            ("Similar to the approach of https://arxiv.org/abs/"+pid+" Other implementation",False),
            ("Paper examples: https://arxiv.org/abs/"+pid+" implementation",False)]:
            row=dict(name="Org/Code",software=True,tests=True,cache={"README.md":{"evidence":citations(body)}})
            v,_,r=score(row,pid,{})
            self.assertEqual(eligible(v,r),expected)

    def test_unrelated_is_rejection_only(self):
        cfg=dict(approved={},rejected=[])
        item=dict(name="Org/Code",paper="2410.05779",kind="unrelated",status="rejected")
        self.assertEqual(len(decisions(cfg,[item])),1)
        with self.assertRaises(ValueError):
            decisions(cfg,[dict(item,status="approved")])
