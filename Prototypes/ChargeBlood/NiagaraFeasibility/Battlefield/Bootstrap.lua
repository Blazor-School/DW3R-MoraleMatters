local directory = debug.getinfo(1,"S").source:gsub("^@",""):match("^(.*[/\\])")
local root = assert(directory:match("^(.-)[/\\]Live[/\\]")).."/Battlefield/"
local game = StaticFindObject("/Script/Engine.Default__GameplayStatics")
local map = "/Game/Map/Stage/stage00_koukin/stage00_koukin"
local traveling, last = false, ""
local function log(s) print("[FieldWater] "..s.."\n") end
LoopInGameThreadWithDelay(400,function()
    local pc=FindFirstOf("PlayerController")
    if not pc or not pc:IsValid() then return end
    local world=pc:GetWorld()
    if not world or not world:IsValid() then return end
    if not world:GetFullName():find(map,1,true) then
        if not traveling then
            traveling=true
            log("OPEN "..map)
            game:OpenLevel(pc,FName(map),true,"game=/Script/Engine.GameModeBase")
        end
        return
    end
    local f=io.open(root.."command.txt","r")
    if not f then return end
    local command=f:read("*l");f:close()
    if command and command~=last then
        last=command
        log("TASK "..command.." "..world:GetFullName())
        local ok,err=pcall(function() dofile(root.."Trial.lua")(root,log,pc,command) end)
        if not ok then log("FAILED "..tostring(err)) end
    end
end)
