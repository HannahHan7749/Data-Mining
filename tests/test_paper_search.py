import unittest
from backend.paper_search import search_papers


class PaperSearchTests(unittest.TestCase):
    papers = [
        {"paper_id": "one", "doi": "10.1234/Example", "title": "A Study of Q-learning", "authors": ["Alice Smith"]},
        {"paper_id": "two", "title": "Q-learning for navigation", "authors": ["Bob Jones"]},
        {"paper_id": "three", "title": "Other research", "abstract": "Q-learning", "authors": []},
    ]

    def test_doi_url_matches_exact_paper(self):
        self.assertEqual([x["paper_id"] for x in search_papers(self.papers, "https://doi.org/10.1234/example")["items"]], ["one"])
        self.assertEqual(search_papers(self.papers, "10.1234/not-found")["total"], 0)

    def test_author_and_title_queries_find_papers_without_abstracts(self):
        self.assertEqual(search_papers(self.papers, "Alice Smith")["items"][0]["paper_id"], "one")
        self.assertEqual(search_papers(self.papers, "Q-learning")["total"], 2)
        self.assertEqual(search_papers(self.papers, "Q-learning for navigation")["items"][0]["paper_id"], "two")

    def test_empty_query_and_limit(self):
        self.assertEqual(search_papers(self.papers, " ")["total"], 0)
        result = search_papers(self.papers, "Q-learning", limit=1)
        self.assertEqual(result["total"], 2)
        self.assertEqual(len(result["items"]), 1)
