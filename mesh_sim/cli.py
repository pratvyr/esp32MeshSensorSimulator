"""CLI: python3 -m mesh_sim [--nodes N] [--loss P] [--range M] [--seed S]"""
from __future__ import annotations

import argparse
import json
import random
import sys

from .network import MeshNetwork


def build_demo_network(nodes: int, radio_range: float, loss: float, seed: int) -> MeshNetwork:
    rng = random.Random(seed)
    net = MeshNetwork(radio_range=radio_range, loss_prob=loss, seed=seed)
    # Grid-ish placement with jitter so the mesh is mostly connected,
    # like sensors spread across a field / lab bench area.
    side = int(nodes ** 0.5) + 1
    spacing = radio_range * 0.8
    for i in range(nodes):
        x = (i % side) * spacing + rng.uniform(-3, 3)
        y = (i // side) * spacing + rng.uniform(-3, 3)
        net.add_node(i, x, y, sensor_value=rng.uniform(20.0, 35.0))
    return net


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="ESP-NOW style mesh simulator")
    p.add_argument("--nodes", type=int, default=12)
    p.add_argument("--range", type=float, default=30.0, dest="radio_range")
    p.add_argument("--loss", type=float, default=0.1)
    p.add_argument("--rounds", type=int, default=5)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--topology", help="JSON file: [{id,x,y,value}, ...] instead of generated grid")
    args = p.parse_args(argv)

    try:
        if args.topology:
            with open(args.topology) as fh:
                spec = json.load(fh)
            net = MeshNetwork(radio_range=args.radio_range, loss_prob=args.loss, seed=args.seed)
            for entry in spec:
                net.add_node(int(entry["id"]), float(entry["x"]), float(entry["y"]),
                             float(entry.get("value", 0.0)))
        else:
            if args.nodes < 2:
                p.error("--nodes must be at least 2")
            net = build_demo_network(args.nodes, args.radio_range, args.loss, args.seed)
    except (OSError, ValueError, KeyError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    neighbours = net.discover()
    print(f"nodes={len(net.nodes)} range={args.radio_range}m loss={args.loss}")
    for nid in sorted(neighbours):
        print(f"  node {nid}: neighbours {sorted(neighbours[nid])}")
    isolated = net.isolated_nodes()
    if isolated:
        print(f"  isolated (no neighbours): {isolated}")

    gateway = max(net.nodes)  # pretend the last node is the gateway to laptop
    pairs = [(nid, gateway) for nid in sorted(net.nodes) if nid != gateway]
    print(f"\ntraffic: every node -> gateway {gateway}, {args.rounds} rounds")
    for strategy in ("flooding", "routed"):
        result = net.run_traffic(pairs, strategy, rounds=args.rounds)
        print(" ", result.summary())
    path = net.shortest_path(min(net.nodes), gateway)
    print(f"\nshortest path {min(net.nodes)} -> {gateway}: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
