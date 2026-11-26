# Benchmark & Observability Report — Day 14

- **Họ tên:** Giang Thái Sơn (2A202603964)
- **Ngày chạy:** 26/11/2026 (GMT+7)
- **Môi trường:** Windows, Python 3.13.2 cho benchmark local. Docker Desktop Linux/amd64, 12 CPU và 5,79 GiB RAM khả dụng cho stack. Container agent trong stack giới hạn 0,5 CPU và 256 MB mỗi replica.

---

## 1. SLO của agent

| SLI | SLO | Lý do chọn ngưỡng này |
|---|---|---|
| p95 latency `/ask` | ≤ 500 ms | Ngưỡng mặc định của load test, đo thời gian client chờ ở phần chậm của phân bố |
| Error rate `/ask` | ≤ 2% | Ngưỡng mặc định của load test, gồm mã lỗi HTTP và lỗi từ client |
| Accuracy trên golden dataset | ≥ 85% khi gate CI, 100% cho lượt sửa cuối | Bảo vệ chất lượng khi thay đổi code và đáp ứng yêu cầu CP7. Quality gate còn kiểm tra regression khi có baseline |

Các lượt eval so sánh ban đầu dùng ngưỡng mặc định 80%. Lượt cuối đặt rõ `--min-accuracy 1.0`. Quy tắc alert của stack dùng ngưỡng vận hành riêng, p95 > 1 giây trong 2 phút và 5xx > 5% trong 1 phút.

---

## 2. Benchmark hiệu năng (develop, `load_test.py`)

### 2.1 Concurrency vs latency (agent v2)

| Concurrency | RPS | p50 (ms) | p95 (ms) | p99 (ms) | Error rate | SLO |
|---|---|---|---|---|---|---|
| 1 | 3.97 | 211.0 | 241.5 | 1717.2 | 1.33% | PASS |
| 10 | 36.88 | 201.6 | 234.1 | 1692.4 | 0.67% | PASS |
| 50 | 98.96 | 213.9 | 303.2 | 1753.7 | 0.33% | PASS |
| 100 | 41.89 | 667.6 | 5045.6 | 5381.0 | 1.00% | FAIL (p95) |

Mỗi dòng chạy 300 request trên v2 trước khi bổ sung knowledge base. Nguồn số liệu là [reports/load_v2_c*.json](reports/). RPS tăng tới concurrency 50 rồi giảm ở 100, cùng lúc p95 lên 5.045,6 ms. Số đo end-to-end cho thấy cấu hình này chịu tải kém ở 100 request đồng thời. Cần đo thêm CPU, event loop và hàng đợi kết nối để xác định nút thắt cụ thể. p50, p95 và p99 là các ngưỡng mà khoảng 50%, 95% và 99% request hoàn tất trong thời gian tương ứng.

### 2.2 Tail latency

| `MOCK_SLOW_RATE` | avg (ms) | p95 (ms) | p99 (ms) |
|---|---|---|---|
| 0 | 202.7 | 232.0 | 240.7 |
| 0.03 (mặc định) | 248.2 | 238.5 | 1707.2 |
| 0.1 | 306.3 | 1703.2 | 1726.9 |

Ba lượt dùng 300 request, concurrency 20 và khởi động lại agent theo từng giá trị `MOCK_SLOW_RATE`. Nguồn số liệu là [reports/load_v2_slow_*.json](reports/). Khi chuyển từ 0 sang 0.03, p99 tăng khoảng 1.467 ms còn trung bình chỉ tăng khoảng 46 ms. Ở 0.1, request chậm đã chiếm đủ lớn để kéo cả p95 lên 1.703,2 ms. SLO theo p95 kiểm soát trải nghiệm của đa số request, còn p99 giúp quan sát tail latency sớm hơn.

### 2.3 Metrics của agent develop (Exercise 7.1)

```text
http_requests_total{method="POST",route="/ask",status="200"} 24.0
agent_in_flight_requests 0.0
agent_question_length_chars_bucket{le="50.0"} 17.0
agent_question_length_chars_count 24.0
agent_question_length_chars_sum 1106.0
```

Dòng đầu là Counter tích lũy. Gauge in-flight thay đổi theo tải hiện tại. Histogram độ dài câu hỏi dùng các bucket cố định và theo dõi số mẫu, tổng số ký tự. Label `route` lấy mẫu route, ví dụ `/ask`, và gom URL lạ thành `unmatched`. Dùng URL thô làm label sẽ tạo time series mới theo mỗi URL quét, làm tăng RAM và chi phí truy vấn Prometheus.

---

## 3. Benchmark chất lượng (develop, `eval/run_eval.py`)

