import math
from typing import Any, Dict, List, Mapping


def _format_minutes(value: Any) -> str:
    try:
        numeric_value = float(value)
    except (TypeError, ValueError):
        return str(value)

    if math.isinf(numeric_value):
        return "tak hingga"

    formatted = f"{numeric_value:.6f}".rstrip("0").rstrip(".")
    return formatted.replace(".", ",")


def add_action_narratives(
    trace: List[Dict[str, Any]], nodes: List[Dict[str, Any]]
) -> List[Dict[str, Any]]:
    labels = {
        node["id"]: node.get("label", f"Node {node['id']}")
        for node in nodes
    }

    def label(node_id: Any) -> str:
        return labels.get(node_id, f"Node {node_id}")

    enriched_trace = []
    for step in trace:
        event_type = step["event_type"]
        mutations = step["mutations"]

        if event_type in {"INITIALIZE", "INITIALIZATION"}:
            start_node = mutations.get("node", mutations.get("start_node"))
            start_label = label(start_node)
            if event_type == "INITIALIZE":
                narrative = (
                    f"Menyiapkan pencarian dari {start_label}: "
                    f"g awal {_format_minutes(mutations['g'])} menit dan "
                    f"rhs {_format_minutes(mutations['rhs'])} menit."
                )
            else:
                narrative = (
                    f"Menyiapkan pencarian dari {start_label}: "
                    "waktu tempuh awal 0 menit; simpul lain belum memiliki rute."
                )
        elif event_type == "EVALUATE":
            node_id = mutations["node"]
            narrative = (
                f"Mengecek {label(node_id)}: biaya g "
                f"{_format_minutes(mutations['g'])} menit dan rhs "
                f"{_format_minutes(mutations['rhs'])} menit."
            )
        elif event_type == "RELAX_EDGE":
            u, v = mutations["evaluated_edge"]
            narrative = (
                f"Memperbarui perkiraan waktu ke {label(v)} dari "
                f"{_format_minutes(mutations['old_dist'])} menjadi "
                f"{_format_minutes(mutations['new_dist'])} menit melalui ruas "
                f"{label(u)} ke {label(v)} dengan bobot "
                f"{_format_minutes(mutations['edge_weight'])} menit."
            )
        elif event_type in {"UPDATE_WEIGHT", "UPDATE_WEIGHT_EVENT"}:
            u, v = mutations.get("edge", mutations.get("target_edge"))
            narrative = (
                f"Bobot waktu ruas {label(u)} ke {label(v)} berubah dari "
                f"{_format_minutes(mutations['old_weight'])} menjadi "
                f"{_format_minutes(mutations['new_weight'])} menit."
            )
        elif event_type == "RECALCULATE":
            affected_nodes = mutations["affected_nodes"]
            u, v = affected_nodes
            narrative = (
                f"Menghitung ulang rute setelah perubahan pada ruas "
                f"{label(u)} ke {label(v)}."
            )
        elif event_type == "PATH_FOUND":
            path = mutations.get("path", mutations.get("active_path", []))
            if path:
                route = " ke ".join(label(node_id) for node_id in path)
                narrative = (
                    f"Rute terbaik ditemukan: {route}, dengan total waktu "
                    f"{_format_minutes(mutations['total_cost'])} menit."
                )
            else:
                narrative = (
                    "Tidak ditemukan rute yang dapat dilalui; total waktu "
                    f"{_format_minutes(mutations['total_cost'])} menit."
                )
        else:
            raise ValueError(f"Unsupported trace event type: {event_type}")

        enriched_step = dict(step)
        enriched_step["action_narrative"] = narrative
        enriched_trace.append(enriched_step)

    return enriched_trace
