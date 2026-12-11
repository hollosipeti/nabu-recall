"""Experimental, read-only Hungarian hybrid retrieval. Not an APP runtime import."""
from dataclasses import dataclass
from math import fsum, isfinite, sqrt
from collections import Counter
import re
import unicodedata


def fold(text):
    return "".join(c for c in unicodedata.normalize("NFKD", text.casefold())
                   if not unicodedata.combining(c))


def features(text):
    """Accent-tolerant tokens plus character trigrams; no hand-coded synonyms."""
    words = re.findall(r"[^\W_]+", fold(text))
    counts = Counter("w:" + w for w in words if len(w) >= 2)
    for word in words:
        if len(word) >= 3:
            counts.update("g:" + word[i:i+3] for i in range(len(word)-2))
    return counts


def unit(vector):
    vals = tuple(float(v) for v in vector)
    if not vals or not all(isfinite(v) for v in vals):
        raise ValueError("Invalid embedding")
    norm = sqrt(fsum(v*v for v in vals))
    if not isfinite(norm) or norm <= 0:
        raise ValueError("Invalid embedding norm")
    return tuple(v/norm for v in vals)


def cosine(a, b):
    if len(a) != len(b):
        raise ValueError("Embedding dimension mismatch")
    return fsum(x*y for x,y in zip(a,b))


@dataclass(frozen=True)
class Document:
    kind: str
    id: int
    text: str

    def __post_init__(self):
        if self.kind not in ("memory", "turn") or type(self.id) is not int or not isinstance(self.text,str) or not self.text.strip():
            raise ValueError("Invalid document")


class HybridIndex:
    """Immutable synthetic corpus, vectors prepared once in RAM.

    The encoder takes a list of strings and returns one vector per string.
    An invalid index or query vector raises; no silent lexical-only success.
    No model downloads, database writes, or decisions about current facts here.
    """
    def __init__(self, documents, encode=None, batch_size=32, *, precomputed=None):
        self.documents = tuple(documents)
        if not self.documents or len(self.documents)>10000 or not 1<=batch_size<=128:
            raise ValueError("Invalid corpus size or batch")
        keys = [(d.kind,d.id) for d in self.documents]
        if len(keys) != len(set(keys)):
            raise ValueError("Duplicate document identity")
        self.encode = encode
        self.lexical = [features(d.text) for d in self.documents]
        self.lexical_norm = [sqrt(fsum(v*v for v in x.values())) for x in self.lexical]
        self.vectors = []
        if precomputed is not None:
            if set(precomputed) != set(keys):
                raise ValueError("Incomplete precomputed corpus")
            self.vectors = [unit(precomputed[key]) for key in keys]
        else:
            if not callable(encode):
                raise ValueError("Missing encoder")
            for start in range(0,len(self.documents),batch_size):
                batch = self.documents[start:start+batch_size]
                vectors = list(encode(["passage: "+d.text for d in batch]))
                if len(vectors)!=len(batch):
                    raise ValueError("Incomplete embedding batch")
                self.vectors.extend(unit(v) for v in vectors)
        if len({len(v) for v in self.vectors}) != 1:
            raise ValueError("Inconsistent embedding dimensions")

    def rank(self, query, *, limit=20):
        if not isinstance(query,str) or not query.strip() or len(query)>4000 or not 1<=limit<=160:
            raise ValueError("Invalid query or limit")
        vectors = list(self.encode(["query: "+query]))
        if len(vectors)!=1:
            raise ValueError("Invalid query embedding count")
        return self.rank_vector(query,vectors[0],limit=limit)

    def _scores(self, q, tokens, norm, subset, limit):
        sparse={i: fsum(v*self.lexical[i].get(k,0) for k,v in tokens.items())/(norm*self.lexical_norm[i])
                if norm and self.lexical_norm[i] else 0.0 for i in subset}
        dense={i:cosine(q,self.vectors[i]) for i in subset}
        return sparse,dense

    def rank_vector(self, query, vector, *, limit=20):
        if not isinstance(query,str) or not query.strip() or len(query)>4000 or not 1<=limit<=160:
            raise ValueError("Invalid query or limit")
        q = unit(vector)
        if len(q) != len(self.vectors[0]):
            raise ValueError("Embedding dimension mismatch")
        tokens = features(query)
        norm = sqrt(fsum(v*v for v in tokens.values()))
        results={}
        for kind in ("memory","turn"):
            subset=[i for i,d in enumerate(self.documents) if d.kind==kind]
            sparse,dense=self._scores(q,tokens,norm,subset,limit)
            lex=sorted((i for i in subset if sparse[i]>0),key=lambda i:(-sparse[i],self.documents[i].id))
            sem=sorted(subset,key=lambda i:(-dense[i],self.documents[i].id))
            # RRF combines ranks, not incomparable lexical and embedding scores.
            # Score/margin are diagnostics only, never confidence or truth.
            scores=Counter()
            for ranking in (lex[:limit],sem[:limit]):
                for rank,i in enumerate(ranking,1):
                    scores[i]+=1/(60+rank)
            combined=sorted(scores,key=lambda i:(-scores[i],-sparse[i],-dense[i],self.documents[i].id))[:limit]
            results[kind]={"lexical":[self.documents[i].id for i in lex[:limit]],
                           "semantic":[self.documents[i].id for i in sem[:limit]],
                           "hybrid":[self.documents[i].id for i in combined],
                           "best_semantic_score":dense[sem[0]] if sem else None,
                           "semantic_margin":dense[sem[0]]-dense[sem[1]] if len(sem)>1 else None}
        return results
