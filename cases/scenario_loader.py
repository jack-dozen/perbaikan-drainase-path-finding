from pathlib import Path
from typing import Any, Dict, Union
import yaml
from core.graph_model import SpatialGraphModel


class ScenarioLoader:

    METADATA_KEYS = ("case_id", "title", "description")

    def __init__(self, yaml_file_path: Union[str, Path]):
        with open(yaml_file_path, "r", encoding="utf-8") as f:
            self.data = yaml.safe_load(f)

    def get_metadata(self) -> Dict[str, Any]:
        metadata = self.data.get("metadata")
        result = dict(metadata) if isinstance(metadata, dict) else {}
        for key in self.METADATA_KEYS:
            if key in self.data:
                result[key] = self.data[key]
        return result

    def build_graph_model(self) -> SpatialGraphModel:
        topology = self.data.get("topology", self.data)
        metadata = self.get_metadata()
        is_directed = topology.get("directed", metadata.get("directed",True))
        model = SpatialGraphModel()

        for node in topology.get("nodes", []):
            model.add_spatial_node(
                node_id=node["id"],
                label=node.get("label", f"Node_{node['id']}"),
                pos=node.get("pos", [0.0, 0.0]),
            )

        for edge in topology.get("edges", []):
            u, v, w = edge["from"], edge["to"], edge["weight"]
            model.add_weighted_edge(
                u=edge["from"], v=edge["to"], weight=edge["weight"]
            )
            if not is_directed and not edge.get("one_way",False):
                model.add_weighted_edge(u=v, v=u, weight=w)

        return model

    def get_execution_plan(self) -> Dict[str, Any]:
        return self.data.get("execution_plan", {})