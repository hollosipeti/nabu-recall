"""Differential rank tests for float64 dense and inverted lexical search."""
import sys
import unittest
import random
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"qa"))
from hybrid_search import Document,HybridIndex
from hybrid_search_vectorized import VectorizedHybridIndex


class VectorizedTests(unittest.TestCase):
    def test_exact_paired_rank_with_ties(self):
        rng=random.Random(310)
        docs=[Document("memory" if i%2 else "turn",i,
                       ["Kék láda a garázsban","Piros láda a kamrában",
                        "Milyen színű a doboz?","Kávé két cukorral"][i%4])
              for i in range(1,301)]
        vectors={(d.kind,d.id):([1,0,0] if d.id%5==0 else
                                [rng.random() for _ in range(3)]) for d in docs}
        a=HybridIndex(docs,precomputed=vectors)
        b=VectorizedHybridIndex(docs,precomputed=vectors)
        for query in ("kék láda","KAVE","Piros doboz","???","garázsban"):
            for k in (1,20,40,80,160):
                self.assertEqual(a.rank_vector(query,[1,0,0],limit=k),
                                 b.rank_vector(query,[1,0,0],limit=k))

    def test_near_ties_and_empty_kind(self):
        docs=[Document("memory",i,"ugyanaz") for i in range(1,60)]
        vectors={(d.kind,d.id):[1,1+d.id*1e-15,0] for d in docs}
        a=HybridIndex(docs,precomputed=vectors)
        b=VectorizedHybridIndex(docs,precomputed=vectors)
        self.assertEqual(a.rank_vector("ugyanaz",[1,1,0],limit=20),
                         b.rank_vector("ugyanaz",[1,1,0],limit=20))
