import re
from contextlib import asynccontextmanager
from pathlib import Path
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from db import close_driver, get_session
from schemas import EdgeCreate, EdgeUpdate, NodeCreate, NodeUpdate

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"
EDGE_TYPE_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

MOCK_NODES = [
    {"has_geography": True, "name": "NYC-GW-01", "region": "us-east", "ip": "10.0.1.1"},
    {"has_geography": True, "name": "LA-GW-01", "region": "us-west", "ip": "10.0.2.1"},
    {"has_geography": True, "name": "LON-GW-01", "region": "eu-west", "ip": "10.0.3.1"},
    {"has_geography": True, "name": "FRA-GW-01", "region": "eu-central", "ip": "10.0.4.1"},
    {"has_geography": True, "name": "SIN-GW-01", "region": "ap-southeast", "ip": "10.0.5.1"},
    {"has_geography": True, "name": "SBC-Edge-01", "region": "us-east", "ip": "10.0.1.9"},
    {"has_geography": False, "name": "SIP-Trunk-Provider-A", "role": "trunk"},
    {"has_geography": False, "name": "SIP-Trunk-Provider-B", "role": "trunk"},
    {"has_geography": False, "name": "Cloud-PBX-01", "role": "pbx"},
    {"has_geography": False, "name": "Backup-Router-01", "role": "router"},
]
MOCK_EDGES = [
    {"source": 0, "target": 5, "type": "CONNECTED_TO", "weight": 95},
    {"source": 1, "target": 5, "type": "CONNECTED_TO", "weight": 85},
    {"source": 2, "target": 3, "type": "CONNECTED_TO", "weight": 90},
    {"source": 5, "target": 6, "type": "ROUTED", "weight": 80},
    {"source": 5, "target": 7, "type": "ROUTED", "weight": 60},
    {"source": 3, "target": 7, "type": "ROUTED", "weight": 55},
    {"source": 4, "target": 6, "type": "ROUTED", "weight": 40},
    {"source": 2, "target": 6, "type": "ROUTED", "weight": 65},
    {"source": 6, "target": 8, "type": "CONNECTED_TO", "weight": 70},
    {"source": 8, "target": 9, "type": "BACKUP_LINK", "weight": 20},
    {"source": 9, "target": 5, "type": "BACKUP_LINK", "weight": 15},
    {"source": 1, "target": 9, "type": "BACKUP_LINK", "weight": 25},
]


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    await close_driver()


