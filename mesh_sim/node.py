"""Node and packet types for the mesh simulator."""
from __future__ import annotations

import math
from dataclasses import dataclass, field


@dataclass
class Node:
    """One sensor node. Position is in metres on a flat plane.

    Real ESP32 nodes don't know their position like this; I keep it only
    so the simulator can decide who is in radio range of whom.
    """

    node_id: int
    x: float
    y: float
    sensor_value: float = 0.0
    neighbours: set[int] = field(default_factory=set)
    # destination -> next hop, filled in by discovery
    routing_table: dict[int, int] = field(default_factory=dict)
    seen_packets: set[tuple[int, int]] = field(default_factory=set)

    def distance_to(self, other: "Node") -> float:
        return math.hypot(self.x - other.x, self.y - other.y)


@dataclass
class Packet:
    src: int
    dst: int
    seq: int
    payload: str
    ttl: int = 16
    hops: int = 0

    def copy(self) -> "Packet":
        return Packet(self.src, self.dst, self.seq, self.payload, self.ttl, self.hops)

    @property
    def key(self) -> tuple[int, int]:
        return (self.src, self.seq)
