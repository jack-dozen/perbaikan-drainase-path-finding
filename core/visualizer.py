import math
import matplotlib.pyplot as plt
import networkx as nx


class SimpleGraphVisualizer:

    def __init__(self, graph: nx.DiGraph):
        self.graph = graph
        raw_pos = nx.get_node_attributes(graph, "pos")
        if raw_pos:
            self.pos = self._resolve_overlaps(raw_pos)
        else:
            self.pos = nx.spring_layout(graph, seed=42)

    @staticmethod
    def _resolve_overlaps(raw_pos: dict) -> dict:
        """
        Mempertahankan bentuk koordinat asli peta Cimahi, namun mendorong
        simpul-simpul yang jaraknya terlalu rapat agar lingkaran tidak menumpuk.
        """
        # Normalisasi ke rentang [0, 1] berdasarkan rasio aspek asli
        xs = [p[0] for p in raw_pos.values()]
        ys = [p[1] for p in raw_pos.values()]
        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)
        span = max(max_x - min_x, max_y - min_y, 1e-6)

        pos = {
            node: [(coord[0] - min_x) / span, (coord[1] - min_y) / span]
            for node, coord in raw_pos.items()
        }

        # Dorong pasangan simpul yang berjarak kurang dari min_dist (misal 0.085)
        nodes = list(pos.keys())
        min_dist = 0.085
        for _ in range(80):
            moved = False
            for i in range(len(nodes)):
                for j in range(i + 1, len(nodes)):
                    u, v = nodes[i], nodes[j]
                    dx = pos[v][0] - pos[u][0]
                    dy = pos[v][1] - pos[u][1]
                    dist = math.hypot(dx, dy)
                    if dist < min_dist:
                        moved = True
                        if dist < 1e-6:
                            dx, dy, dist = 0.01, 0.01, math.hypot(0.01, 0.01)
                        push = (min_dist - dist) * 0.5
                        ux, uy = dx / dist, dy / dist
                        pos[u][0] -= ux * push
                        pos[u][1] -= uy * push
                        pos[v][0] += ux * push
                        pos[v][1] += uy * push
            if not moved:
                break

        return {node: tuple(coord) for node, coord in pos.items()}

    def draw_snapshot(
        self, title: str, active_path=None, highlighted_edge=None
    ):
        """Menggambar snapshot graf dengan legenda lokasi di panel samping."""
        fig, (ax_graph, ax_legend) = plt.subplots(
            1, 2, figsize=(17, 9.5), gridspec_kw={"width_ratios": [3.3, 1.2]}
        )
        fig.suptitle(title, fontsize=13, fontweight="bold", y=0.97)

        active_set = set(active_path) if active_path else set()

        # Warna simpul berdasarkan peran pada rute
        node_colors = []
        for node in self.graph.nodes():
            if active_path and node == active_path[0]:
                node_colors.append("#86efac")  # Start (Hijau)
            elif active_path and node == active_path[-1]:
                node_colors.append("#fdba74")  # Goal (Oranye)
            elif node in active_set:
                node_colors.append("#7dd3fc")  # Rute aktif (Biru Muda)
            else:
                node_colors.append("#e2e8f0")  # Simpul lain (Abu terang)

        # 1. Gambar Semua Node
        nx.draw_networkx_nodes(
            self.graph,
            self.pos,
            ax=ax_graph,
            node_size=420,
            node_color=node_colors,
            edgecolors="#1e293b",
            linewidths=1.3,
        )

        # Hanya tampilkan ID angka di dalam simpul agar tidak ada teks bertumpuk
        id_labels = {node: str(node) for node in self.graph.nodes()}
        nx.draw_networkx_labels(
            self.graph,
            self.pos,
            ax=ax_graph,
            labels=id_labels,
            font_size=8.5,
            font_weight="bold",
            font_color="#0f172a",
        )

        # 2. Gambar Semua Edge
        nx.draw_networkx_edges(
            self.graph,
            self.pos,
            ax=ax_graph,
            edgelist=self.graph.edges(),
            edge_color="#94a3b8",
            width=1.1,
            arrows=True,
            arrowsize=13,
            node_size=420,
            connectionstyle="arc3,rad=0.07",
        )

        # Label Bobot Edge (2 desimal, simbol ∞ untuk jalan tertutup)
        raw_weights = nx.get_edge_attributes(self.graph, "weight")
        edge_labels = {
            edge: ("∞" if w >= 999999.0 else f"{w:.2f}")
            for edge, w in raw_weights.items()
        }
        nx.draw_networkx_edge_labels(
            self.graph,
            self.pos,
            ax=ax_graph,
            edge_labels=edge_labels,
            font_size=7,
            font_color="#334155",
            rotate=False,
            bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none", alpha=0.8),
        )

        # 3. Highlight Edge Galian Drainase (Merah Tebal)
        if highlighted_edge:
            nx.draw_networkx_edges(
                self.graph,
                self.pos,
                ax=ax_graph,
                edgelist=[highlighted_edge],
                edge_color="#dc2626",
                width=3.2,
                arrows=True,
                arrowsize=18,
                node_size=420,
                connectionstyle="arc3,rad=0.07",
            )

        # 4. Highlight Rute Aktif (Hijau Tebal)
        if active_path and len(active_path) > 1:
            path_edges = list(zip(active_path[:-1], active_path[1:]))
            nx.draw_networkx_edges(
                self.graph,
                self.pos,
                ax=ax_graph,
                edgelist=path_edges,
                edge_color="#16a34a",
                width=3.6,
                arrows=True,
                arrowsize=18,
                node_size=420,
                connectionstyle="arc3,rad=0.07",
            )

        ax_graph.margins(0.1)
        ax_graph.axis("off")

        # 5. Panel Kanan: Legenda ID Simpul -> Nama Lokasi
        ax_legend.axis("off")
        legend_lines = ["KETERANGAN SIMPUL:"]
        for node in sorted(self.graph.nodes()):
            label = self.graph.nodes[node].get("label", "-")
            marker = " *" if node in active_set else ""
            legend_lines.append(f"[{node:>2}] {label}{marker}")

        legend_lines.append("\nWARNA SIMPUL:")
        legend_lines.append("• Hijau  : Start Node")
        legend_lines.append("• Oranye : Goal Node")
        legend_lines.append("• Biru   : Rute Terpilih (*)")
        legend_lines.append("• Merah  : Ruas Terdampak")

        ax_legend.text(
            0.0,
            0.98,
            "\n".join(legend_lines),
            va="top",
            ha="left",
            fontsize=8.5,
            family="monospace",
            bbox=dict(boxstyle="round,pad=0.6", fc="#f8fafc", ec="#cbd5e1"),
        )

        plt.tight_layout(rect=[0, 0, 1, 0.93])
        plt.show()