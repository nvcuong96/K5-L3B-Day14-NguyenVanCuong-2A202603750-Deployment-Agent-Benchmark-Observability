# Benchmark & Observability Report — Day 14

**Họ tên:** Nguyễn Văn Cường  
**Ngày chạy:** 26/11/2026  
**Môi trường:** Windows, Docker Desktop (12 CPU, 8,21 GB RAM cấp cho Docker); agent production giới hạn 0,5 CPU và 256 MB mỗi container. Dữ liệu develop và production được đo trong cùng buổi lab, nhưng bằng hai công cụ khác nhau.

## 1. SLO của agent

| SLI | SLO | Lý do |
|---|---:|---|
| p95 latency `/ask` | < 500 ms | Phần lớn câu trả lời mock cần dưới nửa giây; p95 bắt được đuôi chậm mà average che đi. |
| Error rate `/ask` | < 2% | Mock LLM có xác suất lỗi mặc định 1%; ngưỡng 2% cho phép nhiễu nhỏ. |
| Accuracy trên golden dataset | 100% | Tập 23 câu cố định, bản v2 đã sửa đạt 23/23. |

SLO trên dùng cho đánh giá bài lab; alert production minh hoạ có ngưỡng riêng (error >5%, p95 >1 giây).

## 2. Benchmark hiệu năng (develop)

### 2.1 Concurrency và latency của v2

Nguồn: [`reports/load_v2_c*.json`](reports/).

| Concurrency | RPS | p50 (ms) | p95 (ms) | p99 (ms) | Error rate | SLO |
|---:|---:|---:|---:|---:|---:|---|
| 1 | 3,88 | 195,9 | 225,7 | 1.697,8 | 0% | PASS |
| 10 | 34,44 | 192,6 | 230,5 | 1.695,9 | 1% | PASS |
| 50 | 102,85 | 209,9 | 303,8 | 1.688,8 | 0% | PASS |
| 100 | 54,32 | 613,0 | 3.364,6 | 3.691,1 | 1% | FAIL (p95) |

RPS tăng từ concurrency 1 đến 50, rồi giảm ở 100 trong lần đo này. Tại 100, thời gian chờ và tranh chấp tài nguyên đẩy p95 lên 3,36 giây; không thể giả định RPS tăng tuyến tính theo concurrency.

### 2.2 Tail latency

Nguồn: [`reports/load_v2_slow_*.json`](reports/), concurrency 20.

| `MOCK_SLOW_RATE` | avg (ms) | p95 (ms) | p99 (ms) |
|---:|---:|---:|---:|
| 0 | 191,4 | 220,0 | 236,1 |
| 0,03 | 237,5 | 242,9 | 1.705,0 |
| 0,1 | 388,0 | 1.705,7 | 1.720,9 |

p99 phát hiện đuôi chậm ngay ở tỉ lệ 3%; p95 tăng mạnh khi tỉ lệ chậm lên 10%. Average tăng dần nhưng không cho biết nhóm người dùng chậm nhất chịu 1,7 giây.

## 3. Benchmark chất lượng (develop)

Nguồn: [`eval_v1.json`](reports/eval_v1.json), [`eval_v2.json`](reports/eval_v2.json), [`eval_v2_fixed.json`](reports/eval_v2_fixed.json), [`eval_v1_vs_v2.json`](reports/eval_v1_vs_v2.json).

| Chỉ số | v1 | v2 ban đầu | v2 sau sửa KB |
|---|---:|---:|---:|
| Accuracy | 1/23 (4,35%) | 21/23 (91,3%) | 23/23 (100%) |
| Avg tokens/câu | 56,9 | 109,1 | 113,7 |
| Tổng cost (USD) | 0,000402 | 0,000762 | 0,000790 |
| Cost/câu đúng (USD) | 0,00040155 | 0,00003627 | 0,00003436 |
| Quality gate so với v2 | FAIL | PASS (ngưỡng 85%) | PASS (ngưỡng 100%) |

Hai câu v2 sai ban đầu:

