"""Resolve the paper pool belonging to a selected CSO topic."""
from backend.domains import norm, topic_tree


def scoped_papers(papers, domain_id, topic_id):
    tree = topic_tree(domain_id)
    nodes = {node["id"]: node for node in tree["nodes"]}
    if topic_id not in nodes:
        raise ValueError("当前领域没有该 CSO 话题")
    if topic_id == tree["root"]:
        return papers, nodes[topic_id], "domain"
    descendants = {topic_id}
    queue = [topic_id]
    for current in queue:
        for child in nodes[current]["children"]:
            if child not in descendants:
                descendants.add(child)
                queue.append(child)
    terms = {norm(nodes[uri]["label"]) for uri in descendants}
    selected = [paper for paper in papers if
                descendants.intersection(paper.get("concept_ids") or ()) or
                any(norm(hit.get("query", "")) in terms for hit in paper.get("retrieval_hits", ()))]
    return selected, nodes[topic_id], "topic"


def child_groups(papers, domain_id, topic_id):
    """For each paper, note which direct child branches it belongs to."""
    tree = topic_tree(domain_id)
    node = next((entry for entry in tree["nodes"] if entry["id"] == topic_id), None)
    if node is None:
        raise ValueError("当前领域没有该 CSO 话题")
    groups = {paper["paper_id"]: [] for paper in papers}
    for child_id in node["children"]:
        members, _, _ = scoped_papers(papers, domain_id, child_id)
        for paper in members:
            groups[paper["paper_id"]].append(child_id)
    return groups
