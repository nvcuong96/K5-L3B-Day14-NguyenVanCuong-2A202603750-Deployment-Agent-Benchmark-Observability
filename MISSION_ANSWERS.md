# Day 14 Lab - Mission Answers

> Các số liệu bên dưới lấy từ những lần chạy lab; token và API key được che khỏi bài nộp.

## Part 1: Localhost vs Production

### Exercise 1.1: Anti-patterns found

1. **Hardcode secret/cấu hình nhạy cảm** — Vị trí: `01-localhost-vs-production/develop/app.py:17-18`. API key và database URL được đặt trực tiếp trong source (giá trị minh họa trong bài); nếu dùng secret thật rồi đẩy code lên GitHub thì có thể bị lộ. Đổi cấu hình cho từng môi trường cũng cần sửa code.
2. **Không tách config ra khỏi code** — Vị trí: `01-localhost-vs-production/develop/app.py:21-22`. `DEBUG` và `MAX_TOKENS` được gán cố định, khó thay đổi riêng cho dev/production. Bản production đọc cấu hình từ environment trong `01-localhost-vs-production/production/config.py:17-34`.
3. **Dùng print để log và có thể lộ secret** — Vị trí: `01-localhost-vs-production/develop/app.py:33-38`, đặc biệt dòng 34 in API key. Log có thể được hệ thống bên ngoài thu thập; lộ key có thể cho phép người khác sử dụng key. Production dùng structured logging và chỉ ghi metadata/số ký tự, không ghi key (`01-localhost-vs-production/production/app.py:28-32,111-124`).
4. **Không có health/readiness endpoint** — Vị trí: `01-localhost-vs-production/develop/app.py:25-57` (chỉ khai báo `/` và `/ask`). Nền tảng không có endpoint riêng để biết app còn sống và đã sẵn sàng hay chưa; production có `/health` và `/ready` (`01-localhost-vs-production/production/app.py:135-162`).
5. **Chỉ bind localhost và dùng port cố định** — Vị trí: `01-localhost-vs-production/develop/app.py:51-52`. App chỉ nhận kết nối local và không theo port nền tảng inject; production bind theo `HOST` (mặc định `0.0.0.0`) và `PORT` (`01-localhost-vs-production/production/config.py:17-18`, `01-localhost-vs-production/production/app.py:196-197`).
6. **Bật auto-reload vô điều kiện** — Vị trí: `01-localhost-vs-production/develop/app.py:53`. `reload=True` phù hợp khi phát triển, nhưng không nên bật mặc định khi deploy; production chỉ bật reload khi `DEBUG=true` (`01-localhost-vs-production/production/app.py:198`).
7. **Không có lifecycle/graceful-shutdown handling** — Bản develop không đăng ký startup/shutdown lifecycle hay SIGTERM handler. Production có FastAPI lifespan (`01-localhost-vs-production/production/app.py:40-68`) và đăng ký SIGTERM handler (`01-localhost-vs-production/production/app.py:180-189`) để ghi log khi nhận tín hiệu và chạy quy trình shutdown.

### Exercise 1.2: Develop app request

- Lenh da chay: `curl.exe -X POST "http://localhost:8000/ask?question=Hello"`
- HTTP status va response thuc te: `{"answer":"Tôi là AI agent được deploy lên cloud. Câu hỏi của bạn đã được nhận."}`

### Exercise 1.3: Develop vs production

