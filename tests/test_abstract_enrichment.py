"""Check source matching before attaching an external abstract to a saved paper."""
import unittest

from backend.enrich_abstracts import landing_url, page_abstract, reconstruct


class AbstractEnrichmentTests(unittest.TestCase):
    def test_reconstruct_preserves_repeated_words_and_order(self):
        self.assertEqual(reconstruct({"a": [0, 2], "b": [1]}), "a b a")

    def test_page_requires_matching_title_and_doi(self):
        text = "We study decision processes and propose a learning algorithm. " * 5
        html = ('<meta name="citation_title" content="Decision processes">'
                '<meta name="citation_doi" content="10.1234/example">'
                '<section id="Abs1"><h2>Abstract</h2><p>' + text + '</p></section>')
        paper = {"title": "Decision processes", "doi": "10.1234/example"}
        self.assertEqual(page_abstract(html, paper), text.strip())
        self.assertEqual(page_abstract(html, paper | {"title": "Unrelated research"}), "")
        self.assertEqual(page_abstract(html, paper | {"doi": "10.1234/other"}), "")

    def test_marketing_description_is_not_an_abstract(self):
        html = ('<title>Decision processes</title><meta name="description" content="'
                + 'Read this paper and explore publications. ' * 10 + '">')
        self.assertEqual(page_abstract(html, {"title": "Decision processes"}), "")

    def test_pdf_links_become_official_abstract_pages(self):
        cases = [
            ("http://export.arxiv.org/pdf/1805.08296", "https://arxiv.org/abs/1805.08296"),
            ("http://proceedings.mlr.press/v120/yang20a/yang20a.pdf", "https://proceedings.mlr.press/v120/yang20a.html"),
            ("https://jmlr.org/papers/volume22/20-1364/20-1364.pdf", "https://jmlr.org/papers/v22/20-1364.html"),
            ("https://papers.nips.cc/paper/2020/file/eddc3427c5d77843c2253f1e799fe933-Paper.pdf",
             "https://proceedings.neurips.cc/paper/2020/hash/eddc3427c5d77843c2253f1e799fe933-Abstract.html"),
        ]
        for before, after in cases:
            with self.subTest(before=before): self.assertEqual(landing_url({"url": before}), after)
