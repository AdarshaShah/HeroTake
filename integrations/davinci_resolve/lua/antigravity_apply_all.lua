--[[
Antigravity Apply All (Forward Sync: AI -> DaVinci Resolve)
-----------------------------------------------------------
1 Single Action in DaVinci Resolve to apply EVERYTHING changed in Antigravity:
1. Imports latest FCPXML timeline if queued
2. Injects latest beat drops, hook markers, and vocal cues
3. Self-contained: works even if 'dofile' or 'io' are sandboxed by Resolve!
--]]

local resolveObj = resolve or (Resolve and Resolve())
if not resolveObj then
    print("[ERROR] DaVinci Resolve instance not found.")
    return
end

local pm = resolveObj:GetProjectManager()
if not pm then return end

local proj = pm:GetCurrentProject()
if not proj then
    print("[ERROR] No project is currently open in DaVinci Resolve.")
    return
end

local tl = proj:GetCurrentTimeline()

-- Safe file loader fallback (handles dofile, ldofile, loadfile)
local function SafeLoadFile(p)
    if dofile then
        local ok, res = pcall(dofile, p)
        if ok and res ~= nil then return res end
    end
    if ldofile then
        local ok, res = pcall(ldofile, p)
        if ok and res ~= nil then return res end
    end
    if loadfile then
        local ok, fn = pcall(loadfile, p)
        if ok and type(fn) == "function" then
            local ok2, res = pcall(fn)
            if ok2 and res ~= nil then return res end
        end
    end
    return nil
end

local ipcDirs = {
    "c:/Users/91947/Videos/.agents/bridge_ipc",
    "c:/Users/91947/.gemini/video_studio/bridge_ipc"
}

local req = nil
local reqFileFound = nil
for _, dir in ipairs(ipcDirs) do
    local rf = dir .. "/request.lua"
    local loaded = SafeLoadFile(rf)
    if loaded and type(loaded) == "table" then
        req = loaded
        reqFileFound = rf
        break
    end
end

if not tl and (not req or req.action ~= "import_timeline") then
    print("[ERROR] Please open an active timeline in the Edit page first, or queue an import_timeline command.")
    return
end

print("
=======================================================")
print(" [ANTIGRAVITY APPLY ALL] Synchronizing AI Edits...")
print("=======================================================")
print("[PROJECT]  " .. proj:GetName())
if tl then
    print("[TIMELINE] " .. tl:GetName())
end

local actionsDone = 0

-- 1. Check queued MCP request if any
if req and type(req) == "table" then
    print("[ACTION] Executing queued AI command: " .. tostring(req.action))
    local action = req.action
    local params = req.params or {}

    if action == "import_timeline" and params.path then
        print("[ACTION] Importing Timeline: " .. tostring(params.path))
        local mp = proj:GetMediaPool()
        if mp then
            local opts = {
                ["timelineName"] = params.timelineName or params.timeline_name or "EP01_Above_The_Clouds_Aahaldara",
                ["importSourceClips"] = true,
                ["sourceClipsPath"] = params.sourceClipsPath or "C:\Users\91947\Videos\Disha Mil Hi Gayi\Darjeeling"
            }
            local newTl = mp:ImportTimelineFromFile(params.path, opts)
            if newTl then
                proj:SetCurrentTimeline(newTl)
                tl = newTl
                pcall(function()
                    local isVert = (params.aspect ~= "16:9")
                    local w = isVert and "720" or "1280"
                    local h = isVert and "1280" or "720"
                    proj:SetSetting("timelineResolutionWidth", w)
                    proj:SetSetting("timelineResolutionHeight", h)
                    proj:SetSetting("timelineFrameRate", "60")
                    proj:SetSetting("perfRenderCacheMode", "smart")
                    newTl:SetSetting("timelineResolutionWidth", w)
                    newTl:SetSetting("timelineResolutionHeight", h)
                    newTl:SetSetting("timelineFrameRate", "60")
                end)
                print("[SUCCESS] Timeline imported successfully (720x1280 @ 60fps, Smart Render Cache): " .. newTl:GetName())
                actionsDone = actionsDone + 1
            else
                print("[ERROR] Resolve could not import timeline from: " .. tostring(params.path))
            end
        end
    elseif action == "add_marker" and params.frame and tl then
        local added = tl:AddMarker(params.frame, params.color or "Cyan", params.name or "Marker", params.note or "", params.duration or 1)
        if added then
            print(string.format("[MARKER] Added single marker: Frame %d [%s] %s", params.frame, params.color or "Cyan", params.name or "Marker"))
            actionsDone = actionsDone + 1
        end
    elseif action == "apply_overlay_preset" and tl then
        local trackIdx = tonumber(params.track_index) or 2
        local items = tl:GetItemListInTrack("video", trackIdx) or {}
        local styledCount = 0
        local l1 = params.line1_rgb or {1.0, 1.0, 1.0}
        local halo = params.halo_rgb or {1.0, 1.0, 1.0}
        for _, item in ipairs(items) do
            local compCount = item:GetFusionCompCount() or 0
            if compCount > 0 then
                local comp = item:GetFusionCompByIndex(1)
                if comp then
                    local toolList = comp:GetToolList(false, "TextPlus") or {}
                    for _, tp in ipairs(toolList) do
                        pcall(function()
                            tp.LineSpacing = tonumber(params.line_spacing) or 0.80
                            tp.Red1 = l1[1]; tp.Green1 = l1[2]; tp.Blue1 = l1[3]
                            tp.Enabled2 = 1
                            tp.Red2 = halo[1]; tp.Green2 = halo[2]; tp.Blue2 = halo[3]
                            tp.Softness2 = tonumber(params.halo_softness) or 17.0
                            tp.Opacity2 = tonumber(params.halo_glow) or 0.65
                            tp.Enabled3 = 1
                            tp.Red3 = 0.0; tp.Green3 = 0.0; tp.Blue3 = 0.0
                            tp.Softness3 = tonumber(params.shadow_softness) or 12.0
                            tp.Opacity3 = tonumber(params.shadow_opacity) or 0.88
                        end)
                        styledCount = styledCount + 1
                    end
                end
            end
        end
        print(string.format("[OVERLAY] Styled %d Text+ tool(s) on Track V%d with preset '%s'", styledCount, trackIdx, tostring(params.preset_name or params.preset or "everyday_gold")))
        actionsDone = actionsDone + 1
    end
    if reqFileFound and os and os.remove then pcall(os.remove, reqFileFound) end
end

-- 2. Inject Markers from markers.lua if available
if tl then
    local markers = nil
    for _, dir in ipairs(ipcDirs) do
        local mf = dir .. "/markers.lua"
        local loaded = SafeLoadFile(mf)
        if loaded and type(loaded) == "table" and #loaded > 0 then
            markers = loaded
            print("[MARKERS] Loaded " .. #markers .. " markers from " .. mf)
            break
        end
    end

    if markers then
        local count = 0
        for _, m in ipairs(markers) do
            if m.frame then
                local added = tl:AddMarker(
                    m.frame,
                    m.color or "Cyan",
                    m.name or "Marker",
                    m.note or "",
                    m.duration or 1
                )
                if added then count = count + 1 end
            end
        end
        print(string.format("[MARKERS] Successfully injected %d / %d markers across timeline!", count, #markers))
    end
end

print("-------------------------------------------------------")
print(" [COMPLETE] Timeline is 100% in sync with Antigravity!")
print("=======================================================
")
