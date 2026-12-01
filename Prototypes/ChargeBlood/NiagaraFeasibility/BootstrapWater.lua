local directory=debug.getinfo(1,"S").source:gsub("^@",""):match("^(.*[/\\])")
local root=directory:match("^(.-)[/\\]Live[/\\]")
local function log(s) print("[NativeWater] "..s.."\n") end
local phase=0
LoopInGameThreadWithDelay(500,function()
    if phase==2 then return end
    local pc=FindFirstOf("PlayerController");if not pc or not pc:IsValid() then return end
    local world=pc:GetWorld();if not world or not world:IsValid() then return end
    if world:GetFullName():find("/Game/NativeWater/WaterLab",1,true) then
        phase=2
        ExecuteInGameThreadWithDelay(1200,function()
            local ok,msg=pcall(dofile(directory.."Check.lua"),root,log)
            if not ok then log("TRIAL_FAILED "..tostring(msg)) end
        end)
    elseif phase==0 then
        phase=1
        StaticFindObject("/Script/Engine.Default__GameplayStatics"):OpenLevel(pc,FName("/Game/NativeWater/WaterLab"),true,"game=/Script/Engine.GameModeBase")
    end
end)
