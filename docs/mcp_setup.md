# Model Context Protocol (MCP) Setup Guide

HeroTake integrates with **DaVinci Resolve** using the standard Model Context Protocol (MCP).

---

## 1. Antigravity Configuration

Add the following to your `~/.gemini/config/mcp_config.json`:

```json
{
  "mcpServers": {
    "davinci-resolve": {
      "command": "python",
      "args": ["<PATH_TO_HEROTAKE>/integrations/davinci_resolve/mcp_resolve_server.py"]
    }
  }
}
```

---

## 2. Verification

Run the HeroTake pre-flight doctor:
```bash
herotake doctor
```
When DaVinci Resolve is installed on your machine, it will display:
```text
[4/4] DaVinci Resolve:     ✅ Installed
```
