"""Mesh network simulation: discovery, flooding and routed forwarding.

This models the behaviour I want from the firmware in firmware/, it is
not a radio simulation. Links are just "within range", loss is a flat
probability per hop, and there is no timing / collision model.
"""
from __future__ import annotations

import random
from collections import deque
from dataclasses import dataclass, field

from .node import Node, Packet


@dataclass
class SimResult:
    strategy: str
    sent: int = 0
    delivered: int = 0
    transmissions: int = 0
    dropped_loss: int = 0
    dropped_ttl: int = 0
    total_hops_delivered: int = 0
    paths: list[list[int]] = field(default_factory=list)

    @property
    def delivery_ratio(self) -> float:
        return self.delivered / self.sent if self.sent else 0.0

    @property
    def avg_hops(self) -> float:
        return self.total_hops_delivered / self.delivered if self.delivered else 0.0

    def summary(self) -> str:
        return (
            f"{self.strategy}: sent={self.sent} delivered={self.delivered} "
            f"({self.delivery_ratio:.0%}) transmissions={self.transmissions} "
            f"avg_hops={self.avg_hops:.2f} lost={self.dropped_loss} ttl_drops={self.dropped_ttl}"
        )


class MeshNetwork:
    def __init__(self, radio_range: float = 30.0, loss_prob: float = 0.0, seed: int = 42):
        if radio_range <= 0:
            raise ValueError("radio_range must be positive")
        if not 0.0 <= loss_prob < 1.0:
            raise ValueError("loss_prob must be in [0, 1)")
        self.radio_range = radio_range
        self.loss_prob = loss_prob
        self.rng = random.Random(seed)
        self.nodes: dict[int, Node] = {}
        self._seq = 0

    def add_node(self, node_id: int, x: float, y: float, sensor_value: float = 0.0) -> Node:
        if node_id in self.nodes:
            raise ValueError(f"node {node_id} already exists")
        node = Node(node_id, float(x), float(y), float(sensor_value))
        self.nodes[node_id] = node
        return node

    # --- discovery -----------------------------------------------------
    def discover(self) -> dict[int, set[int]]:
        """Hello-beacon round: neighbours = nodes within radio range.

        Then each node builds a routing table with BFS over the neighbour
        graph (in real firmware this would come from route advertisements;
        here BFS gives the same shortest-path next hops to compare against).
        """
        for node in self.nodes.values():
            node.neighbours = {
                other.node_id
                for other in self.nodes.values()
                if other.node_id != node.node_id
                and node.distance_to(other) <= self.radio_range
            }
            node.seen_packets.clear()
        for node in self.nodes.values():
            node.routing_table = self._bfs_next_hops(node.node_id)
        return {nid: set(n.neighbours) for nid, n in self.nodes.items()}

    def _bfs_next_hops(self, src: int) -> dict[int, int]:
        next_hop: dict[int, int] = {}
        visited = {src}
        queue: deque[tuple[int, int]] = deque()  # (node, first hop from src)
        for nb in sorted(self.nodes[src].neighbours):
            if nb not in visited:
                visited.add(nb)
                next_hop[nb] = nb
                queue.append((nb, nb))
        while queue:
            current, first = queue.popleft()
            for nb in sorted(self.nodes[current].neighbours):
                if nb not in visited:
                    visited.add(nb)
                    next_hop[nb] = first
                    queue.append((nb, first))
        return next_hop

    def shortest_path(self, src: int, dst: int) -> list[int] | None:
        self._require(src, dst)
        if src == dst:
            return [src]
        path, current, guard = [src], src, 0
        while current != dst:
            hop = self.nodes[current].routing_table.get(dst)
            if hop is None or guard > len(self.nodes):
                return None
            path.append(hop)
            current, guard = hop, guard + 1
        return path

    # --- sending -------------------------------------------------------
    def _require(self, *ids: int) -> None:
        for nid in ids:
            if nid not in self.nodes:
                raise KeyError(f"unknown node {nid}")

    def _link_ok(self) -> bool:
        return self.rng.random() >= self.loss_prob

    def send_routed(self, src: int, dst: int, payload: str = "reading") -> SimResult:
        self._require(src, dst)
        self._seq += 1
        result = SimResult(strategy="routed", sent=1)
        packet = Packet(src, dst, self._seq, payload)
        current, path = src, [src]
        while current != dst:
            if packet.ttl <= 0:
                result.dropped_ttl += 1
                return result
            hop = self.nodes[current].routing_table.get(dst)
            if hop is None:  # no route known
                return result
            result.transmissions += 1
            packet.ttl -= 1
            packet.hops += 1
            if not self._link_ok():
                result.dropped_loss += 1
                return result
            current = hop
            path.append(current)
        result.delivered = 1
        result.total_hops_delivered = packet.hops
        result.paths.append(path)
        return result

    def send_flood(self, src: int, dst: int, payload: str = "reading", ttl: int = 16) -> SimResult:
        """Classic flooding: every node rebroadcasts a packet once.

        Duplicates are suppressed with a (src, seq) seen-cache, same as
        the firmware sketch does.
        """
        self._require(src, dst)
        self._seq += 1
        result = SimResult(strategy="flooding", sent=1)
        packet = Packet(src, dst, self._seq, payload, ttl=ttl)
        # queue of (node holding packet, path taken)
        queue: deque[tuple[int, list[int]]] = deque([(src, [src])])
        self.nodes[src].seen_packets.add(packet.key)
        if src == dst:
            result.delivered = 1
            result.paths.append([src])
            return result
        while queue:
            current, path = queue.popleft()
            if len(path) - 1 >= ttl:
                result.dropped_ttl += 1
                continue
            for nb in sorted(self.nodes[current].neighbours):
                result.transmissions += 1
                if not self._link_ok():
                    result.dropped_loss += 1
                    continue
                if packet.key in self.nodes[nb].seen_packets:
                    continue
                self.nodes[nb].seen_packets.add(packet.key)
                if nb == dst and result.delivered == 0:
                    result.delivered = 1
                    result.total_hops_delivered = len(path)
                    result.paths.append(path + [nb])
                queue.append((nb, path + [nb]))
        return result

    def run_traffic(self, pairs: list[tuple[int, int]], strategy: str, rounds: int = 1) -> SimResult:
        if strategy not in ("routed", "flooding"):
            raise ValueError(f"unknown strategy {strategy!r}")
        if rounds < 1:
            raise ValueError("rounds must be >= 1")
        total = SimResult(strategy=strategy)
        for _ in range(rounds):
            for src, dst in pairs:
                node = self.nodes[src]
                payload = f"node{src}={node.sensor_value:.1f}"
                r = self.send_routed(src, dst, payload) if strategy == "routed" \
                    else self.send_flood(src, dst, payload)
                total.sent += r.sent
                total.delivered += r.delivered
                total.transmissions += r.transmissions
                total.dropped_loss += r.dropped_loss
                total.dropped_ttl += r.dropped_ttl
                total.total_hops_delivered += r.total_hops_delivered
                total.paths.extend(r.paths)
        return total

    def isolated_nodes(self) -> list[int]:
        return sorted(nid for nid, n in self.nodes.items() if not n.neighbours)
