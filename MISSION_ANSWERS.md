# Mission Answers — Day 14

## Part 1 — Localhost vs Production

### Exercise 1.1 — Anti-patterns

1. Key mẫu gắn thẳng vào mã nguồn ở [develop/app.py:17](01-localhost-vs-production/develop/app.py#L17). Nếu dùng giá trị thật, người có quyền đọc repo hoặc image có thể lấy key.
2. Dòng 34 in key ra stdout. Log tập trung, bản export log và ảnh terminal đều có thể làm lộ key.
3. Các lệnh `print` ở dòng 33–38 ghi cả câu hỏi và câu trả lời. Log thiếu trường cố định để truy vấn, đồng thời có thể lưu dữ liệu của người dùng.
4. Cổng 8000 cố định ở dòng 52. Nền tảng cấp cổng động qua biến `PORT` thì proxy có thể gọi sai cổng.
5. `reload=True` ở dòng 53 khởi động lại app khi file thay đổi. Đây là hành vi phục vụ phát triển.
6. App chỉ có `/` và `/ask`. Orchestrator thiếu tín hiệu riêng để phát hiện process còn sống và instance đã sẵn sàng.
7. Không có lifespan của app để theo dõi readiness và dọn kết nối khi kết thúc.

### Exercise 1.2 — Chạy develop

```text
POST http://127.0.0.1:8011/ask?question=Hello
HTTP/1.1 200 OK
{"answer":"Agent đang hoạt động tốt! (mock response) Hỏi thêm câu hỏi đi nhé."}
```

Dùng cổng 8011 vì cổng 8000 đang có ứng dụng khác. Bản develop nhận `question` qua query.

### Exercise 1.3 — So sánh hai bản

| Tính năng | Develop | Production | Tại sao quan trọng |
|---|---|---|---|
| Config, key | Giá trị trong code | `config.py` đọc biến môi trường, `AGENT_API_KEY` ở [dòng 32](01-localhost-vs-production/production/config.py#L32) | Dùng chung image cho nhiều môi trường và xoay key mà không rebuild |
| Cổng, reload | 8000, reload mặc định | `settings.port` và `settings.debug` ở [dòng 197](01-localhost-vs-production/production/app.py#L197) | Bind đúng cổng của nền tảng và chỉ bật reload khi debug |
| Health check | Không có route probe | `/health` và `/ready`, cả hai trả 200 trong lượt test | Tách kiểm tra process và quyết định nhận traffic |
| Logging | In câu hỏi, câu trả lời và key | Log có cấu trúc và ghi sự kiện thay cho key | Tìm lỗi theo trường và giảm dữ liệu nhạy cảm trong log |
| Shutdown | Không có vòng đời do app quản lý | FastAPI dùng `lifespan` ở [dòng 40](01-localhost-vs-production/production/app.py#L40) | Cho phép ngừng báo ready và dọn tài nguyên theo vòng đời của server |

## Part 2 — Docker Containerization

### Exercise 2.1 — Dockerfile develop

1. Base image là `python:3.11`.
2. Working directory trong container là `/app`.
3. `COPY requirements.txt` chạy trước `RUN pip install` và trước khi copy code. Đổi code nhưng giữ nguyên requirements thì Docker có thể tái sử dụng lớp cài dependencies.
4. `ENTRYPOINT` đặt chương trình chạy chính. `CMD` đặt lệnh mặc định hoặc tham số mặc định cho `ENTRYPOINT`. Đối số sau tên image trong `docker run` thay thế `CMD`.

### Exercise 2.2–2.3 — Build, run và đo image

Build từ gốc repo bằng `docker build -f 02-docker/develop/Dockerfile -t my-agent:develop .` và `docker build -f 02-docker/production/Dockerfile -t my-agent:advanced .`. Container develop chạy qua cổng host 8012, gọi `POST /ask?question=What%20is%20Docker%3F`.

```http
HTTP/1.1 200 OK
content-type: application/json

{"answer":"Container là cách đóng gói app để chạy ở mọi nơi. Build once, run anywhere!"}
```

| Image | Kích thước từ `docker images my-agent` |
|---|---:|
| `my-agent:develop` | 1.67 GB |
| `my-agent:advanced` | 240 MB |

Hai số hiển thị đã làm tròn. Đổi 1.67 GB thành khoảng 1.670 MB thì mức giảm xấp xỉ **85,63%**. Theo trường `.Size` của `docker image inspect` trên cùng engine, cặp số là 426.319.979 và 57.409.005 byte, giảm 86,53% theo phép đo của trường này.

Stage builder dùng Python slim, cài công cụ biên dịch và dependencies. Stage runtime dùng Python slim mới, copy các package đã cài và mã cần chạy. Compiler và thư viện phát triển nằm lại ở builder. Runtime chạy bằng user `appuser`.

### Exercise 2.4 — Compose và Nginx

```text
Client → Nginx (host 80) → agent (internal :8000)
                               ├─ REDIS_URL → redis:6379
                               └─ QDRANT_URL → qdrant:6333
```

Agent có cấu hình kết nối nội bộ đến Redis và Qdrant. Compose chờ hai service này healthy rồi mới khởi động agent. Hai request qua Nginx sau khi app khởi động trả `GET /health → 200` với `"status":"ok"` và `POST /ask → 200` với câu trả lời mock về Docker.

## Part 3 — Cloud Deployment

### Exercise 3.1–3.2 — Railway và Render

Service Railway chạy tại [day14-agent-production-7a24614c.up.railway.app](https://day14-agent-production-7a24614c.up.railway.app). Bốn kiểm tra `/health`, `/ready`, `/ask` thiếu key và `/ask` có key lần lượt trả 200, 200, 401 và 200. Lệnh kiểm tra và cấu hình được ghi ở [DEPLOYMENT.md](DEPLOYMENT.md).

| | Railway | Render |
|---|---|---|
| Cấu hình | [railway.toml](06-lab-complete/railway.toml) chọn Dockerfile, probe `/health` và timeout 120 giây | [render.yaml](06-lab-complete/render.yaml) định nghĩa web service chạy Docker, Key Value và probe `/health` |
| Mã nguồn | CLI upload Part 6 làm gốc build | Blueprint lấy code từ repo và đặt `rootDir: 06-lab-complete` |
| Redis, key | Tạo Redis trong project, tham chiếu URL nội bộ qua Variables và đặt key của agent trên Railway | Blueprint trỏ `REDIS_URL` tới `connectionString` nội bộ và sinh key bằng `generateValue: true` |

TOML ở đây cấu hình build/deploy của agent. Blueprint Render còn mô tả tài nguyên và liên kết cấu hình giữa các service. Cả hai truyền cổng vào cùng Dockerfile. [Railway CLI](https://docs.railway.com/cli/up) · [Render Blueprint YAML Reference](https://render.com/docs/blueprint-spec)

### Exercise 3.3 — Pipeline Cloud Run

1. Trigger Cloud Build trên `main` chạy `pip install` và `pytest`.
2. Sau khi test qua, Docker build image, gắn hai tag `$COMMIT_SHA` và `latest` rồi push lên registry.
3. Lệnh deploy đưa đúng tag commit lên Cloud Run ở `asia-southeast1` và nạp secret qua Secret Manager.
4. Manifest `service.yaml` mô tả concurrency 80, scale 1–10 instance, probe khởi động `/ready` và liveness `/health`. Đây là cấu hình triển khai khai báo đi kèm, còn pipeline mẫu deploy trực tiếp bằng `gcloud run deploy`.

## Part 4 — API Security

### Exercise 4.1 — API key

Trích output của `curl -i` vào app mẫu develop, với cùng JSON `{"question":"What is Docker?"}`.

```http
HTTP/1.1 401 Unauthorized
content-type: application/json

{"detail":"Missing API key. Include header: X-API-Key: <your-key>"}
```

```http
HTTP/1.1 200 OK
content-type: application/json

{"question":"What is Docker?","answer":"Container là cách đóng gói app để chạy ở mọi nơi. Build once, run anywhere!"}
```

### Exercise 4.2–4.3 — JWT và rate limit

`POST /auth/token` với tài khoản mẫu `student` trả 200. Dùng cùng Bearer token đã che trong toàn bộ lượt kiểm tra.

```http
HTTP/1.1 401 Unauthorized
www-authenticate: Bearer

{"detail":"Authentication required. Include: Authorization: Bearer <token>"}
```

```http
HTTP/1.1 200 OK
content-type: application/json

{"question":"What is Docker?","answer":"Container là cách đóng gói app để chạy ở mọi nơi. Build once, run anywhere!","usage":{"requests_remaining":9,"budget_remaining_usd":1.9e-05}}
```

Lượt 1–10 trả 200. Lượt 11 và 12 trả 429. Dưới đây là lượt 11.

```http
HTTP/1.1 429 Too Many Requests
x-ratelimit-limit: 10
x-ratelimit-remaining: 0
retry-after: 58

{"detail":{"error":"Rate limit exceeded","limit":10,"window_seconds":60,"retry_after_seconds":58}}
```

### Exercise 4.4 — Cost guard

Rate limit giới hạn số request trong một cửa sổ thời gian. Cost guard theo dõi chi phí USD, vì hai request có thể dùng lượng token hoặc model khác nhau. App mẫu kiểm tra ngân sách ngày toàn hệ thống và theo user trước khi gọi mock LLM. Sau khi gọi, nó cộng `input_tokens × đơn giá input + output_tokens × đơn giá output` theo đơn vị giá trên 1.000 token. Request mới vượt ngưỡng nhận 402. Bộ đếm in-memory của mẫu chỉ phù hợp minh họa. Part 6 lưu chi phí trong Redis để các worker dùng chung hạn mức.

## Part 5 — Scaling & Reliability

### Exercise 5.1–5.2 — Probe và graceful shutdown

Ở app mẫu develop, `GET /health` trả 200 với `status=degraded` do kiểm tra bộ nhớ trong lần chạy. `GET /ready` trả 200 với `ready=true`. Liveness trả lời process còn phục vụ probe hay không. Readiness cho load balancer biết khi nào định tuyến request mới đến instance. Khi nhận SIGTERM, server ngừng nhận request mới, hoàn tất request đang xử lý và chạy phần shutdown của lifespan. Part 6 có kiểm tra SIGTERM thật trong phần kết quả bên dưới.

### Exercise 5.3–5.5 — Stateless và cân bằng tải

Chạy `docker compose -p k5-day14-scaling up -d --build --scale agent=3` và chạy `python test_stateless.py` qua Nginx ở cổng 8080. `GET /health` báo `storage=redis` và `redis_connected=true`. Năm lượt `POST /chat` lần lượt đến `instance-f1fb0c`, `instance-8b7831`, `instance-05b42a`, `instance-f1fb0c`, `instance-8b7831`. Khi đọc history của cùng session, có đủ **10 message** gồm 5 câu hỏi và 5 câu trả lời. Script này kiểm tra việc chuyển giữa replica. State lưu trong RAM của một replica sẽ mất khi request sang replica khác hoặc replica đó khởi động lại. Dữ liệu Redis cho phép cả ba replica đọc cùng session.

## Part 6 — Kết quả script chấm

Chạy script gốc trong WSL2 với Docker và Redis, từ `06-lab-complete/`, có thêm kiểm tra URL public.

```bash
python check_production_ready.py --public-url https://day14-agent-production-7a24614c.up.railway.app
```

```text
  📋 Checklist Deliverable
     ✅ Dockerfile (multi-stage, < 500 MB)
     ✅ docker-compose.yml (agent + redis)
     ✅ .dockerignore
     ✅ Health check endpoint (GET /health)
     ✅ Readiness endpoint (GET /ready)
     ✅ API Key authentication
     ✅ Rate limiting
     ✅ Cost guard
     ✅ Config từ environment variables
     ✅ Structured logging
     ✅ Graceful shutdown
     ✅ Public URL ready (Railway / Render config)
----------------------------------------------------------------
  Result: 12/12 tiêu chí đạt · 44/44 checks passed
  🎉 PASS 12/12 — PRODUCTION READY! Deploy nào!
```

Docker Engine trong WSL2 báo image 183 MB. Khi Redis mất kết nối, `/ready` trả 503 và `/health` vẫn trả 200. Bộ chấm thấy 429 sau 5 request thành công khi đặt giới hạn 5, và lượt sau restart vẫn bị chặn. Kiểm tra ngân sách thấp trả 402. Trong bài SIGTERM, request đang xử lý vẫn trả 200, process exit code 0 và `docker stop` hoàn tất trong 1,0 giây.

Kiểm tra bổ sung trên Compose với hai worker: bốn dạng input sai đều trả 422. Trong 20 request hợp lệ gửi đồng thời, 10 request thành công và 10 request nhận 429, tất cả phản hồi 429 đều có `Retry-After`.

## AI log

| Hỏi gì | AI hỗ trợ gì | Cách kiểm tra |
|---|---|---|
| Đọc kỹ toàn bộ yêu cầu K5 và triển khai lab | Đối chiếu README, CHECKPOINTS, RUBRIC, SUBMISSION và RULES. Viết Part 6 trong thư mục quy định, giải thích Part 1–5, thiết lập Railway và Redis | Chạy ví dụ Docker, curl, test stateless và bộ chấm nguyên bản. Học viên đăng nhập Railway và tự chụp dashboard có hai service Online |
| Hoàn thiện benchmark và observability | Thêm histogram độ dài câu hỏi, bổ sung hai mục knowledge base theo phần eval và sửa đường dẫn thư viện trong image observability | Chạy load test, eval và Locust, đối chiếu JSON/CSV và lấy ảnh từ các giao diện thật |

Các kiểm tra trên được thực hiện trong phiên Codex. Phần mô tả không ghi nhận kiểm tra thủ công của học viên khi chưa có xác nhận.