| Feature | Develop | Production | Why important? |
|---|---|---|---|
| Cấu hình và secrets | Hardcode API/database config, `DEBUG=True`, `MAX_TOKENS=500` (`01-localhost-vs-production/develop/app.py:17-22`). | Đọc `HOST`, `PORT`, `DEBUG`, API key và app settings từ environment (`01-localhost-vs-production/production/config.py:17-34`); yêu cầu API key nếu `ENVIRONMENT=production` (`01-localhost-vs-production/production/config.py:36-43`). | Đổi cấu hình theo môi trường mà không sửa source; tránh commit secret thật vào repository. |
| Logging | `print()` log request/response và in cả API key (`01-localhost-vs-production/develop/app.py:33-38`). | JSON structured logging; request/response chỉ log metadata, không log key (`01-localhost-vs-production/production/app.py:28-32,111-124`). | Log dễ được aggregator tìm kiếm/cảnh báo; không để lộ credential. |
| Health/readiness | Không có `/health` hoặc `/ready` (`01-localhost-vs-production/develop/app.py:25-57`). | `/health` báo app còn sống; `/ready` báo app đã sẵn sàng (`01-localhost-vs-production/production/app.py:135-162`). | Nền tảng/load balancer phát hiện app lỗi hoặc chưa sẵn sàng để restart hay ngừng gửi traffic. |
| Host và port | Bind `localhost`, port `8000` cố định (`01-localhost-vs-production/develop/app.py:51-52`). | Bind theo `HOST` (mặc định `0.0.0.0`) và `PORT` (`01-localhost-vs-production/production/config.py:17-18`, `01-localhost-vs-production/production/app.py:196-197`). | Container/cloud cần nhận kết nối bên ngoài container và dùng port do platform cấp. |
| Request contract | `/ask` nhận `question` qua query parameter (`01-localhost-vs-production/develop/app.py:29-31`). | `/ask` đọc JSON body và trả 422 nếu thiếu question (`01-localhost-vs-production/production/app.py:98-107`). | Client/server phải thống nhất định dạng request; validation sớm giúp báo lỗi đầu vào rõ ràng. |
| Error handling / shutdown | Không có lifecycle/SIGTERM handler; `reload=True` bật vô điều kiện (`01-localhost-vs-production/develop/app.py:51-57`). | Có lifespan startup/shutdown và SIGTERM handler; reload phụ thuộc `DEBUG` (`01-localhost-vs-production/production/app.py:40-68,180-198`). | Cho phép dọn dẹp khi tắt app, hạn chế cắt ngang request và tránh bật debug reload trên production. |

## Part 2: Docker

### Exercise 2.1: Dockerfile questions

1. Base image: `python:3.11` (`02-docker/develop/Dockerfile:8`).
2. Working directory: `/app` (`02-docker/develop/Dockerfile:10`).
3. `COPY requirements.txt` được đặt trước khi copy source để Docker có thể cache layer cài dependencies. Khi chỉ source thay đổi mà `requirements.txt` không đổi, Docker tái sử dụng layer đó thay vì cài lại packages.
4. `CMD` cung cấp lệnh/đối số mặc định và có thể được thay khi chạy container; `ENTRYPOINT` định nghĩa chương trình chính, còn đối số khi chạy thường được truyền vào chương trình đó. Dockerfile develop dùng `CMD ["python", "app.py"]`.

### Exercise 2.2: Build, run, and test

- Build image: `docker build -f 02-docker/develop/Dockerfile -t my-agent:develop .`
- Chạy image: `docker run -p 8000:8000 my-agent:develop`
- Test `POST /ask?question=What%20is%20Docker%3F`: HTTP `200 OK`; response: `{"answer":"Container là cách đóng gói app để chạy ở mọi nơi. Build once, run anywhere!"}`.
- Develop image size theo `docker images`: `1.15GB` (chính xác `1,154,311,927` bytes).

### Exercise 2.3: Multi-stage build and image size

- Production image `my-agent:advanced` theo `docker images`: `163MB` (chính xác `162,882,434` bytes).
- Mức giảm kích thước: `(1,154,311,927 - 162,882,434) / 1,154,311,927 * 100` = **85.89%** (giảm `991,429,493` bytes).
- Multi-stage build cài dependencies ở stage `builder`, sau đó chỉ chép packages cần chạy và source vào image `runtime` dựa trên `python:3.11-slim`. Image cuối không cần mang theo compiler/build tools như `gcc` của builder nên nhỏ hơn.

### Exercise 2.4: Compose stack

Các service và luồng giao tiếp:

