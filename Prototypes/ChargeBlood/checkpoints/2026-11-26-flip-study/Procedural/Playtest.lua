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

local seed=513
local baselineRenderer=dofile(directory.."baseline/Preview.lua")
local baselineSurface=dofile(directory.."baseline/Surface.lua")

local function diagnostic(mode)
    local file=assert(io.open(directory.."baseline/Surface.lua","r"))
    local original=file:read("*a")
    file:close()
    local edits
    if mode=="deformation" then
        original,edits=original:gsub("0%.92%+0%.12%*sin%(18%*u%+5%*w%+phase%)","0.92")
        assert(edits==1,"Could not isolate baseline fan carrier")
        original,edits=original:gsub("%+0%.074%*sin%(24%*u%-10%*w%+phase%)%+0%.031%*sin%(69%*u%+13%*w%)","")
    else
        original,edits=original:gsub("%(i%+j%)%%2==0","(i*17+j*7+i*j)%%7<3")
    end
    assert(edits==1,"Baseline diagnostic source changed")
    return assert(load(original,"baseline "..mode))()
end

local function captureFrames()
    local g=geometry
    local controller,reviewCamera,originalTarget,reviewHUD
    local paused=false
    local function cleanup()
        if preview then preview.clear();preview=nil end
        if paused then game:SetGamePaused(player,false);paused=false end
        if valid(controller) and valid(originalTarget) then controller:SetViewTargetWithBlend(originalTarget,0,0,0,false) end
        if valid(reviewHUD) then reviewHUD:SetVisibility(0) end
        if valid(reviewCamera) then reviewCamera:K2_DestroyActor() end
    end

    local ok,err=pcall(function()
        controller=game:GetPlayerController(player,0)
        originalTarget=controller:GetViewTarget()
        local baseView=camera:GetCameraRotation()
        local rotation={Pitch=4,Yaw=baseView.Yaw+25,Roll=0}
        local forward,right=orient:GetForwardVector(rotation),orient:GetRightVector(rotation)
        local up=g.vector(0,0,1)
        local eye=g.add(camera:GetCameraLocation(),g.add(g.scale(right,128),g.vector(0,0,172)))
        local positions={normal=eye,close=g.add(g.add(eye,g.scale(forward,212)),g.scale(right,8))}
        local anchor=g.add(eye,g.add(g.scale(forward,480),g.add(g.scale(right,-118),g.vector(0,0,18))))
        local strike=g.unit(g.add(g.scale(right,0.98),g.add(g.scale(forward,0.16),g.vector(0,0,0.10))),right)
        local side=g.unit(g.cross(up,strike),forward)
        local normal=g.cross(strike,side)
        local world=player:GetWorld()
        reviewCamera=world:SpawnActor(StaticFindObject("/Script/Engine.CameraActor"),eye,rotation)
        assert(valid(reviewCamera),"Could not spawn the fixed review camera")
        local hud=FindFirstOf("BattleHUDManager")
        reviewHUD=valid(hud) and hud.Battle2DHUDWidget
        if valid(reviewHUD) then reviewHUD:SetVisibility(1) end
        local groups={
            {view="normal",ages={0.040,0.070,0.105,0.147,0.193,0.260}},
            {view="close",ages={0.040,0.070,0.105,0.147,0.193,0.260}},
            {view="close",diagnostic=true},
            {view="close",sequence=true}
        }
        local function group(index)
            if not groups[index] then cleanup();log("matched capture complete");return end
            local task=groups[index]
            local records={}
            if task.ages then
                for _,age in ipairs(task.ages) do
                    records[#records+1]={age=age,tag="previous",backend=baselineRenderer,source=baselineSurface}
                    records[#records+1]={age=age,tag="revised",backend=renderer,source=surface}
                end
            elseif task.diagnostic then
                for _,mode in ipairs({"triangulation","deformation"}) do
                    records[#records+1]={age=0.070,tag=mode,backend=baselineRenderer,source=diagnostic(mode)}
                end
            else
                for i=0,42 do
                    records[#records+1]={age=i/60,tag="replay",backend=renderer,source=surface}
                end
            end

            if paused then
                game:SetGamePaused(player,false)
                paused=false
            end
            local location=positions[task.view]
            reviewCamera:K2_SetActorLocationAndRotation(location,rotation,false,{},true)
            controller:SetViewTargetWithBlend(reviewCamera,0,0,0,false)
            local function step(i)
                local success,failure=pcall(function()
                    if not records[i] then
                        if preview then preview.clear();preview=nil end
                        group(index+1)
                        return
                    end
                    local expected=positions[task.view]
                    local difference=g.sub(camera:GetCameraLocation(),expected)
                    assert(g.dot(difference,difference)<4,"Review camera moved from its recorded position")
                    local record=records[i]
                    if preview then preview.clear() end
                    preview=record.backend.new(world,anchor,strike,side,normal,record.source.new(g,seed))
                    local stats=preview.draw(record.age)
                    log(("%s %s %.3fs, %d openings, %d rim segments, %d filaments, %d drops"):format(
                        task.view,record.tag,record.age,stats.openings,stats.rimSegments,stats.filaments,stats.drops))
                    ExecuteInGameThreadWithDelay(133,function()
                        system:ExecuteConsoleCommand(player,"Shot",controller)
                        ExecuteInGameThreadWithDelay(190,function() step(i+1) end)
                    end)
                end)
                if not success then log("capture failed: "..tostring(failure));cleanup() end
            end
            ExecuteInGameThreadWithDelay(450,function()
                paused=game:SetGamePaused(player,true)
                log("fixed view "..task.view..", world paused="..tostring(paused))
                step(1)
            end)
        end
        group(1)
    end)
    if not ok then log("setup failed: "..tostring(err));cleanup() end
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
