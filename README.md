# donecat 🐱

A little white cat runs in your macOS menu bar. When a job finishes, a **giant
cat fills the screen** — your "it's done!" alarm. The signal comes over **MCP**,
so an agent (Claude Code, Claude Desktop, …) can throw the cat the moment a long
task wraps up.

![giant cat](donecat/assets/cat-big.png)

## How it works

```
  ┌───────────────┐   calls tool `done`   ┌────────────────┐   POST /alert   ┌──────────────┐
  │  MCP client   │ ───────────────────▶ │ donecat-mcp     │ ──────────────▶ │ donecat app  │
  │ (Claude, …)   │                       │ (stdio server)  │  127.0.0.1:8787 │ (menu bar)   │
  └───────────────┘                       └────────────────┘                 └──────┬───────┘
                                                                                     ▼
                                                                          🐱 giant cat, full screen
```

Two pieces that talk over a tiny local HTTP port:

- **the menu-bar app** (`donecat.app`) — a RunCat-style running cat sits in the
  menu bar and keeps a listener open on `127.0.0.1:8787`. It runs faster when the
  CPU is busy. A POST makes the giant cat take over every screen for a few
  seconds, with a sound.
- **the MCP server** (`donecat.mcp_server`) — exposes the `done` tool (and
  `ping`). Any MCP client can call it; it just POSTs to the app.

Keeping them separate means the app stays resident while the MCP server is
spawned and killed by the client as needed.

## Install

The menu-bar app is macOS-only (it uses `rumps` / PyObjC). The MCP server runs
anywhere.

```bash
git clone https://github.com/amersh-io/donecat
cd donecat
python -m venv .venv && source .venv/bin/activate
pip install -e ".[app]"      # app + MCP server (macOS)
# or just the signaller, e.g. on a server:
pip install -e .             # MCP server only
```

## Run

**1. Start the menu bar cat** (leave it running):

```bash
donecat            # or: python -m donecat.app
```

You'll see the cat running up top. Click it → **Test cat** to check the popup.

**2. Register the MCP server** with your client. For Claude Code:

```bash
claude mcp add donecat -- donecat-mcp
```

Or by hand (e.g. Claude Desktop `claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "donecat": { "command": "donecat-mcp" }
  }
}
```

**3. Ask your agent to call `done`** when something finishes. It throws the cat.

```python
# what the tool does, roughly:
done(title="Build finished", message="all tests green", seconds=6)
```

### Poke it without MCP

```bash
curl -s localhost:8787/health
curl -s -X POST localhost:8787/alert \
     -H 'content-type: application/json' \
     -d '{"title":"Done!","message":"deploy complete","seconds":5}'
```

## Config

| env var         | default     | meaning                          |
|-----------------|-------------|----------------------------------|
| `DONECAT_HOST`  | `127.0.0.1` | listener host (app + MCP server) |
| `DONECAT_PORT`  | `8787`      | listener port                    |

Alert fields (all optional): `title`, `message`, `seconds`, `sound`.

## Two cats

The fullscreen cat comes in two styles — pass `style` on the alert (or set
`DONECAT_STYLE`):

| style           | image                        |
|-----------------|------------------------------|
| `draw` (default)| `donecat/assets/cat-big.png` (illustrated "Task Done!") |
| `real`          | `donecat/assets/cat-real.png` (photo kitten, paws up)   |

```bash
curl -s -X POST localhost:8787/alert -d '{"title":"Done!","style":"real"}'
```

## Art

The cats are generated. The menu bar frames are sliced from `art/run-sheet.png`
by `tools/make_frames.py` into `donecat/assets/run_0.png` … `run_4.png`.
Re-slice with:

```bash
pip install Pillow
python tools/make_frames.py
```

## License

MIT.
