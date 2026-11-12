# Model Context Protocol (MCP) Setup Guide

HeroTake integrates with **CutWire Drift** and **DaVinci Resolve** using standard Model Context Protocol (MCP) servers.

---

## 1. Antigravity Configuration

Add the following to your `~/.gemini/config/mcp_config.json`:

```json
{
  "mcpServers": {
    "drift": {
      "command": "drift.exe",
      "args": ["--mcp-stdio"]
    },
    "davinci-resolve": {
      "command": "python",
      "args": ["<PATH_TO_HEROTAKE>/integrations/davinci_resolve/mcp_resolve_server.py"]
    }
  }
}
```

---

## 2. Claude Desktop / Claude Code Configuration

Add the following to your `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "drift": {
      "command": "drift.exe",
      "args": ["--mcp-stdio"]
    }
  }
}
```

---

## 3. Cursor Configuration

Under **Cursor Settings > Features > MCP**, click **Add New MCP Server**:
- **Name**: `drift`
- **Type**: `command`
- **Command**: `drift.exe --mcp-stdio`

---

## 4. Verification

Run the HeroTake pre-flight doctor:
```bash
herotake doctor
```
If CutWire Drift is running on your machine, it will display:
```text
[4/5] CutWire Drift:       ✅ Installed
```
