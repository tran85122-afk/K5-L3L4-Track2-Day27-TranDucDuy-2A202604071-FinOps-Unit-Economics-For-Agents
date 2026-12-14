"""Bài 4 (tuỳ chọn): thí nghiệm thứ tự prefix trên llama.cpp (llama-server).

Mỗi lần chạy một layout trên server vừa khởi động lại (KV cache trống):

    python ex04_prompt_caching/llama_prefix_lab.py --layout stable_first
    python ex04_prompt_caching/llama_prefix_lab.py --layout order_first
"""

from __future__ import annotations

import argparse
import json
import math
import time
import urllib.request

from caching import SEGMENT_TOKENS

ORDERS = ["A1", "B2", "C3", "A1", "B2", "D4", "E5", "F6", "G7", "H8"]
BLOCKS = {
    "system": "Bạn là agent chăm sóc khách hàng của cửa hàng. Quy tắc số {i}: trả lời lịch sự, ngắn gọn, đúng chính sách. ",
    "policy": "Điều {i}. Hàng lỗi được đổi trong 7 ngày, hoàn tiền trong 5 ngày làm việc, phí ship nội thành 20 nghìn đồng. ",
    "tools": '{{"name": "tool_{i}", "description": "Tra cứu đơn hàng, hoàn tiền, đổi địa chỉ", "parameters": {{"order_id": "string"}}}} ',
    "question": "Khách hỏi: đơn hàng của tôi đang ở đâu, khi nào giao, có được đổi địa chỉ không? Lần {i}. ",
}


def post(url: str, path: str, payload: dict) -> dict:
    req = urllib.request.Request(url + path, data=json.dumps(payload).encode("utf-8"), method="POST",
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as resp:
        return json.load(resp)


def n_tokens(url: str, text: str) -> int:
    return len(post(url, "/tokenize", {"content": text})["tokens"])


def build_segment(url: str, name: str, target: int) -> str:
    per_block = n_tokens(url, BLOCKS[name].format(i=0))
    return "".join(BLOCKS[name].format(i=i) for i in range(math.ceil(target / per_block)))


def build_prompt(fixed: dict, order_id: str, layout: str) -> tuple[str, int]:
    order = f"Mã đơn: {order_id}. Khách hàng KH-{order_id}. "
    stable = fixed["system"] + fixed["policy"] + fixed["tools"]
    if layout == "stable_first":
        return stable + order + fixed["question"], len(stable)
    return order + stable + fixed["question"], len(order + stable)


def run(url: str, layout: str) -> dict:
    fixed = {name: build_segment(url, name, SEGMENT_TOKENS[name]) for name in BLOCKS}
    stable_tokens = n_tokens(url, fixed["system"] + fixed["policy"] + fixed["tools"])
    rows = []
    for order_id in ORDERS:
        prompt, _ = build_prompt(fixed, order_id, layout)
        start = time.perf_counter()
        res = post(url, "/completion", {"prompt": prompt, "n_predict": 1, "cache_prompt": True,
                                        "temperature": 0})
        wall_ms = (time.perf_counter() - start) * 1000
        t = res["timings"]
        cached = t.get("cache_n", 0)
        total = cached + t["prompt_n"]
        rows.append({"order_id": order_id, "prompt_tokens": total, "cached_tokens": cached,
                     "processed_tokens": t["prompt_n"], "prefill_ms": round(t["prompt_ms"], 1),
                     "ttft_ms": round(wall_ms, 1), "hit": cached >= 0.9 * stable_tokens})
    hits = sum(r["hit"] for r in rows)
    token_hit = sum(r["cached_tokens"] for r in rows) / sum(r["prompt_tokens"] for r in rows)
    ttfts = sorted(r["ttft_ms"] for r in rows)
    return {"layout": layout, "stable_prefix_tokens": stable_tokens, "rows": rows,
            "hits": hits, "misses": len(rows) - hits, "token_hit_rate": round(token_hit, 4),
            "ttft_ms_median": ttfts[len(ttfts) // 2], "ttft_ms_max": ttfts[-1],
            "ttft_ms_mean": round(sum(ttfts) / len(ttfts), 1)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://localhost:8099")
    parser.add_argument("--layout", choices=["stable_first", "order_first"], required=True)
    args = parser.parse_args()
    result = run(args.url, args.layout)
    print(f"Layout {result['layout']} (prefix ổn định ≈ {result['stable_prefix_tokens']} tokens)")
    print(f"{'order':>5} | {'prompt':>6} | {'cached':>6} | {'xử lý':>6} | {'prefill ms':>10} | {'TTFT ms':>8} | hit")
    for r in result["rows"]:
        print(f"{r['order_id']:>5} | {r['prompt_tokens']:>6} | {r['cached_tokens']:>6} | {r['processed_tokens']:>6} | "
              f"{r['prefill_ms']:>10.1f} | {r['ttft_ms']:>8.1f} | {'HIT' if r['hit'] else 'miss'}")
    print(f"=> {result['hits']} hit / {result['misses']} miss, token hit rate {result['token_hit_rate']:.1%}, "
          f"TTFT median {result['ttft_ms_median']:.0f} ms, mean {result['ttft_ms_mean']:.0f} ms")
    with open(f"llama_prefix_{args.layout}.json", "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
