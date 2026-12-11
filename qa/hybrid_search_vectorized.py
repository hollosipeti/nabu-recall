"""Dev-only exact-ranking candidate: sparse postings + float64 dense matrix.

No change to the FP32 encoder or RRF. Native dot products are used to locate
candidates, with reference fsum scores recomputed around the cut and on every
lexical shortlist entry. Paired tests must detect any remaining rank drift.
"""
from collections import defaultdict
import numpy as np
from hybrid_search import HybridIndex, cosine


class VectorizedHybridIndex(HybridIndex):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.matrix = np.asarray(self.vectors,dtype=np.float64)
        self.matrix.setflags(write=False)
        self.postings = {"memory":defaultdict(list),"turn":defaultdict(list)}
        self.indices = {}
        for kind in ("memory","turn"):
            self.indices[kind] = np.asarray([i for i,d in enumerate(self.documents)
                                              if d.kind==kind],dtype=np.intp)
        for i,doc in enumerate(self.documents):
            for token,count in self.lexical[i].items():
                self.postings[doc.kind][token].append((i,count))

    def _scores(self,q,tokens,norm,subset,limit):
        if not subset:
            return {},{}
        kind=self.documents[subset[0]].kind
        totals=defaultdict(int)
        # Exact integer numerators: same token/trigram weights as reference.
        for token,count in tokens.items():
            for i,frequency in self.postings[kind].get(token,()):
                totals[i]+=count*frequency
        sparse={i:totals.get(i,0)/(norm*self.lexical_norm[i])
                if norm and self.lexical_norm[i] else 0.0 for i in subset}
        # einsum avoids the overhead of launching a BLAS thread pool per small
        # matrix-vector multiplication. No float32 conversion of stored vectors.
        values=np.einsum("ij,j->i",self.matrix,np.asarray(q,dtype=np.float64),
                         optimize=False)
        dense={i:float(values[i]) for i in subset}
        # Include the semantic cut plus diagnostics top-2 and an error band.
        # With unit vectors of this dimension 1e-12 is deliberately conservative.
        # Recompute exact dense scores for every RRF candidate and all near ties.
        ordered=sorted(subset,key=lambda i:(-dense[i],self.documents[i].id))
        cut=dense[ordered[min(len(ordered),max(2,limit))-1]]
        exact={i for i in subset if dense[i]>=cut-1e-12}
        exact.update(sorted((i for i in subset if sparse[i]>0),
                            key=lambda i:(-sparse[i],self.documents[i].id))[:limit])
        for i in exact:
            dense[i]=cosine(q,self.vectors[i])
        return sparse,dense
