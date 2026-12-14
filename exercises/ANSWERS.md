# Bài làm Ngày 27 · FinOps

Họ tên: Trần Đức Duy
Mã sinh viên: 2A202604071

Kết quả chạy: `pytest -q` → **55 passed**. 

Output nộp kèm: `cost_ledger.txt` (bài 1), `showback.md` (bài 2),
`pareto.csv` + biểu đồ `pareto.svg` (bài 3, vẽ bằng `ex03_cascade_pareto/plot_pareto.py`), `gate_results.txt` (bài 7, cả 4 ứng viên). Bonus: `llama_prefix_*.json` (bài 4), `gemini_embedding_results.txt` (bài 5).

## Bài 1 · Unit economics

1. Per call: A (Sonnet) $0.0100, B (Haiku) $0.0005, tức **B rẻ hơn 20 lần**. Per resolved ticket: A $0.1652, B $0.6486,
   tức **B đắt hơn ≈ 3.9 lần**. Với B, tổng cost 100 ticket là $45.40, trong đó **escalation sang người chiếm $45.00 (≈ 99%)**
   (30 ticket × $1.50). Model call chỉ $0.20 và tool $0.20. Với A: 100 × ($0.03 + $0.002) = $3.20 cộng 8 × $1.50 = $12 → $15.20 / 92.
2. Gọi h là chi phí escalation. A = (3.2 + 8h)/92, B = (0.4 + 30h)/70. Cho bằng nhau: 70(3.2 + 8h) = 92(0.4 + 30h)
   → 187.2 = 2200h → **h ≈ $0.085/ticket**. Khi đó cả hai ≈ $0.0422/resolved ticket. Escalation đắt hơn $0.085 thì A thắng;
   thực tế một lần người xử lý tốn hơn nhiều mức này, nên A gần như luôn rẻ hơn.
3. "Per token" hay "requests served" chỉ đo phần LLM, bỏ qua số call mỗi ticket (B cần 4 call so với 3 của A), tool cost và
   quan trọng nhất là **kết quả**: ticket không giải quyết được vẫn tốn tiền và đẩy cost sang người. Model rẻ per call nhưng
   resolution thấp (70% so với 92%) làm mẫu số nhỏ lại và tử số tăng. Đơn vị đúng là cost per *outcome* (resolved ticket).

## Bài 2 · Visibility & attribution

1. Report (chỉ prod, tổng $0.3237): **acme $0.1320 (40.8%)**, lawfirm $0.1160 (35.8%), startup_x $0.0487 (15.1%),
   `(untagged)` $0.0270 (8.3%). Câu trả lời "acme tốn nhất" **chưa chắc chắn**: phần untagged ($0.027, đến từ req-012 thiếu
   tenant) lớn hơn khoảng cách acme–lawfirm ($0.016). Nếu req-012 thuộc lawfirm thì thứ hạng đảo ngược. Cần gán lại
   phần untagged trước khi trả lời CFO.
2. Ở gateway, **suy tenant/user từ virtual API key** (mỗi tenant/service một key, metadata gắn vào key) thay vì tin tag client
   gửi lên: user_id, model và tenant luôn có, không phụ thuộc client. Chỉ `feature` là bắt client gửi; thiếu thì trả 400 trong
   môi trường prod, còn dev/staging chỉ cảnh báo, rollout theo chế độ warn → enforce. Lưu ý: `untagged_share` hiện là 5.8%
   (req-007 thiếu user, req-008 thiếu feature) nhưng showback theo tenant còn 8.3% untagged, vì `tenant` không nằm trong
   3 tag bắt buộc. Muốn showback theo tenant sạch thì tenant cũng phải bắt buộc (hoặc suy ra từ key).
3. Bắt đầu bằng **showback**: dữ liệu tag chưa sạch (8.3% untagged theo tenant, req-010 phải fallback sang team_id), chưa có
   luật phân bổ chi phí chung (cache, eval, dev). Rủi ro: showback không có hệ quả tài chính nên tenant/team có thể phớt lờ,
   cost vẫn tăng. Giảm rủi ro bằng cách review định kỳ cùng owner và đặt lộ trình sang chargeback khi untagged < ~2%.

## Bài 3 · Routing & cascade theo Pareto

1. Với gate 90%, chọn **ngưỡng 0.6**: resolution 90.5%, escalate 17.4%, $0.00199/resolved so với $0.00819 khi gọi thẳng
   Sonnet (resolution 98.3%), tức **tiết kiệm ≈ 75.6%** cost per resolved ticket.
