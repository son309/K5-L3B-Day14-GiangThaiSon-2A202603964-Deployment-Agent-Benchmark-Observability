# Deployment — Day 14

## Public URL

[https://day14-agent-production-7a24614c.up.railway.app](https://day14-agent-production-7a24614c.up.railway.app)

## Nền tảng

Railway, môi trường `production` của project `k5-day14-agent`. Service `day14-agent` build từ Dockerfile trong `06-lab-complete/`. Service Redis chạy trong cùng project. Agent kết nối Redis qua mạng nội bộ.

## Kiểm thử

Đặt `AGENT_API_KEY` cho terminal bằng giá trị trên Railway trước khi chạy. Các lệnh dưới đây chỉ in mã HTTP.

```bash
BASE=https://day14-agent-production-7a24614c.up.railway.app
curl -sS -o /dev/null -w '%{http_code}\n' "$BASE/health"
curl -sS -o /dev/null -w '%{http_code}\n' "$BASE/ready"
curl -sS -o /dev/null -w '%{http_code}\n' -X POST "$BASE/ask" \
  -H 'Content-Type: application/json' -d '{"question":"Hello"}'
curl -sS -o /dev/null -w '%{http_code}\n' -X POST "$BASE/ask" \
  -H 'Content-Type: application/json' -H "X-API-Key: ${AGENT_API_KEY:?set AGENT_API_KEY}" \
  -d '{"question":"Hello"}'
```

Kết quả thực tế lúc 23:17:48 GMT+7 ngày 26/11/2026.

| Kiểm tra | HTTP |
|---|---:|
| `GET /health` | 200 |
| `GET /ready` | 200 |
| `POST /ask` thiếu key | 401 |
| `POST /ask` có key đúng | 200 |

## Biến môi trường trên Railway

| Biến | Thiết lập |
|---|---|
| `PORT` | 8000 |
| `ENVIRONMENT` | `production` |
| `LOG_LEVEL` | `INFO` |
| `REDIS_URL` | Tham chiếu `REDIS_URL` của service Redis |
| `AGENT_API_KEY` | Key ngẫu nhiên lưu trong Variables của service agent |

## Ảnh bằng chứng

- [Dashboard Railway](screenshots/dashboard.png)
- [Service đang chạy](screenshots/running.png)
- [Kết quả bốn lệnh kiểm tra HTTP](screenshots/test.png)
