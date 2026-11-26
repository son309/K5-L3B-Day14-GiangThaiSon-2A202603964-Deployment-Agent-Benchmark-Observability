# Part 6 — Final Project: Production-ready AI Agent

Agent trong thư mục này kết hợp API key, rate limit, cost guard và các kiểm tra vận hành từ Part 1–5. Agent dùng mock LLM và Redis để chia sẻ trạng thái giữa các worker.

Bài chỉ được tính hoàn thành khi script chấm báo **`PASS 12/12`**:

```bash
pip install -r requirements.txt
python check_production_ready.py
```

---

## Checklist Deliverable

- [ ] Dockerfile (multi-stage, < 500 MB)
- [ ] docker-compose.yml (agent + redis)
- [ ] .dockerignore
- [ ] Health check endpoint (`GET /health`)
- [ ] Readiness endpoint (`GET /ready`)
- [ ] API Key authentication
- [ ] Rate limiting
- [ ] Cost guard
- [ ] Config từ environment variables
- [ ] Structured logging
- [ ] Graceful shutdown
- [ ] Public URL ready (Railway / Render config)

---

## Script chấm dựa vào những tiêu chí dưới đây

Script tự khởi động agent của bạn, gọi API thật, build và chạy Docker image. Để chấm được, agent phải tuân theo các quy ước sau:

| Hạng mục | Yêu cầu |
|----------|---------|
| Điểm vào | `app/main.py` có biến `app` (FastAPI), chạy được bằng `uvicorn app.main:app --workers 2` từ thư mục này |
| `GET /health` | Luôn trả **200** khi process còn chạy, kể cả khi Redis chưa kết nối được |
| `GET /ready` | **200** khi sẵn sàng; **503** khi Redis (`REDIS_URL`) không kết nối được |
| `POST /ask` | Body JSON `{"question": "..."}` (được phép có thêm `user_id`) → **200** |
| API key | Header `X-API-Key` phải trùng biến `AGENT_API_KEY`; thiếu hoặc sai → **401** |
| Rate limit | Tối đa `RATE_LIMIT_PER_MINUTE` request / 60 giây cho mỗi API key; vượt → **429** (nên có header `Retry-After`). State lưu trong **Redis**, vẫn còn sau khi restart agent |
| Cost guard | Tổng chi phí vượt `DAILY_BUDGET_USD` (hoặc `MONTHLY_BUDGET_USD`) → **402** |
| Biến môi trường | Đọc từ env: `AGENT_API_KEY`, `REDIS_URL`, `RATE_LIMIT_PER_MINUTE`, `DAILY_BUDGET_USD` / `MONTHLY_BUDGET_USD`, `PORT`, `ENVIRONMENT`. Liệt kê đủ trong `.env.example`. Script chạy với `ENVIRONMENT=staging` |
| Log | Mỗi dòng log của app là **1 JSON object hợp lệ** (log của uvicorn không tính) |
| Graceful shutdown | Nhận SIGTERM khi đang có request → request đó vẫn trả 200, process tự thoát với exit code 0. Trong Docker, `docker stop` phải xong trong < 10 giây |
| Docker image | Multi-stage, base slim, user non-root, có `HEALTHCHECK`, < 500 MB. `CMD` lắng nghe theo biến `PORT` (mặc định 8000), uvicorn là PID 1. Container khởi động được khi **không có** Redis |
| Compose | Một service build từ `Dockerfile` + một service dùng image `redis:*`; agent có `REDIS_URL` trỏ tới service Redis và `depends_on` nó |
| `.dockerignore` | Loại trừ `.env`, `__pycache__`, `venv` |
| Deploy config | `railway.toml` (builder `DOCKERFILE`, `healthcheckPath = "/health"`) **hoặc** `render.yaml` (`type: web`, `healthCheckPath: /health`, secret dùng `generateValue` / `sync: false`) |

---

## Cấu trúc agent

```
06-lab-complete/
├── app/
│   ├── main.py           # Health, readiness, /ask, log JSON và lifespan
│   ├── config.py         # Cấu hình từ biến môi trường
│   ├── auth.py           # Xác thực X-API-Key
│   ├── rate_limiter.py   # Sliding window dùng Redis
│   ├── cost_guard.py     # Ngân sách ngày/tháng dùng Redis
│   └── redis_client.py   # Pool kết nối Redis và readiness
├── utils/mock_llm.py     # Mock LLM
├── Dockerfile            # Multi-stage, non-root
├── docker-compose.yml    # Agent và Redis
├── .dockerignore
├── .env.example
├── railway.toml
├── render.yaml
├── requirements.txt      # Có sẵn
├── check_production_ready.py   # Script chấm — không sửa
└── benchmark-observability/    # Part 7 — làm sau khi xong Part 6
```