2. Với `human_cost_usd=1.5`, ngưỡng tối ưu nhảy lên **1.0** ($0.03454/resolved, resolution 98.3%). Ticket unresolved tốn $1.50,
   gấp ~186 lần một lần gọi Sonnet (trung bình $0.00805/call trên tập eval), nên cost per resolved bị chi phối bởi số ticket hỏng, và cách rẻ nhất là tối đa hoá
   resolution. Thậm chí gọi thẳng Sonnet ($0.03413) còn rẻ hơn mọi ngưỡng cascade: ngưỡng 1.0 cho cùng resolution nhưng
   trả thêm một lần Haiku cho mọi ticket.
3. Không tính human cost, cascade đắt hơn Sonnet ở **ngưỡng 1.0** ($0.00860 so với $0.00819). Mọi ticket bị escalate nên trả
   **cả Haiku lẫn Sonnet**, trong khi resolution vẫn bằng Sonnet-only. Haiku ≈ 1/20 giá Sonnet, nên tổng cost cascade ≈
   Haiku·N + e·Sonnet·N vượt Sonnet·N khi tỉ lệ escalate e > ~95%. Ngưỡng 0.9 (escalate 70.7%) vẫn còn rẻ hơn ($0.00620).
4. Trước khi lên production cần kiểm: (a) confidence của Haiku có **calibrated** trên traffic thật không (phân phối dễ/khó
   khác 70/30); (b) resolution **theo từng segment** (tenant, ngôn ngữ, loại ticket khó), vì trung bình 90.5% có thể che một
   nhóm tệ; (c) latency: ticket escalate gọi 2 lần nên p95 latency/TTFT tăng, phải qua SLO; (d) chạy **shadow/canary** trên
   traffic thật, đối chiếu với nhãn thật và giám sát drift; (e) độ nhạy với giả định human cost.

## Bài 4 · Prompt caching

1. Hit rate hoà vốn với Sonnet: **TTL 5m = 20.8%**, **TTL 1h = 51.3%** (Haiku 5m = 21.7%). Nên trả cho TTL 1h khi khoảng
   cách giữa các request dùng chung prefix thường lớn hơn 5 phút (traffic thưa, ban đêm, tenant nhỏ): với TTL 5m cache hết
   hạn nên hit rate thực tế thấp, còn TTL 1h giữ được hit rate trên 51%. Traffic dày (≥ 1 request/5 phút) thì 5m rẻ hơn.
2. Cache là prefix match: khoá cache = mọi thứ trước breakpoint. Đặt order ID lên đầu thì mỗi đơn mới có prefix khác ngay từ
   token đầu, nên 8.000 token system/policy/tools chỉ được dùng lại khi khách hỏi lại **đúng đơn cũ**. Mô phỏng 10 request:
   **2 hit / 8 miss** (2 hit là A1 và B2 lặp lại) so với 9 hit / 1 miss khi đặt phần ổn định trước. Mỗi miss vẫn **ghi** cache với hệ số 1.25×,
   nên trả premium mà gần như không đọc lại được. Vì thế bài 7 thấy cost tăng 11%.
3. Sau khi cache (hit 80%): request $0.01004, trong đó output 500 × $10/MTok = $0.005, tức **≈ 50% cost**. Đòn bẩy tiếp:
   cắt output (giới hạn `max_tokens`, trả lời ngắn/structured), route sang model rẻ hơn (cascade bài 3), dùng Batch API
   (−50%) cho tác vụ không realtime.
4. (tuỳ chọn) Chạy `llama-server` (image `ghcr.io/ggml-org/llama.cpp:server`, CPU Ryzen 5600H, 6 threads) với
   Qwen2.5-0.5B-Instruct Q4_K_M, 1 slot, `cache_prompt=true`. Prompt dựng đúng 5 segment như bài: prefix ổn định
   ≈ 7,803 tokens (system/policy/tools), tổng ≈ 7,983 tokens. Gửi 10 đơn `A1 B2 C3 A1 B2 D4 E5 F6 G7 H8`, server khởi động lại
   trước mỗi layout. Script: `ex04_prompt_caching/llama_prefix_lab.py`, số liệu thô trong `llama_prefix_*.json`.

   | Layout | Hit / miss | Token hit rate | TTFT miss | TTFT hit | TTFT median (10 req) |
   |---|---|---|---|---|---|
   | Prefix ổn định trước | **9 / 1** | 88.0% | 62.2 s | ~2.0–2.2 s (chỉ xử lý 178 token) | **2.1 s** |
   | Order ID lên đầu | **2 / 8** | 20.0% | 62–70 s | 0.25–0.33 s (lặp lại A1, B2) | **63.7 s** |

   Kết quả khớp mô phỏng `simulate_hits` (9/1 và 2/8). Với layout order ID lên đầu, mọi đơn mới chỉ dùng lại được **4 token**
   (`"Mã đơn: "`) rồi lệch, nên phải prefill lại toàn bộ ~7,980 token. Chỉ khi lặp lại đúng đơn cũ thì cả prompt trùng (hit).
   TTFT median chênh **~30 lần** (63.7 s so với 2.1 s). Trên API, cùng cơ chế đó biến thành tiền: mỗi miss là một lần ghi cache
   1.25× cho 8k token. Thứ tự prefix vì vậy quyết định cả cost lẫn latency. (CPU nên số tuyệt đối chậm; tỉ lệ mới là điều đáng chú ý.)

