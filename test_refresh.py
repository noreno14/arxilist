import unittest
from unittest.mock import patch
from refresh import extract, render, scan


class Catalogue(unittest.TestCase):
    def test_ids(self):
        self.assertEqual(extract('https://arxiv.org/pdf/2410.05779v2.pdf arXiv:2410.05779 eprint={2501.06713} arXiv:2513.12345')[0],
                         ['2410.05779', '2501.06713'])
        self.assertEqual(extract('Search arXiv'), ([], False))

    @patch('refresh.get')
    def test_refresh(self, get):
        config = dict(organizations=['Lab'], approved={}, rejected=[])
        state = dict(repos={}, history=[])
        repo = dict(full_name='Lab/A', fork=False, private=False, pushed_at='2025-01-01T00:00:00Z',
                    default_branch='main', archived=False, stargazers_count=1)
        get.side_effect = [[repo], dict(content='YXJYaXY6MjQxMC4wNTc3OQ==', sha='a'), [repo]]
        scan(config, state)
        scan(config, state)
        self.assertEqual(state['history'][-1]['new'], 0)
        self.assertIn('Lab/A', render(config, state)[1])
        config['rejected'].append('Lab/A')
        self.assertNotIn('Lab/A', render(config, state)[1])
        config['rejected'].clear()
        config['approved']['Lab/A'] = dict(category='Test', summary='Test', paper='2410.05779')
        repo.update(archived=True, pushed_at='2025-02-01T00:00:00Z')
        get.side_effect = [[repo], dict(content='', sha='b')]
        scan(config, state)
        self.assertIn('citation missing, archived', render(config, state)[1])
        self.assertEqual(state['history'][-1]['changed'], 1)