app = FastAPI(title="VoIP Graph API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def validate_edge_type(edge_type: str) -> str:
    if not EDGE_TYPE_RE.fullmatch(edge_type):
        raise HTTPException(400, "Edge type must match ^[A-Za-z_][A-Za-z0-9_]*$")
    return edge_type


def edge_record_to_dict(record) -> dict:
    return {
        **dict(record["r"]),
        "source_id": record["source_id"],
        "target_id": record["target_id"],
        "type": record["type"],
    }


# --- Nodes ---------------------------------------------------------------

@app.post("/api/nodes", status_code=201)
async def create_node(node: NodeCreate, session=Depends(get_session)):
    props = {**node.model_dump(), "id": str(uuid4())}
    result = await session.run("CREATE (n:voip $props) RETURN n", props=props)
    record = await result.single()
    return dict(record["n"])


@app.get("/api/nodes")
async def list_nodes(session=Depends(get_session)):
    result = await session.run("MATCH (n:voip) RETURN n ORDER BY n.id")
    return [dict(record["n"]) async for record in result]


@app.get("/api/nodes/{node_id}")
async def get_node(node_id: str, session=Depends(get_session)):
    result = await session.run("MATCH (n:voip {id: $id}) RETURN n", id=node_id)
    record = await result.single()
    if not record:
        raise HTTPException(404, "Node not found")
    return dict(record["n"])


@app.put("/api/nodes/{node_id}")
async def update_node(node_id: str, node: NodeUpdate, session=Depends(get_session)):
    props = node.model_dump(exclude_none=True)
    result = await session.run(
        "MATCH (n:voip {id: $id}) SET n += $props RETURN n", id=node_id, props=props
    )
    record = await result.single()
    if not record:
        raise HTTPException(404, "Node not found")
    return dict(record["n"])


@app.delete("/api/nodes/{node_id}", status_code=204)
async def delete_node(node_id: str, session=Depends(get_session)):
    result = await session.run(
        "MATCH (n:voip {id: $id}) DETACH DELETE n RETURN count(n) AS c", id=node_id
    )
    record = await result.single()
    if record["c"] == 0:
        raise HTTPException(404, "Node not found")


# --- Edges -----------------------------------------------------------------

@app.post("/api/edges", status_code=201)
async def create_edge(edge: EdgeCreate, session=Depends(get_session)):
    edge_type = validate_edge_type(edge.type)
    props = {
        **edge.model_dump(exclude={"source_id", "target_id", "type"}),
        "id": str(uuid4()),
    }
    query = f"""
    MATCH (a:voip {{id: $source_id}}), (b:voip {{id: $target_id}})
    CREATE (a)-[r:{edge_type} $props]->(b)
    RETURN r, a.id AS source_id, b.id AS target_id, type(r) AS type
    """
    result = await session.run(
        query, source_id=edge.source_id, target_id=edge.target_id, props=props
    )
    record = await result.single()
    if not record:
        raise HTTPException(404, "Source or target node not found")
    return edge_record_to_dict(record)


@app.get("/api/edges")
async def list_edges(session=Depends(get_session)):
    result = await session.run(
        "MATCH (a:voip)-[r]->(b:voip) "
        "RETURN r, a.id AS source_id, b.id AS target_id, type(r) AS type"
    )
    return [edge_record_to_dict(record) async for record in result]


@app.get("/api/edges/{edge_id}")
async def get_edge(edge_id: str, session=Depends(get_session)):
    result = await session.run(
        "MATCH (a:voip)-[r {id: $id}]->(b:voip) "
        "RETURN r, a.id AS source_id, b.id AS target_id, type(r) AS type",
        id=edge_id,
    )
    record = await result.single()
    if not record:
        raise HTTPException(404, "Edge not found")
    return edge_record_to_dict(record)


@app.put("/api/edges/{edge_id}")
async def update_edge(edge_id: str, edge: EdgeUpdate, session=Depends(get_session)):
    props = edge.model_dump(exclude_none=True)
    result = await session.run(
        "MATCH (a:voip)-[r {id: $id}]->(b:voip) SET r += $props "
        "RETURN r, a.id AS source_id, b.id AS target_id, type(r) AS type",
        id=edge_id,
        props=props,
    )
    record = await result.single()
    if not record:
        raise HTTPException(404, "Edge not found")
    return edge_record_to_dict(record)


@app.delete("/api/edges/{edge_id}", status_code=204)
async def delete_edge(edge_id: str, session=Depends(get_session)):
    result = await session.run(
        "MATCH ()-[r {id: $id}]->() DELETE r RETURN count(r) AS c", id=edge_id
    )
    record = await result.single()
    if record["c"] == 0:
        raise HTTPException(404, "Edge not found")


# --- Graph -------------------------------------------------------------------

@app.get("/api/graph")
async def get_graph(session=Depends(get_session)):
    nodes_result = await session.run("MATCH (n:voip) RETURN n")
    nodes = [dict(record["n"]) async for record in nodes_result]
    edges_result = await session.run(
        "MATCH (a:voip)-[r]->(b:voip) "
        "RETURN r, a.id AS source_id, b.id AS target_id, type(r) AS type"
    )
    edges = [edge_record_to_dict(record) async for record in edges_result]
    return {"nodes": nodes, "edges": edges}


# --- Mock data -------------------------------------------------------------

@app.post("/api/seed")
async def seed_mock_data(session=Depends(get_session)):
    await session.run("MATCH (n:voip) DETACH DELETE n")
    ids = []
    for node in MOCK_NODES:
        props = {**node, "id": str(uuid4())}
        await session.run("CREATE (n:voip $props)", props=props)
        ids.append(props["id"])
    for edge in MOCK_EDGES:
        edge_type = validate_edge_type(edge["type"])
        props = {"weight": edge["weight"], "id": str(uuid4())}
        query = f"""
        MATCH (a:voip {{id: $source_id}}), (b:voip {{id: $target_id}})
        CREATE (a)-[r:{edge_type} $props]->(b)
        """
        await session.run(
            query, source_id=ids[edge["source"]], target_id=ids[edge["target"]], props=props
        )
    return {"nodes_created": len(ids), "edges_created": len(MOCK_EDGES)}


# --- Frontend ------------------------------------------------------------

app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")


@app.get("/")
async def index():
    return FileResponse(FRONTEND_DIR / "index.html")
