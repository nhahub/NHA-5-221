# n8n Chatbot Setup (Docker Desktop, Windows)

## Prerequisites

- Docker Desktop running.
- The FastAPI service from Milestone 8 running: `python -m us_accidents.api serve` (keep this window open).
- A free Groq API key from https://console.groq.com/keys.

## 1. Start n8n

```powershell
cd "D:\Depi\Final Project\python implementation"
$key = -join ((48..57 + 65..90 + 97..122) | Get-Random -Count 40 | ForEach-Object { [char]$_ })
Set-Content -Path .env.n8n -Encoding ascii -Value "N8N_ENCRYPTION_KEY=$key"
Add-Content -Path .gitignore -Value ".env.n8n"
docker compose --env-file .env.n8n -f docker-compose.n8n.yml up -d
```

Open http://localhost:5678 and create the owner account.

## 2. Check that n8n can reach the API

```powershell
docker exec us-accidents-n8n wget -qO- http://host.docker.internal:8000/health
```

Expected: the JSON health response. If this fails, the API is only listening on 127.0.0.1 from the container's point of view. Send the error and the output of `python -m us_accidents.api serve --help` so the serve command can be adjusted.

## 3. Add the Groq credential

n8n > Credentials > Create credential > search "Groq" > paste the API key > Save. The key stays in n8n's encrypted credential store and is never written to the workflow file.

## 4. Import the workflow

n8n > Workflows > Create workflow > menu (three dots) > Import from file > select `n8n/workflows/us_accidents_chatbot.json`.

Then:

1. Open the node "Groq Chat Model" and select the Groq credential you created.
2. Open each tool node (analytics_overview, analytics_counts, analytics_geography, predict_options, predict_severity) once and confirm the URL starts with `http://host.docker.internal:8000`.
3. Save, then switch the workflow to Active (Publish).

## 5. Test

Open http://localhost:5678/webhook/us-accidents-chat/chat for the hosted chat page, or run:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\test_chatbot.ps1
```

Expected behaviour:

- State, severity and hour questions return numbers that match `GET /analytics/counts`.
- The SQL request is refused.
- Prediction requests first list the accepted fields, then call `/predict`.

## Stop and restart

```powershell
docker compose --env-file .env.n8n -f docker-compose.n8n.yml stop
docker compose --env-file .env.n8n -f docker-compose.n8n.yml start
```

Workflows and credentials persist in the `n8n_data` Docker volume.

## Website integration (Milestone 10)

The website calls the chat webhook `http://localhost:5678/webhook/us-accidents-chat/chat`. Allowed browser origins are set in the Chat Trigger node (`http://localhost:5173`, `http://127.0.0.1:5173`, `http://localhost:3000`). Edit them there when the website is deployed.