| Chỉ số | Agent v1 | Agent v2 | Agent v2 (sau khi sửa KB) |
|---|---|---|---|
| Accuracy | 4,3% (1/23) | 91,3% (21/23) | 100% (23/23) |
| Avg tokens / câu | 58.3 | 108.8 | 113.4 |
| Tổng cost (USD) | 0.000421 | 0.000758 | 0.000788 |
| Cost / câu đúng (USD) | 0.00042075 | 0.00003607 | 0.00003427 |
| p95 latency (ms) | 187.4 | 233.0 | 232.5 |
| Quality gate | FAIL (80%) | PASS (80%) | PASS (100%) |

**Những câu v2 trả lời sai ban đầu và cách bạn sửa:**

| ID | Keyword bị thiếu | Bạn đã sửa gì |
|---|---|---|
| `security-02` | token, hết hạn, chữ ký | Bổ sung mục JWT, kiểm tra chữ ký và hạn sử dụng, phân biệt cách quản lý API key |
| `scaling-03` | cpu, memory, custom metrics | Bổ sung mục Kubernetes HPA với ba nguồn metrics và ví dụ |

Nguồn số liệu là [v1](reports/eval_v1.json), [v2](reports/eval_v2.json) và [v2 sau sửa](reports/eval_v2_fixed.json). V2 trả lời tốt hơn nhờ retrieval, đổi lại prompt dài hơn và p95 trong lượt eval cao hơn v1. Tổng cost mô phỏng tăng, nhưng chi phí trên mỗi câu đúng giảm rõ vì nhiều request tạo ra kết quả đạt yêu cầu. V2 sau sửa cải thiện đúng hai câu so với v2 ban đầu, với `regressions: []`. Lượt v1 và lượt chốt v2 đặt `MOCK_ERROR_RATE=0` để tập trung vào chất lượng câu trả lời. Cả ba lượt có 0 lỗi HTTP.

Để dùng CI, khởi động v2 với `MOCK_ERROR_RATE=0`, chờ `/health`, rồi chạy `python eval/run_eval.py --min-accuracy 0.85`. Có thể thêm `--baseline` trỏ tới report đã duyệt để chặn regression theo từng câu. Script trả exit code 1 nếu gate thất bại, làm job failed. Bảo vệ nhánh đích bằng required status check của job để chặn merge khi eval không đạt.

---

## 4. Observability stack (production)

### 4.1 Screenshot

- [Grafana khi đang có tải](screenshots/grafana-dashboard.png)
- [Trace chậm trong Jaeger](screenshots/jaeger-slow-trace.png)
- [Trace lỗi trong Jaeger](screenshots/jaeger-error-trace.png)
- [Prometheus với hai alert cùng firing](screenshots/prometheus-alert-firing.png)

Exercise 7.4 dùng 30 users, ramp-up 5 user/giây trên hai replica. Truy vấn Prometheus sát thời điểm chụp cho p95 **297,38 ms**, trung bình **223,95 ms**. Khoảng cách khoảng 73 ms cho thấy nhóm request chậm hơn kéo phân vị cao lên. Hai instance nhận lần lượt **5,42** và **4,75 request/giây** trong cửa sổ đo. Nginx phân phối tải tương đối đều và số đo ngắn có dao động. Input đạt **776,85 token/giây** so với **405,19 token/giây** output vì prompt gồm hướng dẫn hệ thống, câu hỏi và đoạn retrieval, còn output chỉ gồm câu trả lời. `GET /metrics` qua Nginx trả **404** theo cấu hình chặn public. Prometheus scrape trực tiếp từng agent. [Số đo Prometheus](reports/observability_metrics.json)

### 4.2 Thí nghiệm "phá hệ thống"

| # | Thay đổi | Alert nào firing | Thời gian từ lúc đổi → firing | Panel nào phản ánh rõ nhất |
|---|---|---|---|---|
| A | `MOCK_ERROR_RATE=0.2`, 30 users | `AgentHighErrorRate` | 96,20 giây từ lúc bắt đầu áp dụng thay đổi | Error rate, Requests/s theo status code |
| D | `docker pause` 1 trong 2 instance khi A đã firing | `AgentInstanceDown` | 38,33 giây từ lúc pause | Instances up, Requests/s theo instance |

Test quy tắc bằng `promtool test rules /p/alert_rules_test.yml` trả `SUCCESS`. A được phát hiện khi tỷ lệ 5xx tại thời điểm quan sát đạt **21,14%**. Rule yêu cầu vượt 5% trong 1 phút. Thời gian đo còn gồm việc recreate container, đợi tải và kỳ đánh giá tiếp theo. D khiến Prometheus không scrape được một target. Điều kiện kéo dài 30 giây trước khi chuyển sang firing. Ảnh chụp sau khi cả hai cùng firing. Instance được unpause khi chụp xong. [Dữ liệu trạng thái và thời điểm](reports/observability_alerts.json)

