from math import log2
from unittest import TestCase

from medir_fusion import calidad


class Metricas(TestCase):
    def test_sin_doble_conteo(self):
        self.assertEqual(calidad([1, 2], [1, 2]), (1, 1))
        self.assertEqual(calidad([1], [3, 1], k=1), (0, 0))
        rr, ndcg = calidad([1, 2], [3, 2, 2])
        self.assertEqual(rr, 0.5)
        self.assertAlmostEqual(ndcg, (1 / log2(3)) / (1 + 1 / log2(3)))
