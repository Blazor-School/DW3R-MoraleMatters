local function valid(object) return object and object:IsValid() end
local function log(message) print("[ChargeParticleStudy] "..message.."\n") end
local script=debug.getinfo(1,"S").source:gsub("^@","")
local directory=script:match("^(.*[/\\\\])")
local geometry=dofile(directory.."GoreGeometry.lua")
local simulation=dofile(directory.."Frame.lua")
local renderer=dofile(directory.."Render.lua")
local game=StaticFindObject("/Script/Engine.Default__GameplayStatics")
local system=StaticFindObject("/Script/Engine.Default__KismetSystemLibrary")
local orient=StaticFindObject("/Script/Engine.Default__KismetMathLibrary")
local phase,player,camera="title"
local titleSteps,stageSteps,characterTries,briefingTries=0,0,0,0
local freeMode,lastLevel=false,nil
local preview

local data=dofile(directory.."DataPath.lua")
local full=simulation.new(data.frames,data.scale)
local function captureFrames() dofile(directory.."Round.lua")(directory,player,geometry,renderer,full) end
local function travel()
    local title=FindFirstOf("TitleManager")
    if valid(title) and not freeMode then
        titleSteps=titleSteps+1
        local widget=title.TitleWidget
        local menu=valid(widget) and widget.BP_parts_menu_title_area
        if valid(menu) and menu:IsVisible() and valid(menu.BP_parts_menu_title_item_00) and menu.BP_parts_menu_title_item_00:IsVisible() then
            widget:OnClickedMenu()
        elseif titleSteps%3==1 then title:OnStart() else title:OnDecide() end
        return
    end
    local app=FindFirstOf("AppGameInstanceBase")
    if not valid(app) then return end
    local level=game:GetCurrentLevelName(app,true):ToString()
    if level~=lastLevel then log("level "..level);lastLevel=level end
    if level=="L_JOP" then
        local intro=FindFirstOf("JOPHUDManager")
        if valid(intro) then intro:OnStart() end
        return
    end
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
    local loading=FindFirstOf("BattleLoadingHUDManager")
    if valid(loading) and valid(loading.LoadingWidget) and loading.LoadingWidget:IsInViewport() then loading:OnDecide();return end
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
end
LoopInGameThreadWithDelay(1000,function()
    if phase~="title" then return end
    local ok,errorMessage=pcall(travel)
    if not ok then phase="done";log(errorMessage) end
end)