Nếu đổi `AGENT_VERSION=v1` như thí nghiệm E, chất lượng có thể giảm trong khi mã HTTP, latency và chi phí vẫn nằm trong ngưỡng. Kết quả eval local của v1 là 1/23. Để phát hiện sớm trong production, chạy eval định kỳ trên mẫu đại diện, theo dõi accuracy theo phiên bản và cảnh báo khi thấp hơn ngưỡng hoặc có regression theo từng nhóm câu hỏi. Dùng quality gate trước khi rollout để chặn bản có lỗi tương tự.

### 4.3 Debug bằng trace

Trace chậm nhất tìm được trong nhóm log đối chiếu được với Jaeger.

- `trace_id` là `e2aef5e1ef2ba428c9dc6befddb507ce`.
- Tổng thời gian `POST /ask` là **1.714,97 ms**. Span lá `chat mock-llm-small` mất **1.697,15 ms**, khoảng **98,96%** thời gian của request. Span `agent.retrieve_context` mất **15,70 ms**. Span cha `agent.run` bao gồm cả hai bước.
- Dòng log có cùng `trace_id`.

```json
{"ts":"2026-11-26T16:18:37.864202+00:00","level":"INFO","service":"observable-agent","instance":"f5c5b9757e13","event":"llm_call","trace_id":"e2aef5e1ef2ba428c9dc6befddb507ce","span_id":"62de261078ec2580","request_id":"b3236603cd3e","model":"mock-llm-small","agent_version":"v2","input_tokens":95,"output_tokens":55,"cost_usd":4.7e-05,"llm_ms":1697.0}
```

Trace lỗi `7a1b8b0a9e7089530647cc6cf56a6d28` trả HTTP 503, tổng **89,73 ms**, với event `exception` trong span model **72,19 ms**. Log cùng trace cho thấy lỗi upstream mô phỏng.

```json
{"ts":"2026-11-26T16:19:24.605602+00:00","level":"INFO","service":"observable-agent","instance":"b87aa824eec8","event":"llm_error","trace_id":"7a1b8b0a9e7089530647cc6cf56a6d28","span_id":"df7173312e55e5d6","request_id":"dd7a2b185ae7","error":"Upstream LLM error: 503 Service Unavailable (mock)"}
```

[Số đo span và log JSON](reports/observability_traces.json)

---

## 5. Benchmark scaling (production, Locust headless, 100 users, 2 phút)

| Số instance | RPS | p50 (ms) | p95 (ms) | p99 (ms) | Failures |
|---|---|---|---|---|---|
| 1 | 58.31 | 200 | 720 | 1700 | 73 |
| 3 | 57.46 | 200 | 1500 | 2400 | 61 |

Dùng hàng `POST /ask` của [scale_1_stats.csv](benchmark-results/scale_1_stats.csv) và [scale_3_stats.csv](benchmark-results/scale_3_stats.csv). Cả hai chạy headless với 100 users, ramp-up 10 user/giây trong hai phút. Thêm `--no-deps` vào `docker compose run` để giữ đúng số replica đã đặt bằng `up --scale`. Đếm trước và sau từng lượt cho kết quả 1/1 và 3/3. Hai lượt trả exit code 1 do có lỗi 503 mô phỏng và vẫn xuất CSV.

Scale lên ba instance không cải thiện p95 ở lần đo này. p50 giữ 200 ms trong khi p95 và p99 tăng, còn RPS xấp xỉ 58 request/giây. Locust dùng tải vòng kín với thời gian nghỉ 0,5–2 giây, và mock LLM có nhánh trễ ngẫu nhiên. Hai yếu tố này giới hạn mức tăng throughput khi thêm replica. Số liệu chưa đủ để quy nguyên nhân p95 tăng cho CPU hay Nginx.

---

## 6. Kết luận

1. Giá trị trung bình có thể bỏ sót một nhóm request rất chậm. Nên đo p95, p99 và error rate cùng tải.
2. Đo chi phí trên mỗi câu đúng cho thấy lợi ích của retrieval, dù số token và tổng chi phí tăng.
3. Metric khoanh vùng thời điểm sự cố, trace chỉ rõ span chậm và log cùng `trace_id` cung cấp ngữ cảnh của request.

Trong production, bổ sung metric chất lượng từ eval định kỳ và cảnh báo regression khi đổi model hoặc knowledge base. Theo dõi thêm burn rate của error budget theo nhiều cửa sổ thời gian để phân biệt spike ngắn với lỗi kéo dài.
