# Deployment

Three ways to give agents access, from simplest to most shared.

## 1. Per-project stdio

Each project's MCP config points at the same installed binary:

```json
{
  "mcpServers": {
    "tubelab": {
      "command": "ytlab-mcp"
    }
  }
}
```

The agent spawns one process per session. This is the easiest option and the one to
start with. Each project can isolate its cache:

```json
{
  "mcpServers": {
    "tubelab": {
      "command": "ytlab-mcp",
      "env": {
        "YTLAB_CACHE_DIR": "/home/prtk/.cache/ytlab-beyond-kaal"
      }
    }
  }
}
```

## 2. One HTTP server for several channels

Run a single streamable HTTP server and point every project at it:

```bash
ytlab-mcp --http --host 127.0.0.1 --port 8765
```

Endpoint: `http://127.0.0.1:8765/mcp`.

A remote MCP entry in opencode:

```jsonc
{
  "mcp": {
    "tubelab": {
      "type": "remote",
      "url": "http://127.0.0.1:8765/mcp",
      "enabled": true
    }
  }
}
```

All projects then share one cache, so a channel analysed for one channel is warm for
the next. The trade-off is one process to keep alive.

### systemd user service

Save as `~/.config/systemd/user/ytlab-mcp.service`:

```ini
[Unit]
Description=ytlab MCP server
After=network-online.target

[Service]
ExecStart=%h/.local/bin/ytlab-mcp --http --host 127.0.0.1 --port 8765
Environment=YTLAB_CACHE_DIR=%h/.cache/ytlab
Restart=on-failure
RestartSec=5

[Install]
WantedBy=default.target
```

Then:

```bash
systemctl --user daemon-reload
systemctl --user enable --now ytlab-mcp
systemctl --user status ytlab-mcp
```

Adjust `ExecStart` to the real path (`which ytlab-mcp`) if the package was installed
in a virtualenv.

## 3. Docker

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY . /app
RUN pip install --no-cache-dir "/app[full]"
ENV YTLAB_CACHE_DIR=/data
VOLUME /data
EXPOSE 8765
CMD ["ytlab-mcp", "--http", "--host", "0.0.0.0", "--port", "8765"]
```

```bash
docker build -t ytlab-mcp .
docker run -d --name ytlab-mcp -p 127.0.0.1:8765:8765 -v ytlab-cache:/data ytlab-mcp
```

The cache volume keeps channel baselines between restarts.

## Remote machines

The server has no authentication of its own. Do not bind it to `0.0.0.0` on an
untrusted network. Pick one:

- **SSH tunnel** from the remote machine:
  `ssh -N -L 8765:127.0.0.1:8765 user@host`. The remote MCP URL stays
  `http://127.0.0.1:8765/mcp`.
- **Reverse proxy with auth** (Caddy, nginx, Tailscale, or a private WireGuard
  network). Put the proxy in front, keep ytlab bound to localhost.

## Keeping it working

YouTube changes often. If extraction starts failing, update yt-dlp first:

```bash
pip install -U yt-dlp
```

Then clear the cache if the failure was cached:

```bash
ytlab cache clear
ytlab doctor
```

`ytlab doctor` prints the yt-dlp version, MCP version, cache path and a live network
check. Use `ytlab doctor --skip-network` when offline.

## Cookies

Age-restricted or login-required videos need cookies. Export a Netscape
`cookies.txt` from a browser you control, then:

```bash
export YTLAB_COOKIES=/path/to/cookies.txt
```

or pass `--cookies /path/to/cookies.txt` to the CLI. Treat the file as a password:
it is not read by ytlab except to hand to yt-dlp, and it should never be committed.
