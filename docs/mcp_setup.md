# Model Context Protocol (MCP) Setup Guide

HeroTake integrates with **DaVinci Resolve Studio 21.2+** using Blackmagic Design's **native built-in `ResolveMCP.exe` server** (no custom Resolve MCP wrapper required).

---

## 1. Antigravity Configuration

Add the following to your `~/.gemini/config/mcp_config.json`:

```json
{
  "mcpServers": {
    "davinci-resolve": {
      "command": "C:\\Program Files\\Blackmagic Design\\DaVinci Resolve\\ResolveMCP.exe",
      "args": []
    }
  }
}
```

Ensure **External scripting using** is set to **Local** in DaVinci Resolve Studio (*Preferences → System → General*).

---

## 2. Verification

Run the HeroTake pre-flight doctor:
```powershell
python -m herotake doctor
```
When DaVinci Resolve Studio is installed on your machine, it will display:
```text
[4/4] DaVinci Resolve:     ✅ Installed
```
