import unittest

from mesh_sim.network import MeshNetwork


def line_network(loss=0.0, seed=1):
    # 0 -- 1 -- 2 -- 3, spacing 20m, range 25m so only adjacent nodes link
    net = MeshNetwork(radio_range=25, loss_prob=loss, seed=seed)
    for i in range(4):
        net.add_node(i, i * 20, 0, sensor_value=20 + i)
    net.discover()
    return net


class DiscoveryTests(unittest.TestCase):
    def test_neighbours_only_within_range(self):
        net = line_network()
        self.assertEqual(net.nodes[0].neighbours, {1})
        self.assertEqual(net.nodes[1].neighbours, {0, 2})

    def test_routing_table_next_hop(self):
        net = line_network()
        self.assertEqual(net.nodes[0].routing_table[3], 1)
        self.assertEqual(net.shortest_path(0, 3), [0, 1, 2, 3])

    def test_isolated_node(self):
        net = line_network()
        net.add_node(9, 500, 500)
        net.discover()
        self.assertEqual(net.isolated_nodes(), [9])
        self.assertIsNone(net.shortest_path(0, 9))

    def test_duplicate_node_rejected(self):
        net = line_network()
        with self.assertRaises(ValueError):
            net.add_node(0, 0, 0)

    def test_bad_params_rejected(self):
        with self.assertRaises(ValueError):
            MeshNetwork(radio_range=0)
        with self.assertRaises(ValueError):
            MeshNetwork(loss_prob=1.0)


class ForwardingTests(unittest.TestCase):
    def test_routed_delivery_no_loss(self):
        r = line_network().send_routed(0, 3)
        self.assertEqual((r.delivered, r.transmissions, r.total_hops_delivered), (1, 3, 3))
        self.assertEqual(r.paths, [[0, 1, 2, 3]])

    def test_flooding_delivers_but_transmits_more(self):
        net = MeshNetwork(radio_range=25, seed=1)
        for i in range(6):  # denser: grid where flooding rebroadcasts a lot
            net.add_node(i, (i % 3) * 15, (i // 3) * 15)
        net.discover()
        routed = net.send_routed(0, 5)
        flood = net.send_flood(0, 5)
        self.assertEqual(routed.delivered, 1)
        self.assertEqual(flood.delivered, 1)
        self.assertGreater(flood.transmissions, routed.transmissions)

    def test_flood_ttl_stops_packet(self):
        r = line_network().send_flood(0, 3, ttl=1)
        self.assertEqual(r.delivered, 0)

    def test_no_route_no_delivery(self):
        net = line_network()
        net.add_node(9, 500, 500)
        net.discover()
        self.assertEqual(net.send_routed(0, 9).delivered, 0)

    def test_loss_reduces_delivery(self):
        net = line_network(loss=0.9, seed=7)
        r = net.run_traffic([(0, 3)], "routed", rounds=50)
        self.assertLess(r.delivery_ratio, 0.5)
        self.assertGreater(r.dropped_loss, 0)

    def test_unknown_node_raises(self):
        with self.assertRaises(KeyError):
            line_network().send_routed(0, 99)

    def test_run_traffic_totals(self):
        net = line_network()
        r = net.run_traffic([(0, 3), (1, 3)], "routed", rounds=3)
        self.assertEqual((r.sent, r.delivered), (6, 6))


if __name__ == "__main__":
    unittest.main()
