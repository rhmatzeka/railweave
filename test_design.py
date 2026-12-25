"""Small synthetic tests independent of the scoring kit."""
import json
import unittest

import networkx as nx
import numpy as np

from entry import design


class DesignTest(unittest.TestCase):
    def check_network(self, peaks, people):
        city = {"people": people, "peaks": peaks}
        result = design(city)
        self.assertEqual(result, design(city))
        json.dumps(result, allow_nan=False)
        nodes = np.asarray(result["nodes"])
        np.testing.assert_allclose(nodes[result["peaks"]], peaks)
        self.assertTrue(np.all(np.abs(nodes) <= 30.5))
        graph = nx.Graph()
        graph.add_nodes_from(range(len(nodes)))
        graph.add_edges_from(result["links"])
        self.assertTrue(nx.is_connected(graph))
        self.assertEqual(graph.number_of_nodes(), len(nodes))
        self.assertEqual(graph.number_of_edges(), len(result["links"]))
        for a, b in graph.edges:
            self.assertGreater(np.linalg.norm(nodes[a] - nodes[b]), 0)

    def test_collinear(self):
        peaks = [[x, 0] for x in (-10, -5, 0, 5, 10)]
        self.check_network(peaks, [[x, 0, 600] for x in range(-10, 11)])

    def test_off_axis_population(self):
        peaks = [[-7, -3], [4, -5], [8, 4], [-5, 4]]
        self.check_network(peaks, [[x, y, 3000] for x in range(-6, 6) for y in range(-4, 5)])

    def test_sparse_box(self):
        self.check_network([[-29, -29], [29, 28], [28, -28]],
                           [[-29, -29, 200], [29, 28, 40], [0, 12, 3000]])


if __name__ == "__main__":
    unittest.main()
