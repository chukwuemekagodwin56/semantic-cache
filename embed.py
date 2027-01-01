"""all-MiniLM-L6-v2 on CPU via ONNX Runtime: mean pooling, L2-normalised."""
import os
import numpy as np, onnxruntime as ort
from tokenizers import Tokenizer

DIR = os.environ.get("MODEL_DIR", "./package")
_tok = Tokenizer.from_file(f"{DIR}/tokenizer.json")
_tok.no_padding()
_tok.enable_truncation(max_length=256)
_sess = ort.InferenceSession(f"{DIR}/model.onnx", providers=["CPUExecutionProvider"])
_names = {i.name for i in _sess.get_inputs()}

def embed(text, **_):
    e = _tok.encode(text)
    feed = {"input_ids": e.ids, "attention_mask": e.attention_mask, "token_type_ids": e.type_ids}
    out = _sess.run(None, {k: np.array([v], dtype=np.int64) for k, v in feed.items() if k in _names})[0][0]
    mask = np.array(e.attention_mask)[:, None]          # ignore any padding tokens
    v = (out * mask).sum(axis=0) / mask.sum()
    return (v / np.linalg.norm(v)).astype("float32")