| ID | Keyword thiếu | Sửa KB |
|---|---|---|
| `security-02` | `token`, `hết hạn`, `chữ ký` | Bổ sung giải thích JWT có chữ ký và thời hạn so với API key. |
| `scaling-03` | `cpu`, `memory`, `custom metrics` | Bổ sung các metric Kubernetes HPA dùng để scale. |

v2 dùng khoảng gấp đôi tokens/câu so với v1 nhưng có số câu đúng tăng từ 1 lên 23; cost trên mỗi câu đúng giảm hơn 10 lần. p95 eval tăng từ 191,0 ms (v1) lên 214,7 ms (v2 đã sửa), tức thêm 23,7 ms cho retrieval và context. Chạy v1 với baseline v2 phát hiện regression và trả exit code 1. [Workflow eval quality gate](.github/workflows/eval-quality-gate.yml) chạy v2 với ngưỡng 100% và baseline v2 đã sửa; exit code khác 0 sẽ làm job CI thất bại, chặn merge nếu branch protection yêu cầu job này.

## 4. Observability stack (production)

### 4.1 Bằng chứng

- [Dashboard Grafana khi có tải](screenshots/grafana-dashboard.png)
- [Trace chậm trong Jaeger](screenshots/jaeger-slow-trace.png)
- [Trace lỗi trong Jaeger](screenshots/jaeger-error-trace.png); [dữ liệu span](06-lab-complete/benchmark-observability/production/evidence/error-span.json) xác nhận event `exception` và status ERROR.
- [Hai alert cùng firing trong Prometheus](screenshots/prometheus-alert-firing.png): `AgentHighErrorRate` và `AgentHighLatencyP95` khi bật đồng thời lỗi mock 20% và slow rate 30% dưới tải 30 users.

Sau khi build lại Dockerfile với virtualenv `/opt/venv`, cả hai agent healthy. `/ask` qua Nginx trả 200 cùng `X-Trace-ID`, `X-Served-By`; `/metrics` qua Nginx trả 404. Prometheus scrape được hai target agent; Jaeger nhận trace của `observable-agent`. `promtool test rules` trả `SUCCESS`.

**Đọc dashboard (Exercise 7.4):** Ảnh lúc đang tải cho thấy 61,6 req/s, error rate 0,97%, p95 293,11 ms và 3 instance up. Tại 15:21:30 UTC, truy vấn Prometheus `sum by (instance) (rate(http_requests_total{route="/ask"}[1m]))` cho khoảng 20,69 / 20,97 / 20,78 req/s trên ba instance: Nginx chia tải khá đều. p95 cao hơn average nghĩa là nhóm request chậm kéo dài phần đuôi; average một mình che khuất trải nghiệm này. Prompt v2 có context nên input tokens tăng so với v1, nhưng ảnh này cho thấy **output tokens/s cao hơn input tokens/s** vì các câu trả lời trong workload dài; không thể suy ra chiều so sánh chỉ từ việc có retrieval. Nginx trả 404 cho `/metrics` từ bên ngoài để không công khai lưu lượng, route, model và các thông tin vận hành; Prometheus vẫn scrape trực tiếp agent trong mạng Docker.

### 4.2 Thí nghiệm lỗi

| # | Thay đổi | Alert firing | Từ lúc đổi đến firing | Tín hiệu rõ nhất |
|---|---|---|---|---|
| A | `MOCK_ERROR_RATE=0.2` | `AgentHighErrorRate` | khoảng 80 giây | Error rate `/ask` |
| B | `MOCK_SLOW_RATE=0.3` | `AgentHighLatencyP95` | khoảng 145 giây | p95 latency `/ask` (~1,92 giây) |
| C | `LLM_MODEL=mock-llm-large` | `LLMCostBurnRateHigh` | khoảng 216 giây | Cost burn rate (~$22,65/giờ khi firing) |
| D | Pause 1 instance | `AgentInstanceDown` | khoảng 35 giây | Instances up giảm từ 2 xuống 1 |
| E | `AGENT_VERSION=v1` | Không có alert chất lượng | Không áp dụng | `agent_info` cho thấy 2 instance v1; v1 bỏ bước retrieval |

