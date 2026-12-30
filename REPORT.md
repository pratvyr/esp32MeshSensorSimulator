# Report - ESP32 Mesh Sensor Simulator

Date: 2026-12-30

## Objective

Compare flooding vs routed forwarding for a small ESP-NOW style sensor
mesh in a host simulator, and draft the matching firmware sketch, before
spending time on real hardware.

## How it works

Nodes sit on a plane; two nodes are neighbours if they're within radio
range. `discover()` does the hello round and builds each node's
next-hop routing table with BFS. `send_flood()` rebroadcasts each
packet once per node with (src, seq) duplicate suppression and a TTL.
`send_routed()` follows next hops. Every hop independently drops with
probability `loss_prob` (seeded RNG). `run_traffic()` aggregates
delivery ratio, transmissions, average hops and drop counts. The
firmware sketch in `firmware/` mirrors the packet format and flooding
logic; it is **not hardware-validated** (not compiled or run on a board).

## Tests actually run

`python3 -m unittest discover -s tests -v` on 2026-12-30: **12 tests,
all passed** (discovery/neighbours, routing next-hop, isolated node,
duplicate/bad-param rejection, routed delivery, flooding transmits more
than routed, TTL stop, no-route, loss reduces delivery, unknown node,
traffic totals).

Sample CLI run (`--nodes 12 --loss 0.1 --rounds 5`, seed 42): flooding
delivered 54/55 (98%) with 1975 transmissions; routed delivered 44/55
(80%) with 138 transmissions. Full output in README.md.

## Limitations

Distance-only links, flat loss probability, no collisions/timing/RSSI.
Routing tables use the true topology (BFS), so stale-route failures
aren't modelled. Firmware is a draft only.

## Next steps

1. Add per-hop ACK + retry to routed mode and compare again.
2. Model route advertisements so tables can go stale when a node dies.
3. Compile the sketch for a real ESP32 and test two boards over ESP-NOW.
