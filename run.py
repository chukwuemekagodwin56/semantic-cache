"""Replay the workload through GPTCache and a small custom cache; sweep thresholds."""
import csv, json, random, re, shutil, tempfile, time, statistics as st
import numpy as np
from gptcache import Cache, Config
from gptcache.adapter.api import get, put
from gptcache.manager import CacheBase, VectorBase, get_data_manager
from gptcache.processor.pre import get_prompt
from gptcache.similarity_evaluation import SimilarityEvaluation
from embed import embed
from workload import QUERIES

THRESHOLDS = [0.70, 0.75, 0.80, 0.85, 0.90, 0.95]

class Cosine(SimilarityEvaluation):
    """FAISS returns squared L2; for unit vectors cosine = 1 - d/2."""
    def evaluation(self, src, cached, **_):
        return max(0.0, 1.0 - float(cached["search_result"][0]) / 2.0)
    def range(self):
        return 0.0, 1.0

class GPTC:
    def __init__(self, threshold):
        self.dir = tempfile.mkdtemp()
        self.c = Cache()
        self.c.init(pre_embedding_func=get_prompt, embedding_func=embed,
            data_manager=get_data_manager(
                CacheBase("sqlite", sql_url=f"sqlite:///{self.dir}/c.db"),
                VectorBase("faiss", dimension=384, index_path=f"{self.dir}/faiss.index")),
            similarity_evaluation=Cosine(),
            config=Config(similarity_threshold=threshold))
    def get(self, q): return get(q, cache_obj=self.c)
    def put(self, q, a): put(q, a, cache_obj=self.c)

OPPOSITES = [("enable","disable"), ("on","off"), ("monthly","annual"), ("monthly","yearly"),
             ("order","subscription"), ("account","data")]

def conflicts(a, b):
    wa, wb = (set(re.findall(r"[a-z0-9]+", s.lower())) for s in (a, b))
    if {w for w in wa if w.isdigit()} != {w for w in wb if w.isdigit()}: return True
    return any((x in wa and y in wb and y not in wa) or (y in wa and x in wb and x not in wa)
               for x, y in OPPOSITES)

class Custom:
    """Brute-force cosine; optional lexical guard on the best candidates."""
    def __init__(self, threshold, guard):
        self.t, self.guard, self.items, self.last = threshold, guard, [], None
    def get(self, q):
        v = embed(q); self.last = (q, v)
        for s, cq, a in sorted(((float(v @ cv), cq, a) for cq, cv, a in self.items), reverse=True):
            if s < self.t: break
            if not (self.guard and conflicts(q, cq)): return a
        return None
    def put(self, q, a):
        v = self.last[1] if self.last and self.last[0] == q else embed(q)
        self.items.append((q, v, a))

def replay(cache, queries, trace=None):
    hits = wrong = 0; hit_ms = []; miss_ms = []
    for intent, q in queries:
        t = time.perf_counter(); ans = cache.get(q); ms = (time.perf_counter() - t) * 1000
        if ans is None:
            t = time.perf_counter(); cache.put(q, intent); ms += (time.perf_counter() - t) * 1000
            miss_ms.append(ms)
        else:
            hits += 1; wrong += ans != intent; hit_ms.append(ms)
        if trace is not None:
            trace.append(dict(query=q, intent=intent, hit=ans is not None, served_intent=ans,
                              wrong=ans is not None and ans != intent, cache_ms=round(ms, 2)))
    return dict(hits=hits, correct=hits - wrong, wrong=wrong, hit_ms=hit_ms, miss_ms=miss_ms)

embed("warm up")
kinds = {"gptcache": lambda t: GPTC(t), "custom": lambda t: Custom(t, False),
         "custom+guard": lambda t: Custom(t, True)}
rows, lat = [], {k: ([], []) for k in kinds}
for name, make in kinds.items():
    for t in THRESHOLDS:
        r = replay(make(t), QUERIES)
        lat[name][0].extend(r["hit_ms"]); lat[name][1].extend(r["miss_ms"])
        rows.append(dict(cache=name, threshold=t, hits=r["hits"], correct=r["correct"], wrong=r["wrong"],
                         hit_rate=round(r["hits"] / len(QUERIES), 3),
                         precision=round(r["correct"] / r["hits"], 3) if r["hits"] else ""))
with open("results.csv", "w", newline="") as f:
    w = csv.DictWriter(f, rows[0]); w.writeheader(); w.writerows(rows)
for r in rows: print(*r.values())
print("max possible hits", len(QUERIES) - len({i for i, _ in QUERIES}))

for name, (h, m) in lat.items():
    for label, xs in (("hit", h), ("miss+insert", m)):
        print(name, label, "p50", round(st.median(xs), 2), "p95", round(float(np.percentile(xs, 95)), 2), "n", len(xs))

import embed as _e, functools
embed = functools.lru_cache(maxsize=None)(_e.embed)   # latency already measured above
print("-- order sensitivity (custom, 200 shuffles)")
for t in (0.75, 0.80, 0.90):
    rng = random.Random(0); res = []
    for _ in range(200):
        qs = QUERIES[:]; rng.shuffle(qs); res.append(replay(Custom(t, False), qs))
    print(t, "hits", round(st.mean(r["hits"] for r in res), 1), "wrong", round(st.mean(r["wrong"] for r in res), 1))

print("-- trap pairs")
for a, b in [(2,7),(5,10),(6,11),(17,18),(20,25)]:
    qa, qb = QUERIES[a-1][1], QUERIES[b-1][1]
    print(round(float(embed(qa) @ embed(qb)), 3), "|", qa, "|", qb)
print("-- true paraphrases")
for a, b in [(1,8),(3,13),(9,16),(14,21),(20,27),(5,15)]:
    qa, qb = QUERIES[a-1][1], QUERIES[b-1][1]
    print(round(float(embed(qa) @ embed(qb)), 3), "|", qa, "|", qb)

print("-- held-out traps (written after the guard was fixed)")
for a, b in [("How do I upgrade my plan?", "How do I downgrade my plan?"),
             ("How do I add a team member?", "How do I remove a team member?"),
             ("Do you ship to Austria?", "Do you ship to Australia?"),
             ("Is there a discount for students?", "Is there a discount for nonprofits?"),
             ("What was my bill in March?", "What was my bill in May?")]:
    print(round(float(embed(a) @ embed(b)), 3), "guard catches" if conflicts(a, b) else "guard MISSES", "|", a, "|", b)

with open("trace.jsonl", "w") as f:
    tr = []; replay(GPTC(0.80), QUERIES, tr)
    for x in tr: f.write(json.dumps(x) + "\n")
for x in tr:
    if x["hit"]: print("WRONG" if x["wrong"] else "ok   ", x["intent"], "<-", x["served_intent"], "|", x["query"])

# Cost model (assumed token counts; Claude Sonnet 5.6 list prices, $/MTok)
IN, OUT, READ = 2.0, 10.0, 0.10
SYS, Q, A = 1500, 30, 250
plain = ((SYS + Q) * IN + A * OUT) / 1e6
pc = (SYS * READ + Q * IN + A * OUT) / 1e6   # warm prefix, write cost ignored
print("-- $ per 1,000 requests")
for h in (0.0, 0.2, 0.4, 0.6):
    print(f"hit {h:.0%}: no prompt cache {plain*(1-h)*1000:.2f}  with prompt cache {pc*(1-h)*1000:.2f}")