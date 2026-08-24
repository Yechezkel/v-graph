"""Client functions for the VoIP Graph API — create/update/delete nodes and edges.

Usage: set BASE_URL, then call the functions with a requests.Session (or None
to use a module-level default session).
"""
import requests

BASE_URL = "http://localhost:8010/api"


def create_node(has_geography: bool, base_url: str = BASE_URL, **props) -> dict:
    resp = requests.post(f"{base_url}/nodes", json={"has_geography": has_geography, **props})
    resp.raise_for_status()
    return resp.json()


def update_node(node_id: str, base_url: str = BASE_URL, **props) -> dict:
    resp = requests.put(f"{base_url}/nodes/{node_id}", json=props)
    resp.raise_for_status()
    return resp.json()


def get_node(node_id: str, base_url: str = BASE_URL) -> dict:
    resp = requests.get(f"{base_url}/nodes/{node_id}")
    resp.raise_for_status()
    return resp.json()


def list_nodes(base_url: str = BASE_URL) -> list[dict]:
    resp = requests.get(f"{base_url}/nodes")
    resp.raise_for_status()
    return resp.json()


def delete_node(node_id: str, base_url: str = BASE_URL) -> None:
    resp = requests.delete(f"{base_url}/nodes/{node_id}")
    resp.raise_for_status()


def create_edge(
    source_id: str,
    target_id: str,
    edge_type: str,
    weight: int,
    base_url: str = BASE_URL,
    **props,
) -> dict:
    resp = requests.post(
        f"{base_url}/edges",
        json={
            "source_id": source_id,
            "target_id": target_id,
            "type": edge_type,
            "weight": weight,
            **props,
        },
    )
    resp.raise_for_status()
    return resp.json()


def update_edge(edge_id: str, base_url: str = BASE_URL, **props) -> dict:
    resp = requests.put(f"{base_url}/edges/{edge_id}", json=props)
    resp.raise_for_status()
    return resp.json()


def get_edge(edge_id: str, base_url: str = BASE_URL) -> dict:
    resp = requests.get(f"{base_url}/edges/{edge_id}")
    resp.raise_for_status()
    return resp.json()


def list_edges(base_url: str = BASE_URL) -> list[dict]:
    resp = requests.get(f"{base_url}/edges")
    resp.raise_for_status()
    return resp.json()


def delete_edge(edge_id: str, base_url: str = BASE_URL) -> None:
    resp = requests.delete(f"{base_url}/edges/{edge_id}")
    resp.raise_for_status()


def get_graph(base_url: str = BASE_URL) -> dict:
    resp = requests.get(f"{base_url}/graph")
    resp.raise_for_status()
    return resp.json()


if __name__ == "__main__":
    node_a = create_node(True, name="Test-Node-A", region="us-east")
    node_b = create_node(False, name="Test-Node-B", role="trunk")
    print("created node A:", node_a)
    print("created node B:", node_b)

    updated_a = update_node(node_a["id"], region="us-west")
    print("updated node A:", updated_a)
    assert updated_a["region"] == "us-west"

    edge = create_edge(node_a["id"], node_b["id"], "CONNECTED_TO", 75, note="test link")
    print("created edge:", edge)

    updated_edge = update_edge(edge["id"], weight=90)
    print("updated edge:", updated_edge)
    assert updated_edge["weight"] == 90

    fetched_node = get_node(node_a["id"])
    assert fetched_node["id"] == node_a["id"]
    fetched_edge = get_edge(edge["id"])
    assert fetched_edge["id"] == edge["id"]

    all_nodes = list_nodes()
    all_edges = list_edges()
    assert any(n["id"] == node_a["id"] for n in all_nodes)
    assert any(e["id"] == edge["id"] for e in all_edges)

    graph = get_graph()
    assert any(n["id"] == node_a["id"] for n in graph["nodes"])
    assert any(e["id"] == edge["id"] for e in graph["edges"])

    delete_edge(edge["id"])
    delete_node(node_a["id"])
    delete_node(node_b["id"])

    try:
        get_node(node_a["id"])
        raise AssertionError("expected 404 after delete")
    except requests.HTTPError as e:
        assert e.response.status_code == 404

    print("All checks passed.")
