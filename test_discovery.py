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
