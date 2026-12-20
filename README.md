# Raspberry Llama Chat

A minimal Streamlit chat application for testing a llama.cpp model running on a Raspberry Pi.

## Raspberry Pi model server

Start llama.cpp on the Pi and bind it to the LAN/Docker host:

```bash
./build/bin/llama-server \
  -m models/smollm2-135m-q4_k_m.gguf \
  --host 0.0.0.0 \
  --port 8088 \
  -t 4
```

Verify the OpenAI-compatible API:

```bash
curl http://127.0.0.1:8088/v1/models
```

## Run with Docker

```bash
docker compose up -d --build
```

Open `http://<raspberry-pi-ip>:8501`.

Use the sidebar to save named skills into SQLite, select one or more saved skills, and send them as system instructions with each chat request. Skill data is persisted in `./data/skills.db`.

The default endpoint is `http://host.docker.internal:8088/v1`. Override it with an `.env` file if needed:

```env
LLM_ENDPOINT=http://host.docker.internal:8088/v1
LLM_MODEL=models/smollm2-135m-q4_k_m.gguf
```

## Run locally

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
LLM_ENDPOINT=http://192.168.0.109:8088/v1 streamlit run app.py
```
