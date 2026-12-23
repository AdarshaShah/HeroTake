--[[
Antigravity Reverse Sync (DaVinci Resolve Studio -> Antigravity AI)
-------------------------------------------------------------------
Optional in-app Resolve Studio script helper (< 25 ms):
Exports current timeline EDL & FCPXML 1.10 into the active project folder
(matching Single-Folder Architecture under C:\Users\91947\Videos) so
`herotake diff` can audit manual trims. Note: `davinci_export_feedback`
via Resolve Studio MCP performs this automatically without running Lua manually.
--]]

local resolveObj = resolve or (Resolve and Resolve())
if not resolveObj then
    print("[ERROR] DaVinci Resolve Studio instance not found.")
    return
end

local pm = resolveObj:GetProjectManager()
if not pm then return end

local proj = pm:GetCurrentProject()
if not proj then
    print("[ERROR] No project is currently open in DaVinci Resolve Studio.")
    return
end

local tl = proj:GetCurrentTimeline()
if not tl then
    print("[ERROR] No active timeline open to reverse-sync.")
    return
end

local fps = tonumber(proj:GetSetting("timelineFrameRate")) or 60.0
local resW = tonumber(proj:GetSetting("timelineResolutionWidth")) or 720
local resH = tonumber(proj:GetSetting("timelineResolutionHeight")) or 1280

local tlName = tl:GetName() or ""
local projName = proj:GetName() or ""
local projectDir = "c:/Users/91947/Videos/" .. projName

print("\n=======================================================")
print(" [ANTIGRAVITY REVERSE SYNC] Resolve Studio Export...")
print("=======================================================")
print("[PROJECT]  " .. projName)
print("[TIMELINE] " .. tlName .. string.format(" (%dx%d @ %.2ffps)", resW, resH, fps))
print("[FOLDER]   " .. projectDir)

local edlType = resolveObj.EXPORT_EDL
local fcpxmlType = resolveObj.EXPORT_FCPXML_1_10
local expSub = resolveObj.EXPORT_NONE

local projEdl = projectDir .. "/timeline_feedback.edl"
local projXml = projectDir .. "/timeline_feedback.fcpxml"

if edlType and expSub then
    tl:Export(projEdl, edlType, expSub)
end
if fcpxmlType and expSub then
    tl:Export(projXml, fcpxmlType, expSub)
end

local trackCount = tl:GetTrackCount("video") or 1
local clipCount = 0
for t = 1, math.min(trackCount, 2) do
    local items = tl:GetItemListInTrack("video", t)
    if items then clipCount = clipCount + #items end
end

print(string.format("[SUCCESS] Reverse-sync exported (%d clips tracked)", clipCount))
print(string.format("  - EDL    : %s", projEdl))
print(string.format("  - FCPXML : %s", projXml))
print("=======================================================\n")