Rate limit mặc định là 10 request trong 60 giây cho mỗi key. Ngân sách chung là 10 USD/tháng theo UTC và có thể đặt thêm hạn mức ngày. Agent kiểm tra chi phí đã ghi trước khi gọi mock LLM, rồi cộng tiền theo lượng token ước tính sau khi có kết quả. Các request đang xử lý song song có thể làm tổng vượt ngưỡng trước khi lượt mới nhận 402.

---

## Chạy local

```bash
cp .env.example .env
# Đặt AGENT_API_KEY trong .env trước khi gọi /ask.
docker compose -p k5-day14-agent up -d --build

curl http://localhost:8000/health
curl http://localhost:8000/ready
curl -X POST http://localhost:8000/ask \
     -H "X-API-Key: ${AGENT_API_KEY:?export AGENT_API_KEY for curl}" \
     -H "Content-Type: application/json" \
     -d '{"question": "What is deployment?"}'
```

Nếu cổng 8000 đã được dùng, đặt `HOST_PORT=8010` cho Compose và gọi các endpoint qua cổng 8010. Để chạy Python trực tiếp với Redis local, cài `requirements.txt` rồi dùng `uvicorn app.main:app --workers 2 --env-file .env`.

---

## Chấm bài

```bash
python check_production_ready.py                 # chấm đầy đủ — cần Docker đang chạy
python check_production_ready.py --skip-docker   # chế độ nhanh khi đang làm (bỏ build image)
python check_production_ready.py --static-only   # chỉ đọc file, không chạy agent
python check_production_ready.py --public-url https://your-app.railway.app   # thêm kiểm tra URL đã deploy
```

- Kết quả in theo từng tiêu chí: ✅ đạt · ❌ chưa đạt · ⚠️ chưa kiểm tra được.
- **Chỉ PASS khi cả 12 tiêu chí ✅.** Mục ⚠️ (vd máy chưa bật Docker) cũng tính là chưa đạt, nên khi nộp bài phải chạy chế độ đầy đủ.
- Lần đầu chạy, script build Docker image nên mất vài phút. Bài test stateless cần Redis: script dùng `REDIS_URL` nếu có, không thì tự bật container `redis:7-alpine` tạm thời.

---

## Deploy

**Railway**

```bash
railway login
railway init
```

Tạo Redis trong cùng project Railway, rồi thiết lập `REDIS_URL` của agent tham chiếu URL nội bộ của Redis. Đặt `AGENT_API_KEY`, `ENVIRONMENT=production` và `LOG_LEVEL=INFO` trong Variables. Chạy `railway up` từ `06-lab-complete/`, rồi tạo domain cho service agent.

**Render:** tạo Blueprint cho repo và chọn đường dẫn `06-lab-complete/render.yaml`. Blueprint dùng Docker context của Part 6, khai báo Render Key Value làm Redis nội bộ và sinh API key trên nền tảng. [Render Blueprint YAML Reference](https://render.com/docs/blueprint-spec)

Sau khi deploy: `python check_production_ready.py --public-url <URL>` và ghi URL vào `DEPLOYMENT.md` (xem [DAY14_DELIVERY_CHECKLIST.md](../DAY14_DELIVERY_CHECKLIST.md)).

---

## Part 7 — Benchmark & Observability

Agent đã chạy được, bước tiếp theo là đo xem nó **nhanh** và **đúng** tới đâu, rồi **giám sát** khi chạy thật:

```bash
cd benchmark-observability
```

| Thư mục | Nội dung |
|---------|----------|
| `develop/` | Agent có `/metrics`, load test (p50/p95/p99, SLO), eval trên golden dataset + quality gate |
| `production/` | Docker Compose: agent x2 + Nginx + Prometheus + Grafana + Jaeger + Locust, 4 alert rules |

Hướng dẫn đầy đủ: [benchmark-observability/README.md](benchmark-observability/README.md). Nộp kèm `BENCHMARK_REPORT.md` theo [mẫu](benchmark-observability/BENCHMARK_REPORT_TEMPLATE.md).