```text
Client --HTTP :80--> Nginx --proxy--> Agent:8000
                                      |--> Redis:6379
                                      `--> Qdrant:6333
```

- Services: Nginx, agent, Redis và Qdrant; các service giao tiếp qua Docker network nội bộ. Agent nhận `REDIS_URL` và `QDRANT_URL` từ Compose; Nginx chuyển tiếp request tới agent.
- Trạng thái khi kiểm tra: agent healthy, Redis healthy, Qdrant healthy, Nginx running.
- Test qua Nginx: `GET /health` trả HTTP `200 OK`, `{"status":"ok","uptime_seconds":243.5,"version":"2.0.0","timestamp":"2026-11-26T08:45:53.593504"}`. `POST /ask` với `{"question":"Explain microservices"}` trả HTTP `200 OK`, `{"answer":"Đây là câu trả lời từ AI agent (mock). Trong production, đây sẽ là response từ OpenAI/Anthropic."}`.

## Part 3: Cloud Deployment

- Nen tang da chon: Railway; deploy agent Part 6 tu `06-lab-complete/`.
- URL public cua agent: https://day14-agent-production-7f96f70f.up.railway.app
- Anh minh chung:
  - [screenshots/testHealth.png](screenshots/testHealth.png) — `GET /health` tra HTTP 200 va `{"status":"ok"}`.
  - [screenshots/testAsk.png](screenshots/testAsk.png) — `POST /ask` voi API key tra loi thanh cong; key da duoc che.
- Ket qua kiem tra deploy:
  - `GET /health`: HTTP 200.
  - `POST /ask` voi `X-API-Key`: thanh cong, agent mock tra loi cau hoi `Hello`.
  - `GET /ready`: thanh cong, app san sang va Redis ket noi duoc.
- So sanh `railway.toml` va `render.yaml`: `06-lab-complete/railway.toml` chon Dockerfile builder, khai bao health check `/health` va restart policy. Blueprint Render tai `03-cloud-deployment/render/render.yaml` khai bao web service Python, build/start command, health check, environment variables, Redis va auto-deploy tu GitHub. Railway phu hop voi deploy Dockerfile da co; Render Blueprint phu hop khi muon khai bao web service va Redis bang YAML. Trong Part 3 nay chi Railway duoc deploy.
- Tom tat pipeline Cloud Run (Exercise 3.3, doc cau hinh): Cloud Build chay tests, build Docker image, push image len registry roi deploy len Cloud Run. Cau hinh dat region `asia-southeast1`, gioi han 1-10 instances, 1 CPU, 512 MiB RAM va lay secret tu Secret Manager. Day la tom tat cau hinh; Cloud Run chua duoc deploy.

## Part 4: API Security

### Exercise 4.1-4.3: Authentication and rate limit

Dan output `curl -i` cua tung truong hop. Xoa/che moi token va API key truoc khi dan:

**Unauthorized — mong doi HTTP 401**

```text
HTTP/1.1 401 Unauthorized
date: Thu, 26 Nov 2026 09:23:11 GMT
server: uvicorn
content-length: 67
content-type: application/json

{"detail":"Missing API key. Include header: X-API-Key: <your-key>"}
```

**Authorized — mong doi HTTP 200**

```text
HTTP/1.1 200 OK
date: Thu, 26 Nov 2026 09:23:11 GMT
server: uvicorn
content-length: 114
content-type: application/json

{"question":"Hello","answer":"Agent đang hoạt động tốt! (mock response) Hỏi thêm câu hỏi đi nhé."}
```

**Rate limit — mong doi HTTP 429**

```text
HTTP/1.1 429 Too Many Requests
date: Thu, 26 Nov 2026 09:23:13 GMT
server: uvicorn
x-ratelimit-limit: 10
x-ratelimit-remaining: 0
x-ratelimit-reset: 1795685054
retry-after: 59
content-length: 98
content-type: application/json
x-content-type-options: nosniff
x-frame-options: DENY
x-xss-protection: 1; mode=block
referrer-policy: strict-origin-when-cross-origin

