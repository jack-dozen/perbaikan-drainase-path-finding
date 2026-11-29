import math
from typing import Dict, List, Optional, Tuple

import yaml
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from algorithms.pathfinding.lpa_star import LPAStar
from cases.scenario_loader import ScenarioLoader
from config.settings import BASE_DIR, CASES_DIR
from tracer.semantic_narrative import add_action_narratives


SCENARIO_PATH = CASES_DIR / "case_06_perbaikan_drainase.yaml"
VISUALIZER_DIR = BASE_DIR / "visualizer"
ASSETS_DIR = VISUALIZER_DIR / "assets"

with SCENARIO_PATH.open("r", encoding="utf-8") as scenario_file:
    SCENARIO_DATA = yaml.safe_load(scenario_file)

app = FastAPI(
    title="Case 06 Drainage Route API",
    description="LPAStar route calculation for the case 06 drainage scenario.",
    version="1.0.0",
)
app.mount("/assets", StaticFiles(directory=ASSETS_DIR), name="assets")


class RoadChange(BaseModel):
    edge: Tuple[int, int]
    traffic: Optional[str] = None
    road_type: Optional[str] = None
    road_condition: Optional[str] = None


class RouteRequest(BaseModel):
    start_node: int
    goal_node: int
    road_changes: List[RoadChange] = Field(default_factory=list)


def _edge_index() -> Dict[Tuple[int, int], dict]:
    return {
        (edge["from"], edge["to"]): dict(edge)
        for edge in SCENARIO_DATA["edges"]
    }


def _updated_weight(edge: dict, change: RoadChange) -> float:
    multipliers = SCENARIO_DATA["metadata"]["multipliers"]
    values = {
        "traffic": (
            edge["traffic"] if change.traffic is None else change.traffic
        ),
        "road_type": (
            edge["road_type"] if change.road_type is None else change.road_type
        ),
        "road_condition": (
            edge["road_condition"]
            if change.road_condition is None
            else change.road_condition
        ),
    }

    for category, value in values.items():
        if value not in multipliers[category]:
            raise HTTPException(
                status_code=422,
                detail=f"Unknown {category} value: {value}",
            )
        edge[category] = value

    if "Impassable" in values.values():
        return float(SCENARIO_DATA["metadata"]["multipliers"]["traffic"]["Impassable"])

    base_pace = SCENARIO_DATA["metadata"]["avg_travel_time"][
        "base_pace_sec_per_meter"
    ]
    minutes = (
        edge["distance_m"]
        * base_pace
        * multipliers["traffic"][values["traffic"]]
        * multipliers["road_type"][values["road_type"]]
        * multipliers["road_condition"][values["road_condition"]]
        / 60.0
    )
    return round(minutes, 6)


def _optional_cost(cost: float) -> Optional[float]:
    return None if math.isinf(cost) else cost


@app.get("/", include_in_schema=False)
def visualizer():
    return FileResponse(VISUALIZER_DIR / "index.html")


@app.get("/api/graph")
def get_graph():
    metadata = SCENARIO_DATA.get("metadata", {})
    plan = SCENARIO_DATA["execution_plan"]
    return {
        "case_id": metadata.get("case_id", SCENARIO_DATA.get("case_id")),
        "title": metadata.get("title", SCENARIO_DATA.get("title")),
        "description": metadata.get(
            "description", SCENARIO_DATA.get("description")
        ),
        "directed": metadata.get("directed", True),
        "start_node": plan["start_node"],
        "goal_node": plan["goal_node"],
        "nodes": SCENARIO_DATA["nodes"],
        "edges": [
            {
                **edge,
                "source": edge["from"],
                "target": edge["to"],
            }
            for edge in SCENARIO_DATA["edges"]
        ],
        "multipliers": SCENARIO_DATA["metadata"]["multipliers"],
    }


@app.post("/api/route")
def calculate_route(request: RouteRequest):
    loader = ScenarioLoader(SCENARIO_PATH)
    graph_model = loader.build_graph_model()
    graph = graph_model.nx_graph

    if request.start_node not in graph:
        raise HTTPException(
            status_code=422, detail=f"Unknown start_node: {request.start_node}"
        )
    if request.goal_node not in graph:
        raise HTTPException(
            status_code=422, detail=f"Unknown goal_node: {request.goal_node}"
        )

    solver = LPAStar(graph_model)
    initial_path, initial_cost = solver.run(request.start_node, request.goal_node)
    edges = _edge_index()
    updates = []
    directed = SCENARIO_DATA["metadata"].get("directed", True)

    for change in request.road_changes:
        edge_key = change.edge
        if edge_key not in edges and not directed:
            edge_key = (edge_key[1], edge_key[0])
        if edge_key not in edges:
            raise HTTPException(
                status_code=422,
                detail=f"Unknown edge: {list(edge_key)}",
            )

        edge = edges[edge_key]
        new_weight = _updated_weight(edge, change)
        path, cost = solver.handle_dynamic_event(
            {
                "edge": edge_key,
                "new_weight": new_weight,
                "start": request.start_node,
                "goal": request.goal_node,
            }
        )
        updates.append(
            {
                "edge": list(edge_key),
                "edge_id": edge["edge_id"],
                "traffic": edge["traffic"],
                "road_type": edge["road_type"],
                "road_condition": edge["road_condition"],
                "new_weight": new_weight,
            }
        )

    if not request.road_changes:
        path, cost = initial_path, initial_cost

    labels = {node["id"]: node["label"] for node in SCENARIO_DATA["nodes"]}
    return {
        "initial_path": initial_path,
        "initial_time_minutes": _optional_cost(initial_cost),
        "path": path,
        "path_labels": [labels[node_id] for node_id in path],
        "total_time_minutes": _optional_cost(cost),
        "updated_edges": updates,
        "narratives": add_action_narratives(
            solver.delta_logs, SCENARIO_DATA["nodes"]
        ),
    }
