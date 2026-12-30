# ESP32 Mesh Sensor Simulator

I'm a 2nd-year ECE student at DTU and I keep coming back to one question
with ESP32 sensor nodes: if I spread a few of them around and only one
can reach my laptop, how do the others get their readings through?

This repo is me thinking that through before flashing anything:

- `mesh_sim/` - a Python host simulator of an ESP-NOW style mesh. Nodes
  discover neighbours (hello round, "in radio range" = link), build
  routing tables, and send readings to a gateway two ways: **flooding**
  (everyone rebroadcasts once, duplicates suppressed by a src+seq cache)
  and **routed forwarding** (next-hop table from BFS). Per-hop packet
  loss is simulated with a seeded RNG so runs are reproducible.
- `firmware/esp32_mesh_node.ino` - a draft ESP-NOW sketch matching the
  simulator's packet format. **Not hardware-validated** - it hasn't been
  compiled for or run on a real board yet. It's there so the protocol
  design is written down in firmware-shaped form.

## Run it

```bash
python3 -m mesh_sim --nodes 12 --loss 0.1 --rounds 5
python3 -m mesh_sim --topology examples/topology.json --loss 0
python3 -m unittest discover -s tests -v
```

No dependencies, Python 3.10+ standard library only.

## Sample output (actual run, seed 42)

```
nodes=12 range=30.0m loss=0.1
  node 0: neighbours [1, 4]
  node 1: neighbours [0, 2, 5]
  ...
traffic: every node -> gateway 11, 5 rounds
  flooding: sent=55 delivered=54 (98%) transmissions=1975 avg_hops=2.87 lost=186 ttl_drops=0
  routed: sent=55 delivered=44 (80%) transmissions=138 avg_hops=2.57 lost=11 ttl_drops=0

shortest path 0 -> 11: [0, 1, 2, 3, 7, 11]
```

The tradeoff is right there: flooding delivers more under loss (many
redundant paths) but uses ~14x the transmissions, which on battery
nodes is the difference between weeks and days. Routed is cheap but a
single lost hop kills the packet - next step would be per-hop ACKs /
retries in the routed mode and re-measuring.

## Honest limitations

- Links are just distance <= range. No RSSI, walls, interference,
  collisions, or timing. Real ESP-NOW will behave worse.
- Routing tables come from BFS over the true neighbour graph; real
  firmware would learn routes from advertisements and could have stale
  or looping routes. That failure mode isn't modelled.
- Loss is a flat per-hop probability, same for every link.

## Layout

- `mesh_sim/node.py` - Node and Packet types
- `mesh_sim/network.py` - discovery, routing tables, flooding, routed
  sending, traffic runs and stats
- `mesh_sim/cli.py` - command line demo
- `tests/test_mesh.py` - 12 unittest tests
- `REPORT.md` - dated build report