## Bài 5 · Semantic-cache trap

1. Ở ngưỡng 0.85: 8 hit, **7 false hit → false-hit rate 87.5%**. Hậu quả: khách hỏi đơn #48291 nhận trạng thái của đơn
   #48213, sai hoàn tiền, mã SALE20 bị trả lời theo SALE50; tệ nhất là **lộ dữ liệu cá nhân**: hỏi số 0903123465 lại thấy các
   đơn của số 0903123456. Đây là sai sót niềm tin/pháp lý, không chỉ là sai sót cost.
2. Similarity không tách được hai nhóm: near-miss có điểm 0.83–0.93, cao hơn hầu hết paraphrase (0.51–0.92). Ở 0.90 vẫn
   7 hit có 6 false. Ở 0.95 thì **0 hit**: hết false hit nhưng cũng giết luôn cache (không còn tiết kiệm), mà ngưỡng cứng như
   vậy vẫn không bảo đảm gì với câu chỉ khác 1–2 chữ số.
3. Entity guard chỉ nhìn token có chữ số, nên bỏ sót: phủ định ("có" và "không", "được" và "không được"); ngày/giờ viết bằng
   chữ ("thứ hai" và "thứ ba", "hôm nay" và "hôm qua"); tên sản phẩm/biến thể không có số ("Pro" và "Pro Max", "size S" và "size L");
   ngữ cảnh người dùng ("đơn của tôi" giống nhau về chữ nhưng khác user). Cần thêm khoá theo user/tenant, chỉ cache câu hỏi
   không cá nhân hoá (FAQ), và guard theo slot NER.
4. (tuỳ chọn) Đo bằng `gemini-embedding-001` (3,072 chiều) qua script `ex05_semantic_cache_trap/real_embedding.py`, output đầy đủ
   trong `gemini_embedding_results.txt`.

   | Embedding | Paraphrase (min / mean) | Near-miss (mean / max) | Ngưỡng 0.85 | Ngưỡng 0.90 | Ngưỡng 0.95 |
   |---|---|---|---|---|---|
   | Trigram (offline) | 0.509 / 0.747 | 0.898 / 0.930 | 8 hit, 7 false (88%) | 7 hit, 6 false | 0 hit |
   | Gemini | 0.930 / 0.963 | 0.908 / 0.950 | **16 hit, 8 false (50%)** | 13 hit, 5 false (38%) | 5 hit, 0 false |

   Paraphrase được nâng điểm mạnh (min 0.509 → 0.930), nên false-hit **rate** giảm (88% → 50%). Nhưng bẫy **không nhẹ đi**:
   near-miss cũng được nâng (mean 0.898 → 0.908), và ở ngưỡng 0.85 mặc định **cả 8/8 cặp near-miss thành false hit** (trigram
   là 7/8). Tỉ lệ giảm chỉ vì có thêm true hit ở mẫu số. Hai phân phối vẫn chồng nhau ở dải 0.930–0.950 ("Hủy đơn #55501/#55510"
   0.950, ngang paraphrase "trả góp" 0.950). Ngưỡng 0.95 hết false hit trên 16 cặp này nhưng bỏ 3/8 paraphrase, và chỉ cách
   near-miss gần nhất vài phần nghìn, nên rất mong manh trên traffic thật. Cách ổn nhất là **Gemini + entity guard**: ở ngưỡng
   ≤ 0.90 được 8 hit, 0 false, tức giữ đủ 8/8 paraphrase mà không lọt near-miss nào. Embedding tốt giúp phần recall; phần đúng
   sai vẫn phải do guard bảo đảm. (Lúc đầu mình dự đoán near-miss sẽ > 0.95; đo thật cho thấy max là 0.950.)

## Bài 6 · Log sampling

