# Railway Deployment

## Current deployment

- Platform: Railway
- Service: `day14-agent`
- Source directory: `06-lab-complete/`
- Public URL: <https://day14-agent-production-7f96f70f.up.railway.app>
- Redis: Railway Redis service in the same project
- Confirmed checks: `GET /health`, `GET /ready`, and authenticated `POST /ask` succeeded.

## Deploy from the repository

The project is configured to build with the Dockerfile and use `/health` as its Railway health check (`06-lab-complete/railway.toml`).

```powershell
cd .\06-lab-complete
npm i -g @railway/cli
railway login
railway up
```

For a new Railway project, initialize it and create an application service first:

```powershell
railway init
railway add --service day14-agent
```

If the project already has the `day14-agent` service, do not create it again. Create a Redis database in the same Railway project before relying on readiness, rate limiting, or the cost guard.

## Railway variables

Set these on the **`day14-agent` service** in Railway's Variables tab:

| Variable | Value |
| --- | --- |
| `AGENT_API_KEY` | A strong secret generated for this agent. This authenticates callers; it is not an OpenAI or Google provider key. |
| `REDIS_URL` | Reference the Redis service's `REDIS_URL`, for example `${{Redis.REDIS_URL}}` if the database service is named `Redis`. |

Use the Dashboard's variable reference picker so the service name and variable match exactly. Do not commit real secrets or include them in screenshots.

Railway supplies `PORT`; the container listens on `0.0.0.0:$PORT`. The deployment logs showed port `8080`, so the domain's Target Port must match the port shown by the running service. Do not assume it is always `8000`.

## Verify the deployment

In PowerShell:

```powershell
$baseUrl = "https://day14-agent-production-7f96f70f.up.railway.app"
Invoke-RestMethod "$baseUrl/health"
Invoke-RestMethod "$baseUrl/ready"

$headers = @{ "X-API-Key" = "<your AGENT_API_KEY>" }
$body = @{ question = "Hello" } | ConvertTo-Json
Invoke-RestMethod -Uri "$baseUrl/ask" -Method Post `
  -ContentType "application/json" -Headers $headers -Body $body
```

Expected results:

- `/health` returns `{"status":"ok"}`.
- `/ready` returns `{"status":"ready"}` when Redis is reachable.
- `/ask` returns the mock agent's answer when called with the correct `X-API-Key`.

## Logs and troubleshooting

Run these commands from `06-lab-complete/` to inspect the latest deployment:

```powershell
railway logs --deployment --latest --lines 60
railway logs --build --latest --lines 60
```

- A `502` from Railway means the edge could not reach the application. Check the app's listening port in deploy logs and make the domain Target Port match.
- If `/ready` returns `503`, check that `REDIS_URL` references the Railway Redis service.
- If `railway up` reports an indexing error under `.venv312`, the repository `.gitignore` excludes that local virtual environment; retry the upload.

## Evidence

- [Railway service running](screenshots/running.png)
- [Railway dashboard](screenshots/dashboard.png)
- [Health endpoint](screenshots/testHealth.png)
- [Authenticated ask request](screenshots/testAsk.png)
