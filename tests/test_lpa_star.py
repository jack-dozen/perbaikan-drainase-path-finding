import pytest

from algorithms.pathfinding.lpa_star import LPAStar
from algorithms.pathfinding.static_dijkstra import StaticDijkstra
from cases.scenario_loader import ScenarioLoader
from config.settings import CASES_DIR


@pytest.fixture
def solvers():
    scenario_path = CASES_DIR / "case_06_perbaikan_drainase.yaml"
    loader = ScenarioLoader(scenario_path)
    plan = loader.get_execution_plan()

    lpa_solver = LPAStar(loader.build_graph_model())
    dijkstra_solver = StaticDijkstra(loader.build_graph_model())
    return plan, lpa_solver, dijkstra_solver


def test_lpa_star_matches_dijkstra_before_and_after_dynamic_event(solvers):
    plan, lpa_solver, dijkstra_solver = solvers
    start = plan["start_node"]
    goal = plan["goal_node"]

    lpa_path, lpa_cost = lpa_solver.run(start, goal)
    dijkstra_path, dijkstra_cost = dijkstra_solver.run(start, goal)

    assert lpa_path[0] == start
    assert lpa_path[-1] == goal
    assert lpa_cost == pytest.approx(dijkstra_cost)

    event = plan["events"][0]
    event_data = {
        "edge": tuple(event["target_edge"]),
        "new_weight": event["new_weight"],
        "start": start,
        "goal": goal,
    }

    updated_lpa_path, updated_lpa_cost = lpa_solver.handle_dynamic_event(event_data)
    updated_dijkstra_path, updated_dijkstra_cost = (
        dijkstra_solver.handle_dynamic_event(event_data)
    )

    assert updated_lpa_path[0] == start
    assert updated_lpa_path[-1] == goal
    assert updated_lpa_cost == pytest.approx(updated_dijkstra_cost)
    assert updated_lpa_path == updated_dijkstra_path
    assert lpa_solver.step_count > 0
