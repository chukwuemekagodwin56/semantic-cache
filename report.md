# Semantic caching: latency, cost and correctness

## Summary

On 30 support-FAQ queries, a plain similarity cache could not be both useful and safe. At threshold 0.80, GPTCache answered 13 queries from cache and **4 of those answers were wrong**. It reached zero wrong answers only at 0.95, where it served 5 of a possible 16 hits.

The reason is that some opposite questions score higher than true paraphrases:

| Pair | Cosine | Same answer? |
|---|---|---|
| enable / disable two-factor authentication | 0.882 | No |
| monthly / annual plan cost | 0.841 | No |
| "reset my password" / "I forgot my password" | 0.829 | Yes |
| "refund policy" / "money back" | 0.518 | Yes |

No single threshold separates these.

**Recommendation:** turn on provider prompt caching first. Add semantic caching only for a narrow set of stable, non-personal FAQs, with scoping, expiry and a reviewed false-hit rate.

## Comparison

| | GPTCache | Redis vector (RedisVL `SemanticCache`) | Custom | Provider prompt caching |
|---|---|---|---|---|
| What is reused | Whole response | Whole response | Whole response | Processing of an identical prompt prefix |
| Model call on a hit | None | None | None | Yes |
| Can serve another question's answer | Yes | Yes | Yes | No |
| Expiry and scoping | Eviction and sessions; check they cover your needs | TTL and filterable fields | You build it | 5-minute or 1-hour TTL, exact prefix |
| Shared across app instances | Needs a shared backend | Yes | You build it | Handled by the provider |
| Operations | Library plus stores | A Redis server with vector search | Least code to start, most to own | None |
| Tested here | Yes | No (documentation only) | Yes | No (price arithmetic only) |

**GPTCache.** Fast to prototype. The latest PyPI release I found is 0.1.44 (August 2024), so check maintenance before adopting it. It also tries to `pip install` missing dependencies at runtime, which failed here and is a poor fit for locked-down production images.

**Redis.** The likely choice if you already run Redis. `SemanticCache` takes a cosine *distance* threshold (default 0.1, about 0.90 similarity), a TTL and filterable fields. Changing the store does not fix the false hits above, which come from the embeddings.

**Custom.** The brute-force cache in `run.py` matched GPTCache's hit counts at all six thresholds. It has no persistence, eviction or concurrency control.

**Provider prompt caching** (Claude figures). A cache read on Sonnet 5.6 costs $0.10 per million tokens against $2 for normal input. A 5-minute write costs $2.50. The minimum cacheable prefix on this model is 512 tokens. Other providers differ and were not checked.

## Method

- **Workload:** 30 hand-written queries in `workload.py`, 14 distinct intents, so at most 16 correct hits. It includes deliberate traps.
- **Embedding:** all-MiniLM-L6-v2 (ONNX, CPU). This is not GPTCache's default model.
- **Cache:** GPTCache 0.1.44 with SQLite and FAISS, scored by cosine similarity.
- **No LLM was called.** A miss stores the intent label, so a wrong answer is a hit whose label differs from the query's.

## Results

### Hit rate by threshold

GPTCache and the custom cache gave the same counts.

| Threshold | Hits | Correct | Wrong | Precision | With guard: correct / wrong |
|---|---|---|---|---|---|
| 0.70 | 14 (47%) | 9 | 5 | 64% | 12 / 0 |
| 0.75 | 14 (47%) | 9 | 5 | 64% | 10 / 0 |
| 0.80 | 13 (43%) | 9 | 4 | 69% | 10 / 0 |
| 0.85 | 10 (33%) | 8 | 2 | 80% | 8 / 0 |
| 0.90 | 7 (23%) | 6 | 1 | 86% | 6 / 0 |
| 0.95 | 5 (17%) | 5 | 0 | 100% | 5 / 0 |

Over 200 random arrival orders (custom cache, no guard), mean hits / wrong were 14 / 5 at 0.75, 11.9 / 3.1 at 0.80 and 7 / 1 at 0.90.

### The guard does not generalise

The guard rejects a hit when numbers differ or when a listed opposite pair appears. I wrote it knowing the traps, so its zero wrong answers is **not evidence of safety**. On five new pairs it caught none:

| Unseen pair | Cosine |
|---|---|
| bill in March / May | 0.912 |
| ship to Austria / Australia | 0.769 |
| upgrade / downgrade plan | 0.696 |
| add / remove team member | 0.667 |
| discount for students / nonprofits | 0.602 |

