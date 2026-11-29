import json

from algorithms.pathfinding.lpa_star import LPAStar
from cases.scenario_loader import ScenarioLoader
from config.settings import CASES_DIR
from core.simulation_observers import TraceExportObserver
from core.simulation_runner import SimulationRunner


def test_case06_export_contains_place_and_weight_narratives(tmp_path, monkeypatch):
    monkeypatch.setattr("core.base_algorithm.OUTPUT_DIR", tmp_path)

    loader = ScenarioLoader(CASES_DIR / "case_06_perbaikan_drainase.yaml")
    metadata = loader.get_metadata()
    plan = loader.get_execution_plan()
    solver = LPAStar(loader.build_graph_model())
    runner = SimulationRunner(
        solver=solver,
        plan=plan,
        metadata=metadata,
        observers=[TraceExportObserver(solver)],
    )

    runner.execute()

    output_path = tmp_path / "output_case_06_perbaikan_drainase.json"
    with output_path.open("r", encoding="utf-8") as trace_file:
        trace_data = json.load(trace_file)

    trace = trace_data["raw_quantitative_trace"]
    assert trace
    assert all(step.get("action_narrative") for step in trace)
    assert len(trace_data["initial_topology"]["nodes"]) == 20

    update_narrative = next(
        step["action_narrative"]
        for step in trace
        if step["event_type"] == "UPDATE_WEIGHT"
    )
    assert "bunderan pemkot" in update_narrative
    assert "pertigaan cihanjuang-nur" in update_narrative
    assert "999999" in update_narrative

    path_narrative = next(
        step["action_narrative"]
        for step in trace
        if step["event_type"] == "PATH_FOUND"
    )
    assert "rumah mail" in path_narrative
    assert "gerbang polban 2" in path_narrative
