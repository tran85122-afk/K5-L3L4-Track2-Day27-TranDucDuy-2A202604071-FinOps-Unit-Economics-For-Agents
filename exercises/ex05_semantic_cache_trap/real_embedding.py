"""Bài 5 (tuỳ chọn): đo bẫy near-miss bằng embedding Gemini thật.

Cần biến môi trường GEMINI_API_KEY. Gọi REST API trực tiếp nên không cần cài google-genai.

    python ex05_semantic_cache_trap/real_embedding.py
"""

from __future__ import annotations

import json
import os
import urllib.request

import numpy as np

from trap import embed, entity_guard, evaluate_threshold, load_pairs, score_pairs

URL = "https://generativelanguage.googleapis.com/v1beta/models/gemini-embedding-001:embedContent"


def get_embedding(text: str) -> np.ndarray:
    body = json.dumps({"content": {"parts": [{"text": text}]}}).encode("utf-8")
    req = urllib.request.Request(URL, data=body, method="POST", headers={
        "Content-Type": "application/json",
        "x-goog-api-key": os.environ["GEMINI_API_KEY"],
    })
    with urllib.request.urlopen(req, timeout=30) as resp:
        return np.array(json.load(resp)["embedding"]["values"])


def summary(name: str, scored: list[dict]) -> None:
    same = [s["similarity"] for s in scored if s["same_answer"]]
    diff = [s["similarity"] for s in scored if not s["same_answer"]]
    print(f"\n### {name}")
    print(f"paraphrase : min {min(same):.3f}  mean {np.mean(same):.3f}  max {max(same):.3f}")
    print(f"near-miss  : min {min(diff):.3f}  mean {np.mean(diff):.3f}  max {max(diff):.3f}")
    print(f"{'ngưỡng':>6} | {'hits':>4} | {'true':>4} | {'false':>5} | {'false-hit rate':>14} | với entity guard")
    for th in (0.80, 0.85, 0.90, 0.95, 0.97, 0.99):
        r = evaluate_threshold(scored, th)
        g = evaluate_threshold(scored, th, guard=entity_guard)
        print(f"{th:>6.2f} | {r['hits']:>4} | {r['true_hits']:>4} | {r['false_hits']:>5} | "
              f"{r['false_hit_rate']:>14.0%} | {g['hits']} hits, {g['false_hits']} false")


if __name__ == "__main__":
    pairs = load_pairs()
    trigram = score_pairs(pairs, embed_fn=embed)
    gemini = score_pairs(pairs, embed_fn=get_embedding)
    print(f"{'trigram':>7} | {'gemini':>6} | {'nhãn':<11} | cặp câu")
    for t, g in sorted(zip(trigram, gemini), key=lambda x: -x[1]["similarity"]):
        tag = "cùng đáp án" if g["same_answer"] else "KHÁC đáp án"
        print(f"{t['similarity']:>7.3f} | {g['similarity']:>6.3f} | {tag:<11} | {g['cached']}  ||  {g['incoming']}")
    summary("Trigram (offline)", trigram)
    summary("Gemini gemini-embedding-001", gemini)
