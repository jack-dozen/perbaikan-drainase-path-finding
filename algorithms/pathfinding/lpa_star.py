import heapq
import math
from typing import Any, Dict, List, Optional, Tuple

from algorithms.registry import AlgorithmRegistry
from core.base_algorithm import BaseGraphAlgorithm


class LPAStar(BaseGraphAlgorithm):
    """
    Lifelong Planning A* (LPA*) untuk Dynamic Pathfinding.
    Mewarisi BaseGraphAlgorithm sesuai arsitektur SOLID starter kit.
    """

    SUPPORTED_EVENT_TYPES = frozenset({"DYNAMIC_EDGE_WEIGHT"})

    def __init__(self, graph_model: Any):
        super().__init__(graph_model)
        self.graph_model = graph_model
        self.g: Dict[Any, float] = {}
        self.rhs: Dict[Any, float] = {}
        self.U: List[Tuple[Tuple[float, float], Any]] = []
        self.in_queue: set = set()
        self.start_node: Optional[Any] = None
        self.goal_node: Optional[Any] = None

    # ---------------------------------------------------------
    # 1. FUNGSI HEURISTIK (HAVERSINE DISTANCE -> MENIT TERCEPAT)
    # ---------------------------------------------------------
    def _heuristic(self, u: Any, goal: Any) -> float:
        """
        Menghitung estimasi waktu tempuh tercepat (admissible & consistent)
        dari simpul u ke goal menggunakan koordinat pos: [lng, lat].
        """
        if u == goal:
            return 0.0

        nx_graph = self.graph_model.nx_graph
        pos_u = nx_graph.nodes[u].get("pos")
        pos_g = nx_graph.nodes[goal].get("pos")

        if not pos_u or not pos_g:
            return 0.0

        lng1, lat1 = math.radians(pos_u[0]), math.radians(pos_u[1])
        lng2, lat2 = math.radians(pos_g[0]), math.radians(pos_g[1])

        dlat = lat2 - lat1
        dlng = lng2 - lng1
        a = (
            math.sin(dlat / 2) ** 2
            + math.cos(lat1) * math.cos(lat2) * math.sin(dlng / 2) ** 2
        )
        distance_m = 2 * 6371000.0 * math.asin(math.sqrt(a))

        # Kecepatan tercepat mungkin: base_pace (0.1949 s/m) * Fast (0.6) * Besar (1.0) * Baik (1.0)
        min_time_minutes = (distance_m * 0.1949 * 0.6) / 60.0
        return min_time_minutes

    # ---------------------------------------------------------
    # 2. MANAJEMEN PRIORITY QUEUE & KEY LPA*
    # ---------------------------------------------------------
    def _calculate_key(self, s: Any) -> Tuple[float, float]:
        min_g_rhs = min(self.g.get(s, float("inf")), self.rhs.get(s, float("inf")))
        h_val = self._heuristic(s, self.goal_node)
        return (min_g_rhs + h_val, min_g_rhs)

    def _insert_or_update_queue(self, u: Any, key: Tuple[float, float]) -> None:
        self.in_queue.add(u)
        heapq.heappush(self.U, (key, u))

    def _remove_from_queue(self, u: Any) -> None:
        # Lazy deletion: hapus dari set aktif; entri usang di heap akan diabaikan saat pop
        self.in_queue.discard(u)

    def _top_key(self) -> Tuple[float, float]:
        while self.U:
            key, u = self.U[0]
            # Pastikan u masih aktif dan key-nya belum usang
            if u in self.in_queue and key == self._calculate_key(u):
                return key
            heapq.heappop(self.U)
        return (float("inf"), float("inf"))

    def _pop_queue(self) -> Optional[Any]:
        while self.U:
            key, u = heapq.heappop(self.U)
            if u in self.in_queue and key == self._calculate_key(u):
                self.in_queue.remove(u)
                return u
        return None

    # ---------------------------------------------------------
    # 3. OPERASI INTI LPA* (INITIALIZE, UPDATE_VERTEX, COMPUTE)
    # ---------------------------------------------------------
    def _initialize(self, start_node: Any, goal_node: Any) -> None:
        self.start_node = start_node
        self.goal_node = goal_node
        self.U.clear()
        self.in_queue.clear()

        nx_graph = self.graph_model.nx_graph
        for node in nx_graph.nodes():
            self.g[node] = float("inf")
            self.rhs[node] = float("inf")

        self.rhs[start_node] = 0.0
        self._insert_or_update_queue(start_node, self._calculate_key(start_node))

        self.log_step(
            "INITIALIZE",
            {
                "node": start_node,
                "g": self.g[start_node],
                "rhs": self.rhs[start_node],
            },
        )

    def _get_edge_cost(self, u: Any, v: Any) -> float:
        nx_graph = self.graph_model.nx_graph
        if nx_graph.has_edge(u, v):
            return float(nx_graph[u][v].get("weight", float("inf")))
        return float("inf")

    def _update_vertex(self, u: Any) -> None:
        nx_graph = self.graph_model.nx_graph

        if u != self.start_node:
            # Cari biaya minimum dari semua predecessor (tetangga masuk ke u)
            preds = list(nx_graph.predecessors(u))
            if preds:
                self.rhs[u] = min(
                    self.g[p] + self._get_edge_cost(p, u) for p in preds
                )
            else:
                self.rhs[u] = float("inf")

        if u in self.in_queue:
            self._remove_from_queue(u)

        if self.g[u] != self.rhs[u]:
            self._insert_or_update_queue(u, self._calculate_key(u))

    def _compute_shortest_path(self) -> None:
        nx_graph = self.graph_model.nx_graph

        while (
            self._top_key() < self._calculate_key(self.goal_node)
            or self.rhs[self.goal_node] != self.g[self.goal_node]
        ):
            u = self._pop_queue()
            if u is None:
                break

            self.log_step(
                "EVALUATE",
                {
                    "node": u,
                    "g": self.g[u],
                    "rhs": self.rhs[u],
                },
            )

            if self.g[u] > self.rhs[u]:
                # Kasus Overconsistent: ditemukan jalur lebih cepat
                self.g[u] = self.rhs[u]
                for succ in nx_graph.successors(u):
                    self._update_vertex(succ)
            else:
                # Kasus Underconsistent: jalur terhambat / bobot naik
                self.g[u] = float("inf")
                self._update_vertex(u)
                for succ in nx_graph.successors(u):
                    self._update_vertex(succ)

    def _reconstruct_path(self) -> Tuple[List[Any], float]:
        total_cost = self.g.get(self.goal_node, float("inf"))
        if total_cost == float("inf") or total_cost >= 999999.0:
            return [], float("inf")

        nx_graph = self.graph_model.nx_graph
        path = [self.goal_node]
        curr = self.goal_node
        visited = {curr}

        while curr != self.start_node:
            preds = list(nx_graph.predecessors(curr))
            best_pred = None
            best_val = float("inf")

            for p in preds:
                if p in visited:
                    continue
                val = self.g[p] + self._get_edge_cost(p, curr)
                if val < best_val:
                    best_val = val
                    best_pred = p

            if best_pred is None:
                return [], float("inf")

            visited.add(best_pred)
            path.append(best_pred)
            curr = best_pred

        path.reverse()
        return path, round(total_cost, 6)

    # ---------------------------------------------------------
    # 4. INTERFACE UTAMA (DIPANGGIL SIMULATION RUNNER & PYTEST)
    # ---------------------------------------------------------
    def run(self, start_node: Any, goal_node: Any) -> Tuple[List[Any], float]:
        self._initialize(start_node, goal_node)
        self._compute_shortest_path()
        path, cost = self._reconstruct_path()

        self.log_step(
            "PATH_FOUND",
            {
                "path": path,
                "total_cost": cost,
            },
        )
        return path, cost

    def handle_dynamic_event(self, event_data: Dict[str, Any]) -> Tuple[List[Any], float]:
        u, v = event_data["edge"]
        new_weight = float(event_data["new_weight"])
        nx_graph = self.graph_model.nx_graph

        # Pastikan start & goal tersinkronisasi jika dikirim lewat event_data
        if "start" in event_data and self.start_node is None:
            self.start_node = event_data["start"]
        if "goal" in event_data and self.goal_node is None:
            self.goal_node = event_data["goal"]

        old_weight = self._get_edge_cost(u, v)

        # Perbarui bobot sisi pada graph_model
        if nx_graph.has_edge(u, v):
            nx_graph[u][v]["weight"] = new_weight

        self.log_step(
            "UPDATE_WEIGHT",
            {
                "edge": [u, v],
                "old_weight": old_weight,
                "new_weight": new_weight,
            },
        )

        # LPA* HANYA memperbarui simpul tujuan sisi yang berubah (inkremental)
        self._update_vertex(v)

        # Jika graf dimodelkan dua arah (memiliki edge balik v -> u), perbarui juga u
        if nx_graph.has_edge(v, u):
            nx_graph[v][u]["weight"] = new_weight
            self._update_vertex(u)

        self.log_step(
            "RECALCULATE",
            {
                "affected_nodes": [u, v],
            },
        )

        self._compute_shortest_path()
        path, cost = self._reconstruct_path()

        self.log_step(
            "PATH_FOUND",
            {
                "path": path,
                "total_cost": cost,
            },
        )
        return path, cost


# Daftarkan ke AlgorithmRegistry sesuai prinsip Open/Closed
AlgorithmRegistry.register("lpa_star", LPAStar)
AlgorithmRegistry.register_alias("sota_pathfinding", "lpa_star")