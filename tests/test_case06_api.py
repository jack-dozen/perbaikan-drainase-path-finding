import asyncio

import httpx
import pytest

from api.main import app


def request(method, path, **kwargs):
    async def send():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://testserver"
        ) as client:
            return await client.request(method, path, **kwargs)

    return asyncio.run(send())


def test_get_case06_graph():
    response = request("GET", "/api/graph")

    assert response.status_code == 200
    data = response.json()
    assert data["case_id"] == "case_06_perbaikan_drainase"
    assert data["directed"] is False
    assert len(data["nodes"]) == 20
    assert any(edge["edge_id"] == "Garis 18" for edge in data["edges"])
    assert data["multipliers"]["traffic"]["Impassable"] == 999999.0


@pytest.mark.parametrize("edge", [(5, 9), (9, 5)])
def test_post_route_recalculates_after_closing_case06_road(edge):
    response = request(
        "POST",
        "/api/route",
        json={
            "start_node": 0,
            "goal_node": 16,
            "road_changes": [
                {"edge": list(edge), "traffic": "Impassable"},
            ],
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert data["initial_path"] == [0, 3, 4, 5, 9, 13, 19, 14, 15, 16]
    assert data["path"] == [0, 3, 4, 5, 17, 18, 10, 11, 16]
    assert data["initial_time_minutes"] == pytest.approx(14.659008)
    assert data["total_time_minutes"] == pytest.approx(15.888345)
    assert data["updated_edges"][0]["new_weight"] == 999999.0
    assert any(
        "bunderan pemkot" in item["action_narrative"]
        for item in data["narratives"]
    )


@pytest.mark.parametrize(
    "road_change",
    [
        {"edge": [5, 99], "traffic": "Impassable"},
        {"edge": [5, 9], "traffic": "Unknown"},
    ],
)
def test_post_route_rejects_unknown_edge_or_condition(road_change):
    response = request(
        "POST",
        "/api/route",
        json={
            "start_node": 0,
            "goal_node": 16,
            "road_changes": [road_change],
        },
    )

    assert response.status_code == 422