{"detail":{"error":"Rate limit exceeded","limit":10,"window_seconds":60,"retry_after_seconds":59}}
```

- Rate-limit algorithm và giới hạn: **sliding window** — lưu timestamp request trong cửa sổ 60 giây; `student` (user) tối đa 10 request/phút, admin tối đa 100 request/phút. Vượt giới hạn trả `429` và có `Retry-After`. Rate limiter này lưu state trong RAM.
- Rate limit không thay thế cost guard: rate limit giới hạn **số lần gọi**, không tính chi phí từng request; lượng token và chi phí mỗi request có thể khác nhau. Cost guard theo dõi chi phí tiền tệ và chặn khi vượt ngân sách, nên cần cả hai cơ chế.

### Exercise 4.4: Cost guard

Trong `04-api-gateway/production/app.py`, `check_budget(username)` được gọi trước khi xử lý câu hỏi; sau khi gọi mock LLM, `record_usage()` cộng input/output tokens và chi phí vào `UsageRecord`, đồng thời cập nhật tổng chi phí. Chi phí được tính theo giá mỗi 1.000 tokens: input `$0.00015`, output `$0.0006`. Budget mặc định là `$1/ngày` cho mỗi user và `$10/ngày` toàn hệ thống; đạt 80% budget user thì ghi warning, vượt budget user thì trả HTTP `402`, còn vượt budget toàn hệ thống thì trả `503`.

Đây là bản demo lưu state trong RAM (`dict`), nên state mất khi app khởi động lại và không được chia sẻ giữa nhiều instance. Ngoài ra, `check_budget()` chỉ kiểm tra chi phí đã ghi nhận, không ước tính chi phí của request sắp chạy; `_global_cost` cũng chưa được reset theo ngày dù tên budget là theo ngày.

## Part 5: Scaling & Reliability

### Exercises 5.1-5.5: Implementation notes and test results

- `/health` (liveness) kiểm tra app còn sống và trả trạng thái/uptime cùng kết quả kiểm tra memory; platform có thể restart app nếu endpoint không phản hồi hoặc trả lỗi. Test local: HTTP `200`, `status: ok`; `psutil` chưa cài nên memory check trả note `psutil not installed`.
- `/ready` (readiness) báo app đã sẵn sàng nhận traffic chưa. Dựa trên `_is_ready`, trả `503` khi startup chưa xong hoặc đang shutdown; khi sẵn sàng trả `200` cùng `in_flight_requests`. Test local: HTTP `200`, `ready: true`.
- State trong RAM chỉ tồn tại ở process/instance đang giữ nó. Khi load balancer gửi request tiếp theo sang instance khác, instance đó không có session; restart cũng làm mất state. Lưu session dùng chung trong Redis khắc phục việc này.
- Redis lưu session và conversation history dùng chung giữa các agent; Nginx là reverse proxy/load balancer, nhận traffic ở cổng `8080` rồi phân phối tới các agent. Trong stack này có 3 agent, Redis và Nginx.
- Kết quả `python -X utf8 test_stateless.py`: 5/5 request thành công; được phục vụ bởi 3 instance (`instance-85de8f`, `instance-05d06b`, `instance-c8b170`); history đọc lại được đủ 10 message. Output xác nhận session được giữ qua Redis khi request đi qua nhiều instance.
- Đã dừng stack bằng `docker compose -p k5-day14-scaling down` trong `05-scaling-reliability/production/`.

## Part 6: Final Project — check_production_ready.py

Chay ban day du trong `06-lab-complete/` voi Docker. Dan phan **"Checklist Deliverable"** tu output thuc te cua script ben duoi. Khong sua script cham va khong thay output bang ket qua tuong tu.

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
Result: 12/12 tiêu chí đạt · 41/41 checks passed
🎉 PASS 12/12 — PRODUCTION READY!

Ghi chú từ cùng lần chạy: Docker image 181 MB; SIGTERM khi request đang chạy trả request 200 và process thoát mã 0; `docker stop` thoát mã 0 trong 0.6 giây.
```

