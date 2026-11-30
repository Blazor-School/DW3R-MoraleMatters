local function valid(object) return object and object:IsValid() end
local function log(message) print("[ChargeBloodPrototype] "..message.."\n") end
local script=debug.getinfo(1,"S").source:gsub("^@","")
local directory=script:match("^(.*[/\\\\])")
local geometry=dofile(directory.."GoreGeometry.lua")
local surface=dofile(directory.."Surface.lua")
local renderer=dofile(directory.."Preview.lua")
local game=StaticFindObject("/Script/Engine.Default__GameplayStatics")
local system=StaticFindObject("/Script/Engine.Default__KismetSystemLibrary")
local orient=StaticFindObject("/Script/Engine.Default__KismetMathLibrary")
local phase,player,camera="title"
local titleSteps,stageSteps,characterTries,briefingTries=0,0,0,0
local freeMode,lastLevel=false,nil
local preview

local function createPreview()
    local g=geometry
    local rotation=camera:GetCameraRotation()
    local forward,right=orient:GetForwardVector(rotation),orient:GetRightVector(rotation)
    local up=g.vector(0,0,1)
    local anchor=g.add(camera:GetCameraLocation(),g.add(g.scale(forward,345),g.add(g.scale(right,-110),g.vector(0,0,13))))
    local strike=g.unit(g.add(g.scale(right,0.98),g.add(g.scale(forward,0.18),g.vector(0,0,0.15))),right)
    local side=g.unit(g.cross(up,strike),forward)
    local normal=g.cross(strike,side)
    return renderer.new(player:GetWorld(),anchor,strike,side,normal,surface.new(geometry,513))
end

local function captureFrames()
    local ok,err=pcall(function()
        if preview then preview.clear() end
        preview=createPreview()
        local controller=game:GetPlayerController(player,0)
        local ages={0.041,0.068,0.105,0.147,0.193,0.261,0.382}
        for i=1,31 do ages[#ages+1]=i/60 end
        local function step(i)
            local success,failure=pcall(function()
                if not ages[i] then preview.clear(); preview=nil; log("capture complete"); return end
                local a=ages[i]
                local stats=preview.draw(a)
                log(("%02d %.3fs, %d openings, %d rim segments, %d filaments, %d drops"):format(
                    i,a,stats.openings,stats.rimSegments,stats.filaments,stats.drops))
                ExecuteInGameThreadWithDelay(135,function()
                    system:ExecuteConsoleCommand(player,"Shot",controller)
                    ExecuteInGameThreadWithDelay(165,function() step(i+1) end)
                end)
            end)
            if not success then log("capture failed: "..tostring(failure)); if preview then preview.clear();preview=nil end end
        end
        step(1)
    end)
    if not ok then log("setup failed: "..tostring(err)) end
end

local function travel()
    local app=FindFirstOf("AppGameInstanceBase")
    if not valid(app) then return end
    local level=game:GetCurrentLevelName(app,true):ToString()
    if level~=lastLevel then log("level "..level);lastLevel=level end
    local hud=FindFirstOf("BattleHUDManager")
    if valid(hud) and valid(hud.Battle2DHUDWidget) and hud.Battle2DHUDWidget:IsInViewport() then
        local manager=FindFirstOf("CharacterManager")
        local candidate=valid(manager) and manager:BPGetPlayerCharacter(0)
        if not valid(candidate) then return end
        local cameraManager=game:GetPlayerCameraManager(candidate,0)
        if not valid(cameraManager) then return end
        player,camera=candidate,cameraManager
        phase="ready"
        ExecuteInGameThreadWithDelay(10500,function() captureFrames() end)
        log("battle ready "..level)
        return
    end
    if level:find("L_Battle",1,true) then
        local briefing=FindFirstOf("BriefingHUDManager")
        local panel=valid(briefing) and briefing.MainWidget
        if briefingTries==0 and valid(panel) and panel:IsInViewport() and panel:IsVisible() and not briefing:IsPauseMenu() then
            briefingTries=1
            ExecuteInGameThreadWithDelay(1800,function()
                if valid(briefing) and valid(panel) and panel:IsInViewport() and not briefing:IsPauseMenu() then
                    log("starting visible briefing")
                    briefing:OnClickedStart1P()
                end
            end)
        end
        return
    end
    local character=FindFirstOf("CharaSelectManager")
    if valid(character) and stageSteps>=2 and characterTries<12 then
        characterTries=characterTries+1
        if characterTries%3==0 then
            log("choosing native character")
            character:OnDecide()
        end
        return
    end
    local stage=FindFirstOf("StageSelectManager")
    if valid(stage) and valid(stage.StageSelectWidget) and stageSteps<2 then
        local name=stage.StageSelectWidget.BP_parts_stage_select_subtitle.TextBlock_battle_name:GetText():ToString()
        if name:find("Yellow Turban",1,true) then
            stageSteps=stageSteps+1
            log("confirming "..name.." step "..stageSteps)
            stage:OnDecide()
        else
            stage:OnWheelDown()
        end
        return
    end
    local modes=FindFirstOf("ModeSelectManager")
    if valid(modes) and valid(modes.ModeSelectWidget) and not freeMode then
        freeMode=true
        log("entering native Free Mode")
        modes:StartFreeMode()
        return
    end
    local title=FindFirstOf("TitleManager")
    if valid(title) and titleSteps<9 and not freeMode then
        titleSteps=titleSteps+1
        if titleSteps==1 then title:OnStart() else title:OnDecide() end
    end
end
LoopInGameThreadWithDelay(1000,function()
    if phase~="title" then return end
    local ok,errorMessage=pcall(travel)
    if not ok then phase="done";log(errorMessage) end
end)
