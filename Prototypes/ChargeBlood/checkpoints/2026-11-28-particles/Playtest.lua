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

local seed=513
local proceduralRenderer=dofile(directory.."checkpoint/Preview.lua")
local proceduralSurface=dofile(directory.."checkpoint/Surface.lua")
local data=dofile(directory.."DataPath.lua")
local read=simulation.new(data.frames,data.scale)
local function fluid(age)
    local ms=math.floor(age*1000+0.5)
    if ms==147 or ms==193 then
        local slot=ms==147 and 82 or 83
        local sections,stats=read((slot-1)/200)
        stats.sample=ms/1000
        return sections,stats
    end
    return read(age)
end

local function captureFrames()
    if data.combat then
        dofile(directory.."Combat.lua")(directory,player,geometry,renderer,fluid)
        return
    end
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
        local positions={normal=eye,close=g.add(g.add(eye,g.scale(forward,168)),g.scale(right,78))}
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
        positions.side=g.add(positions.close,g.scale(right,218))
        local focus=g.add(anchor,g.scale(strike,110))
        local aim=g.sub(focus,positions.side)
        local rotations={
            normal=rotation,close=rotation,
            side={Pitch=math.deg(math.atan(aim.Z,math.sqrt(aim.X*aim.X+aim.Y*aim.Y))),
                Yaw=math.deg(math.atan(aim.Y,aim.X)),Roll=0}
        }
        local ages={0.040,0.070,0.105,0.147,0.193,0.260}
        local groups={
            {view="normal",ages=ages}, {view="close",ages=ages},
            {view="side",ages={0.105,0.147,0.193}},
            {view="close",material=true}, {view="normal",replay=true}
        }
        local function group(index)
            if not groups[index] then cleanup();log("matched capture complete");return end
            local task=groups[index]
            local records={}
            local function pair(age)
                records[#records+1]={age=age,tag="procedural"}
                records[#records+1]={age=age,tag="particles"}
            end
            if task.ages then
                for _,age in ipairs(task.ages) do pair(age) end
            elseif task.material then
                records={{age=0.105,tag="particles"},{age=0.105,tag="transmission",finish="transmission"},{age=0.105,tag="alpha blend",finish="blend"}}
            else
                for i=0,24 do pair(i/60) end
            end

            if paused then
                game:SetGamePaused(player,false)
                paused=false
            end
            local location=positions[task.view]
            reviewCamera:K2_SetActorLocationAndRotation(location,rotations[task.view],false,{},true)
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
                    if preview then preview.clear();preview=nil end
                    collectgarbage("collect")
                    local stats
                    if record.tag=="procedural" then
                        preview=proceduralRenderer.new(world,anchor,strike,side,normal,proceduralSurface.new(g,seed))
                        stats=preview.draw(record.age)
                        log(("%s %s %.3fs, %d openings, %d fragments, %d drops"):format(
                            task.view,record.tag,record.age,stats.openings,stats.fragments or 0,stats.drops))
                    else
                        preview=renderer.new(world,anchor,strike,side,normal,fluid,record.finish)
                        stats=preview.draw(record.age)
                        log(("%s %s %.3fs, sample %.3fs, %d vertices, %d faces, %d secondary glyphs"):format(
                            task.view,record.tag,record.age,stats.sample,stats.vertices,stats.triangles,stats.drops))
                    end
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
    if valid(title) and not freeMode then
        titleSteps=titleSteps+1
        if titleSteps==1 then title:OnStart() else title:OnDecide() end
    end
end
LoopInGameThreadWithDelay(1000,function()
    if phase~="title" then return end
    local ok,errorMessage=pcall(travel)
    if not ok then phase="done";log(errorMessage) end
end)