Alert chi phí đã được chỉnh từ $2/giờ lên $10/giờ vì bài tải 100 users với model nhỏ đạt khoảng $7/giờ và tự kích hoạt alert ở ngưỡng cũ. Ngưỡng mới giúp thử nghiệm đổi model phân biệt được trạng thái bình thường với tăng chi phí.

Khi chuyển sang v1, alert chi phí cũ còn hiển thị một thời gian do PromQL tính trên cửa sổ 5 phút; đó là dư âm của thí nghiệm C, không phải alert chất lượng mới. Trong production, cần chạy eval định kỳ trên golden dataset hoặc lấy mẫu câu trả lời để chấm chất lượng và cảnh báo khi accuracy giảm.

Khi một agent bị pause, Nginx có thể trả 504 vì upstream không phản hồi. Metric HTTP trong agent không đếm được lỗi này vì request không hoàn tất tại agent; cần thêm metric ở Nginx hoặc synthetic check qua chính endpoint public.

### 4.3 Debug bằng trace

- `trace_id`: `fd0eb8fa84a1396b11dadd778f8e191c`
- [Dữ liệu thời gian từng span từ Jaeger](06-lab-complete/benchmark-observability/production/evidence/slow-trace-spans.json).
- Tổng thời gian `POST /ask`: 1.669,6 ms.
- Span `chat mock-llm-small`: 1.646,5 ms, chiếm 98,6% thời gian request; `agent.retrieve_context`: 20,3 ms.
- Dòng log tương ứng (JSON của container `agent-1`):

```json
{"ts":"2026-11-26T15:36:00.361303+00:00","level":"INFO","service":"observable-agent","instance":"03f6cacb98b7","event":"llm_call","trace_id":"fd0eb8fa84a1396b11dadd778f8e191c","span_id":"11b3dd753e0f02e4","request_id":"24dc30c980cc","model":"mock-llm-small","agent_version":"v2","input_tokens":81,"output_tokens":46,"cost_usd":0.00004,"llm_ms":1645.3}
```

Dấu vết cho thấy mock LLM là phần chậm nhất.

## 5. Benchmark scaling (production)

Nguồn: [`benchmark-results/`](benchmark-results/). Locust headless, 100 users, ramp 10 users/giây, 2 phút mỗi lượt. Số liệu chỉ tính `/ask`.

| Số instance | RPS | p50 (ms) | p95 (ms) | p99 (ms) | Failures |
|---:|---:|---:|---:|---:|---:|
| 1 | 58,74 | 200 | 620 | 1.700 | 65/7.024 (0,93%) |
| 3 | 59,79 | 190 | 220 | 1.700 | 70/7.146 (0,98%) |

Scale từ 1 lên 3 hạ p95 620 xuống 220 ms nhưng RPS chỉ tăng 1,05 req/s vì 100 users có thời gian nghỉ 0,5–2 giây giữa request. p99 vẫn quanh 1,7 giây do tail latency được tiêm vào mock LLM; thêm instance không làm LLM nhanh hơn. Lỗi 503 xấp xỉ xác suất mock 1%. Lệnh chạy Locust dùng `--no-deps` để Compose không tự tạo lại replica đã scale xuống.

## 6. Kết luận

1. Cần đo p95/p99 cùng RPS: tăng concurrency hoặc scale container không tự bảo đảm tail latency tốt hơn.
2. Metrics chỉ cho thấy xu hướng; trace và log có cùng `trace_id` cho biết bước LLM nào chậm hoặc lỗi.
3. Eval bắt lỗi chất lượng mà health check và metrics hạ tầng không phát hiện.

Nếu đưa lên production thật, cần thêm metric và alert ở tầng Nginx cho 502/504, synthetic check từ bên ngoài, và eval định kỳ trên tập câu hỏi đại diện để phát hiện giảm chất lượng.
