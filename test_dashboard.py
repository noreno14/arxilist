import unittest
from dashboard import totals,backlog
from evidence import decisions


class Dashboard(unittest.TestCase):
    def test_counts(self):
        config=dict(approved={"lab/a":{"paper":"2410.05779"}},rejected=[])
        extra=[dict(name="lab/b",paper="2410.05779",status="approved"),
               dict(name="lab/b",paper="2410.05780",status="approved"),
               dict(name="lab/c",paper="2410.05781",status="rejected")]
        self.assertEqual(totals(config,extra),dict(projects=2,links=3,papers=2))

    def test_backlog(self):
        config=dict(approved={},rejected=["lab/x"])
        rows={n:dict(name=n,papers=["2410.05779"],archived=n=="lab/old") for n in ("lab/a","lab/x","lab/old")}
        state=dict(repos=rows,pending={"1":[]},blocked=[1,2])
        result=backlog(config,dict(repos={}),state,decisions(config,[]))
        self.assertEqual(result,dict(pairs=1,baseline=0,inspect=1,blocked=2))

    def test_pre_citation_directory(self):
        self.assertIsNone(totals({"approved":{"lab/a":["Search","Lookup"]}},[]))