All five would be false hits at a threshold at or below their score, if the first question were already cached.

### Latency (cache overhead only, milliseconds)

| | Hit p50 / p95 | Miss + insert p50 / p95 |
|---|---|---|
| GPTCache | 43.3 / 79.7 | 52.7 / 92.2 |
| Custom | 8.3 / 13.7 | 8.6 / 12.6 |

Measured on Windows with Python 3.12, in a single run. GPTCache's median hit took about five times as long as the custom cache's. I did not profile why. Its miss path also embeds the query twice here, because `get` and `put` are separate calls. These figures pool all thresholds and use a tiny cache, so they say nothing about scale.

A hit avoids the model call entirely. Model latency was not measured; if a call takes 1 second, GPTCache's miss overhead is about 5% at the median and 9% at p95.

### Cost per 1,000 requests

Assumptions: Claude Sonnet 5.6 ($2 input, $10 output per million tokens), 1,500-token system prompt, 30-token question, 250-token answer. The prompt-cache column assumes the prefix stays warm and ignores write costs. Embedding and cache hosting are excluded.

| Semantic hit rate | No prompt cache | With prompt cache |
|---|---|---|
| 0% | $5.56 | $2.71 |
| 20% | $4.45 | $2.17 |
| 40% | $3.34 | $1.63 |
| 60% | $2.22 | $1.08 |

Prompt caching alone saves about 51% under these assumptions, with no risk of answering the wrong question. A 40% semantic hit rate on top saves another $1.08 per 1,000 requests, or about $1,080 per million. Weigh that against the cost of wrong answers.

## When NOT to use semantic caching

- **Fast-moving knowledge** (prices, policies, incidents, releases). Similarity says nothing about whether an answer is still true. A TTL only limits how long it stays wrong; also invalidate when the source changes.
- **Personalised responses** (balances, orders, account state). One user can receive another's data. If you must cache, filter by tenant and user before the similarity search.
- **Dates, numbers, names and negations.** One word changes the answer and may barely move the embedding, as March/May shows.
- **Actions and tool calls.** "Cancel my order" must run for this user now, not replay an earlier confirmation.
- **Multi-turn chat.** "What about the annual one?" depends on history that the query text does not carry.
- **High-stakes answers** (medical, legal, financial, security).
- **Low repetition.** You pay the lookup on every miss and save little.

## What to trace

`trace.jsonl` records, per query: hit or miss, intent, served intent, correctness and cache latency. It is a local file, not yet exported to Langfuse or Phoenix.

In production, also record similarity score, matched query, entry age, threshold and knowledge-base version. Real traffic has no intent labels, so sample hits for human or judge review. Alert on the false-hit rate, not only the hit rate, because a looser threshold makes hit rate look better while answers get worse.

## Limitations

- Small synthetic workload with traps planted on purpose. The hit and error rates are not predictions for real traffic.
- Thresholds were compared on the same data they are reported on.
- One embedding model. A larger model or a reranker or verifier step may separate the pairs better; neither was tested.
- No staleness or TTL experiment, no Redis run, no real LLM calls.

## Reproduce

Windows PowerShell, Python 3.12:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install gptcache==0.1.44 faiss-cpu onnxruntime "tokenizers<1" sqlalchemy numpy
New-Item -ItemType Directory -Force package
$base = "https://huggingface.co/Xenova/all-MiniLM-L6-v2/resolve/751bff37182d3f1213fa05d7196b954e230abad9"
Invoke-WebRequest "$base/onnx/model.onnx" -OutFile package\model.onnx
Invoke-WebRequest "$base/tokenizer.json" -OutFile package\tokenizer.json
Get-FileHash .\package\model.onnx -Algorithm SHA256
python run.py
```

The model is [Xenova/all-MiniLM-L6-v2](https://huggingface.co/Xenova/all-MiniLM-L6-v2) from Hugging Face. Its SHA-256 should start with `759c3cd2` and end with `9c46e`. The results were first produced in a Linux sandbox and then reproduced on Windows with a matching hash and identical hit counts. The latency figures are from the Windows run.

## Sources

- [Claude pricing](https://platform.claude.com/docs/en/about-claude/pricing)
- [RedisVL cache API](https://redis.io/docs/latest/develop/ai/redisvl/0.33.0/api/cache/)
- [GPTCache package page](https://snyk.io/advisor/python/gptcache)