# OpenAI-compatible local harness

This is a small browser client for testing local OpenAI-compatible model servers.
It has no model runtime and does not require Docker.

## Start

Start the MLX-VLM model server first, then run:

```bash
./start.sh
```

Open <http://127.0.0.1:8090>.

The default upstream is:

```text
http://127.0.0.1:8089/v1
```

Override it for another OpenAI-compatible server:

```bash
MLX_API_BASE_URL=http://127.0.0.1:1234/v1 ./start.sh
```

The harness supports model discovery, text chat, and image input. It uses a local placeholder API key (`sk-local`) because the MLX-VLM server does not require authentication.

## Stop

```bash
./stop.sh
```
