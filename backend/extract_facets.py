"""A: implement offline extraction here; any model provider may be used."""


def extract_facets(papers):
    """Return {paper_id: {status, problems: [...], methods: [...]}}.

    Each problem/method entry contains label and evidence (original text).
    Save results to data/open_project/facets.json; keep API keys outside Git.
    """
    raise NotImplementedError("成员 A 在此接入模型或导入网页生成的分面结果")
