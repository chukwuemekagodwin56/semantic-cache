# Semantic caching: latency, cost and correctness

A minimal semantic cache for support-FAQ queries, built with GPTCache and compared with a small custom cache. It measures hit rate, wrong answers and cache latency.

The full comparison (GPTCache, Redis vector, custom, provider prompt caching) and "when NOT to use semantic caching" are in [report.md](report.md).

## Key result

On 30 queries at similarity threshold 0.80, GPTCache had 13 cache hits, 4 of them wrong. At 0.95 it had 5 hits and none wrong. Some opposite questions (enable/disable 2FA) score higher than real paraphrases.

## Files

| File | Purpose |
|---|---|
| `run.py` | Runs the threshold sweep, latency, trap pairs and cost model |
| `embed.py` | Local all-MiniLM-L6-v2 embeddings (ONNX, CPU) |
| `workload.py` | The 30 test queries with intent labels |
| `report.md` | Comparison, results and limitations |
| `results.csv` | Hits and wrong answers by threshold |
| `trace.jsonl` | Per-query trace at threshold 0.80 |

## Setup (Windows PowerShell)

Requires Python 3.12 and Node.js (for `npm`).

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install gptcache==0.1.44 faiss-cpu onnxruntime "tokenizers<1" sqlalchemy numpy
npm.cmd pack "@maycombhq/embed-model@2.0.0-beta.1"
tar -xzf maycombhq-embed-model-2.0.0-beta.1.tgz
Get-FileHash .\package\model.onnx -Algorithm SHA256
```

The hash should start with `759C3CD2` and end with `9C46E`.

If activation is blocked, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` and try again.

## Run

```powershell
python run.py
```

This rewrites `results.csv` and `trace.jsonl`.

## Limitations

- No LLM is called. Costs are calculated from list prices and assumed token counts.
- Redis was compared from documentation only.
- The workload is small, synthetic and includes deliberate traps.
- The embedding model is a third-party npm repackaging and is not GPTCache's default.
- Published latency figures come from a 1 vCPU Linux sandbox and will differ on other machines.