1. 50,000 → 8,538 log, **giảm ≈ 5.9×** (giữ 98/98 ERROR). 1M log/ngày × 4 KB: $2.10 → $0.36/ngày. Thấp hơn 10–100× vì phần
   phải giữ 100% lớn: 567/5,000 trace (11.3%: 98 có ERROR, 272 có WARN, 176 chậm > 10s, 45 cost > $1, có trùng) đóng góp
   5,670 log, tức 66% số log giữ lại. Trần lý thuyết: 1 / (0.113 + 0.887 × (0.6 × 10% + 0.4 × 1%)) ≈ 5.9×. Ngay cả khi không
   có trace bất thường nào, với cơ cấu 6 INFO + 4 DEBUG mỗi trace thì trần chỉ là 1 / 0.064 ≈ 15.6×. Nếu trace bất thường chỉ 1%
   thì đạt ≈ 13.6×. Muốn tới 100× cần trace dài với phần lớn là DEBUG/log chi tiết, hoặc tỉ lệ giữ INFO thấp hơn 10%.
2. Dùng chung `bucket(trace_id)` thì quyết định giữ/bỏ **nhất quán cho cả trace**: trace nào được giữ thì có đủ mọi bước
   INFO (và nhóm 1% có cả DEBUG, là tập con của nhóm 10%) để đọc lại toàn bộ trajectory của agent. Tung đồng xu riêng từng
   log cho ra trace rách (thấy bước 3, mất bước 2), không debug được. Hash của trace_id cũng tất định, nên nhiều
   service/collector quyết định giống nhau mà không cần trao đổi.
3. Head sampling quyết định lúc trace bắt đầu, khi chưa biết latency, cost hay lỗi ở bước sau. Với rate 10% nó bỏ ~90% trace
   chậm > 10s và trace cost > $1, đúng loại outlier cần điều tra (vòng lặp agent chạy mãi, retry bùng nổ). Tail sampling buffer
   cả trace rồi mới quyết định nên giữ được 100%.
4. Tăng mẫu trace bình thường một cách có kiểm soát: ví dụ giữ thêm ~1–2% **full trace** (mọi level) theo bucket, hoặc tăng
   INFO tạm thời cho một feature/tenant trong khung giờ debug rồi trả về. Có thể đẩy log sampled vào tier rẻ (lưu object
   storage/archive chỉ ingest, không index; rehydrate khi cần), và chuyển các pattern thường gặp thành **metrics** thay vì log
   thô. Ước lượng trước bằng `log_cost`: tăng gấp đôi lượng giữ lại vẫn chỉ ≈ $0.72/ngày, xa mức $2.10 khi giữ hết.

## Bài 7 · Cut-validation gate

1. Rẻ nhất là **100% Haiku** ($0.00049/resolved, −94%) nhưng FAIL `eval_below_min` (0.818 < 0.90) và `eval_regression`
   (giảm 0.102 > 0.02). Cắt cost bằng cách hy sinh chất lượng chỉ đẩy chi phí sang escalation người và mất khách (bài 1).
   Chỉ **cascade ngưỡng 0.6** PASS: eval 0.905, p95 latency 3,900 ms, p95 TTFT 700 ms, cost −76%.
2. Scale-to-zero FAIL vì cold start: p95 TTFT 8,900 ms (SLO 800 ms), p95 latency 9,400 ms (SLO 4,000 ms). Giữ phần lớn tiết
   kiệm bằng cách **scale về 1 replica tối thiểu (min_replicas=1) thay vì 0** ban đêm, hoặc khi cluster đang ở 0 thì **route
   request sang API (Sonnet) làm fallback** trong lúc warm-up, cộng với pre-warm theo lịch trước giờ cao điểm. Sau đó chạy
   lại gate để chứng minh p95 TTFT < 800 ms.
3. Mỗi thay đổi đều mang rủi ro (regression, sự cố, công vận hành). Một "cắt cost" không giảm cost là toàn rủi ro, không có
   lợi ích. Ở đây layout order ID lên đầu còn **tăng 11%** ($0.0091 so với $0.00819) vì trả cache write premium mà gần như
   không hit (bài 4). Gate dùng `>=` để chặn cả trường hợp bằng nhau: cấu hình không đổi thì không có lý do ship.
4. Gắn vào **CI của repo cấu hình router/prompt/model** (PR đổi model mapping, ngưỡng cascade, template prompt, cấu hình
   autoscaling), dùng exit code 1 để chặn merge. Chạy lại ở bước canary với số liệu traffic thật trước khi tăng %. Quyền
   override: không phải tác giả PR, mà là **service owner cùng FinOps/product owner** phê duyệt, ghi lý do và thời hạn
   (ví dụ hotfix sự cố), có audit log và tự động mở ticket review lại.