## AI log

Ghi moi lan su dung AI de ho tro code Part 6 hoac cau tra loi: da hoi gi, nhan ho tro gi, ban tu sua gi va da tu kiem tra ra sao.

| Date | Cau hoi / muc dich | Ho tro nhan duoc | Thay doi va cach tu kiem tra |
|---|---|---|---|
| 2026-11-26 | Tim hieu loi 422 cua `/ask` khi gui JSON va y nghia yeu cau chay Python trong WSL2. | Duoc giai thich query parameter so voi JSON body va gioi han kiem tra SIGTERM tren Windows. | Chua sua code; can tu chay request va `check_production_ready.py` de xac nhan ket qua. |
| 2026-11-26 | Hoan thien dap an Part 2 sau khi build Docker va chay Compose. | AI doi chieu Dockerfile/Compose, doc kich thuoc image, tinh muc giam va kiem tra `/health`, `/ask`. | AI cap nhat cac muc Exercise 2.1-2.4; kich thuoc image duoc doc bang `docker image inspect`, Compose services hien healthy/running va hai endpoint tra HTTP 200. Hay doc lai va dam bao ban hieu cac so lieu truoc khi nop. |
| 2026-11-26 | Hoi ve ham `check_budget()` co san trong Part 4. | AI giai thich budget, status code va gioi han cua implementation trong `cost_guard.py`. | AI cap nhat Exercise 4.4 sau khi doi chieu `cost_guard.py` va `app.py`; khong chay test runtime moi cho phan nay. |
| 2026-11-26 | Hoan thien cac muc Part 4 con lai. | AI doi chieu app API key/JWT va rate limiter, sau do chay request local de lay output 401, 200 va 429. | AI ghi output da kiem chung, khong ghi token vao file; 10 request dau tra 200 va request thu 11 tra 429. Cac server test tren cong tam da duoc dung. |
| 2026-11-26 | Chay va dien Part 5, scaling va reliability. | AI test `/health`, `/ready`, scale 3 agent va chay `test_stateless.py`; lan dau script loi encoding `cp1252`, chay lai voi UTF-8 thi thanh cong. | AI cap nhat cac muc Part 5 bang ket qua test; Compose project `k5-day14-scaling` da duoc stop bang `docker compose down`. |
| 2026-11-26 | Cau hinh Part 6 bang environment variables. | AI cap nhat `app/config.py` de doc PORT, ENVIRONMENT, AGENT_API_KEY, REDIS_URL, RATE_LIMIT_PER_MINUTE va DAILY_BUDGET_USD; bo sung cac bien vao `.env.example`. | Pylance khong bao loi syntax/diagnostic; runtime test voi Python 3.10 xac nhan cac gia tri duoc parse va override dung. Checker `--static-only` xac nhan app doc env, `.env.example` du bien va `.env` nam trong `.gitignore`; cac check runtime bi bo qua theo che do static-only. |
| 2026-11-26 | Hoan thien toan bo TODO Part 6. | AI trien khai API health/readiness, API-key auth, Redis sliding-window rate limit va daily cost guard, JSON logging, graceful shutdown, Docker/Compose va Railway config. | Checker day du chay trong WSL Python 3.12 voi Docker Desktop 29.7.2: `PASS 12/12`, 41/41 checks; image 181 MB. Runtime da xac minh Redis persistence qua restart, /ready khi Redis down, API key, rate limit, cost guard va SIGTERM. `.env` duoc giu nguyen va khong doc/in noi dung. |
| 2026-11-26 | Hoan thien Part 7 va doi chieu yeu cau nop bai. | AI doc log container de tim loi `uvicorn`, build lai image, chay benchmark va fault injection, tong hop report, doi chieu `SUBMISSION.md` va rubric. | Hai agent healthy; `/ask` tra 200; Prometheus scrape duoc hai target; `promtool test rules` PASS. So lieu report duoc doi chieu voi JSON/CSV va anh chup; file nop bai duoc dat o goc repo. |
