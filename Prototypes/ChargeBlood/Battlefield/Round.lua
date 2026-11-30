return function(directory,player,g,renderer,full)
    local cfg=dofile(directory.."RoundData.lua")
    local log=function(s) print("[Battlefield] "..s.."\n") end
    local game=StaticFindObject("/Script/Engine.Default__GameplayStatics")
    local system=StaticFindObject("/Script/Engine.Default__KismetSystemLibrary")
    local mathApi=StaticFindObject("/Script/Engine.Default__KismetMathLibrary")
    local manager=FindFirstOf("CharacterManager")
    local controller=game:GetPlayerController(player,0)
    local oldView=controller:GetViewTarget()
    local world=player:GetWorld()
    local root=directory:match("^(.-)[/\\]ue4ss[/\\]")
    local api=assert(package.loadlib(root.."/MoraleMatters.asi","MoraleMatters_Query"))
    local combat=dofile(directory.."GoreCombat.lua")
    local human=StaticFindObject("/Script/Refine.AppCharacterHuman")
    local observer=combat.new(g,{game=game,math=mathApi,chest=FName("SK_Spine02")},manager,{},nil)
    local half=dofile(directory.."Frame.lua").new(cfg.half,.90)
    local tracks=dofile(directory.."Tracks.lua")
    local makeLanding=dofile(directory.."Landing.lua")
    local function createLanding(useDecal) return makeLanding(directory,world,g,renderer,system,tracks,useDecal) end
    local landing=createLanding()
    local v,add,sub,mul,dot=g.vector,g.add,g.sub,g.scale,g.dot
    local x,y,z=v(1,0,0),v(0,1,0),v(0,0,1)
    local pulses={{kind="full",angle=0,delay=0,offset=0}}
    if cfg.quantity>1 then pulses[2]={kind=cfg.quantity==1.5 and "half" or "full",angle=-23,delay=.017,offset=-9} end
    if cfg.quantity==3 then pulses[3]={kind="full",angle=28,delay=.034,offset=9} end
    local phase,elapsed="load",0
    local banks,playing={},{}
    local camera,focus,started,armed,firstDirection,firstSeed,firstOrigin,firstContact
    local sequence=FindFirstOf("SequenceManager")
    local function keepCamera()
        if sequence and sequence:IsValid() and sequence:IsPlaying() then
            local playingSequence=sequence.m_player
            if playingSequence and playingSequence:IsValid() then playingSequence:SetDisableCameraCuts(true) end
        end
        local current=controller:GetViewTarget()
        if current and current:IsValid() and current:GetAddress()~=camera:GetAddress() then
            controller:SetViewTargetWithBlend(camera,0,0,0,false)
        end
    end
    local hits,skipped,lastReport=0,0,-1
    local function cleanup(s)
        phase="done";api(23,0)
        game:SetGamePaused(player,false)
        if camera then controller:SetViewTargetWithBlend(oldView,0,0,0,false);camera:K2_DestroyActor() end
        for _,bank in ipairs(banks) do for _,seq in ipairs(bank) do for _,f in pairs(seq) do f.clear() end end end
        landing.clear();log(s)
    end
    local function protect(fn)
        local ok,e=pcall(fn)
        if not ok then cleanup("FAILED "..tostring(e)) end
    end
    local function view(at)
        focus=at
        local eye=add(at,v(-600,-880,480))
        local aim=add(at,v(0,0,-8))
        local clear={R=0,G=0,B=0,A=0}
        for i=0,7 do
            local angle=math.rad(-124+i*45)
            eye=add(at,v(810*math.cos(angle),810*math.sin(angle),420))
            if not system:LineTraceSingleForObjects(player,aim,eye,{0},true,{},0,{},true,clear,clear,0) then break end
        end
        local rotation=mathApi:FindLookAtRotation(eye,aim)
        camera=world:SpawnActor(StaticFindObject("/Script/Engine.CameraActor"),eye,{Pitch=0,Yaw=0,Roll=0})
        camera:K2_SetActorLocationAndRotation(eye,rotation,false,{},true)
        controller:SetViewTargetWithBlend(camera,0,0,0,false)
        local ground={}
        local found=system:LineTraceSingleForObjects(player,add(at,v(0,0,100)),sub(at,v(0,0,700)),{0},true,{},0,ground,true,clear,clear,0)
        log(("CAMERA eye %.1f %.1f %.1f pitch %.1f yaw %.1f ground=%s"):format(eye.X,eye.Y,eye.Z,rotation.Pitch,rotation.Yaw,tostring(found)))
        started=game:GetTimeSeconds(player)
        phase="record"
        log(("START %s %.4f focus %.2f %.2f %.2f"):format(cfg.name,started,at.X,at.Y,at.Z))
    end
    local function arm()
        game:SetGamePaused(player,false)
        phase="seek";armed=game:GetTimeSeconds(player);api(23,1)
        local at
        local f=io.open(cfg.anchor..".arena","r")
        if f then at=v(f:read("*n"),f:read("*n"),f:read("*n"));f:close() end
        if not at then
            local here=player:K2_GetActorLocation()
            local best=math.huge

            local list=manager.m_arpSortedUnitizedEnemyList
            for i=1,#list do
                local enemy=list[i]
                if enemy:IsValid() and enemy:IsA(human) and not enemy:IsDead() and enemy:GetSide()~=player:GetSide() then
                    local pos=enemy:K2_GetActorLocation();local d=sub(pos,here)
                    if dot(d,d)<best then best=dot(d,d);at=pos end
                end
            end
        end
        if at then
            local horse=player:GetRidedHorse()
            local subject=player:IsRiding() and horse and horse:IsValid() and horse or player
            subject:K2_TeleportTo(add(at,v(-280,-180,35)),{Pitch=0,Yaw=32,Roll=0})
            if f then view(at) end
        end
        log("ARMED")
    end
    local function load(k)
        -- Two complete sets allow independent camera-visible simultaneous hits.
        local n=#pulses
        if cfg.quantity==0 or k>=2*n*25 then
            log("CAPTURE "..cfg.name)
            ExecuteInGameThreadWithDelay(2600,function() protect(arm) end)
            return
        end
        local slot=math.floor(k/(25*n))+1
        local p=math.floor(k/25)%n+1
        local i=k%25
        banks[slot]=banks[slot] or {};banks[slot][p]=banks[slot][p] or {}
        local frame=renderer.new(world,v(0,0,0),x,y,z,pulses[p].kind=="half" and half or full)
        frame.visible(false);frame.draw(i/60);banks[slot][p][i]=frame
        collectgarbage("collect")
        ExecuteInGameThreadWithDelay(5,function() protect(function() load(k+1) end) end)
    end
    local witnesses={}
    local function burst(event,now,id,dead)
        hits=hits+1
        local slot
        for i=1,#banks do if not playing[i] then slot=i;break end end
        if cfg.quantity>0 and not slot then skipped=skipped+1 end
        local run={start=now,visible={}}
        if slot then playing[slot]=run end
        if slot and not firstDirection then
            firstDirection=g.unit(v(event.direction.X,event.direction.Y,0),x)
            firstSeed=id+97
            firstOrigin=v(event.origin.X,event.origin.Y,event.origin.Z)
            firstContact=now
        end
        for p,pulse in ipairs(pulses) do
            local a=math.rad(pulse.angle)
            local d=g.unit(v(event.direction.X,event.direction.Y,0),x)
            local dir=v(d.X*math.cos(a)-d.Y*math.sin(a),d.Y*math.cos(a)+d.X*math.sin(a),0)
            local side=g.cross(z,dir)
            local at=add(event.origin,mul(side,pulse.offset))
            if slot then
                local rot=mathApi:MakeRotFromXZ(dir,z)
                for _,frame in pairs(banks[slot][p]) do frame.place(at,rot) end
            end
            if cfg.stains and slot then landing.schedule(pulse.kind,at,dir,side,z,now+pulse.delay,id+p*97,cfg.life,id) end
        end
        if dead and cfg.stains then witnesses[#witnesses+1]={actor=event.victim,id=id,at=now} end
        log(("HIT %.4f id=%d dead=%s slot=%s"):format(now-started,id,tostring(dead),tostring(slot)))
    end
    local function tick()
        local now=game:GetTimeSeconds(player)
        if phase=="record" then
            keepCamera()
            elapsed=now-started
            for slot,run in pairs(playing) do
                local ended=true
                for p,pulse in ipairs(pulses) do
                    local age=now-run.start-pulse.delay
                    local sample=age>=0 and age<=.4 and math.floor(age*60+.5) or nil
                    local prev=run.visible[p]
                    if prev~=sample then
                        if prev then banks[slot][p][prev].visible(false) end
                        if sample then banks[slot][p][sample].visible(true) end
                        run.visible[p]=sample
                    end
                    if age<=.4 then ended=false end
                end
                if ended then playing[slot]=nil end
            end
            landing.tick(now)
            local count,total=landing.stats()
            if math.floor(elapsed)>lastReport then
                lastReport=math.floor(elapsed)
                if lastReport==0 or lastReport==10 or lastReport==30 or lastReport==60 then system:ExecuteConsoleCommand(player,"Shot",controller) end
                log(("TIME %.4f hits=%d displayedMiss=%d stains=%d deposited=%d"):format(elapsed,hits,skipped,count,total))
            end
            for i=#witnesses,1,-1 do
                local w=witnesses[i]
                if not w.actor:IsValid() or w.actor:IsActorBeingDestroyed() or w.actor.bHidden then
                    log(("VICTIM_GONE id=%d after=%.2f marksInWorld=%d sameHit=%d"):format(w.id,now-w.at,count,landing.fromHit(w.id)))
                    table.remove(witnesses,i)
                end
            end
            if elapsed>=60.35 or (cfg.name=="Survey" and firstContact and now-firstContact>=.11) then
                log("LIVE_END "..cfg.name)
                if (cfg.name=="D" or cfg.name=="DFixed") and count>0 then
                    phase="comparison"
                    game:SetGamePaused(player,true)
                    for _,mark in ipairs(landing.marks) do
                        local screen={}
                        if mark.at and controller:ProjectWorldLocationToScreen(mark.at,screen,false) then
                            log(("MARK_SCREEN id=%d x=%.1f y=%.1f"):format(mark.eventId,screen.X,screen.Y))
                        end
                    end
                    ExecuteInGameThreadWithDelay(450,function()
                        system:ExecuteConsoleCommand(player,"Shot",controller)
                        ExecuteInGameThreadWithDelay(450,function()
                            landing.visible(false)
                            ExecuteInGameThreadWithDelay(450,function()
                                system:ExecuteConsoleCommand(player,"Shot",controller)
                                ExecuteInGameThreadWithDelay(450,function()
                                    log("PAIRED frozen stains shown then hidden")
                                    local lifetimes={0,10,30,65}
                                    local function exposure(i)
                                        local duration=lifetimes[i]
                                        if duration==nil then cleanup("END "..cfg.name);return end
                                        local shown=0
                                        for _,mark in ipairs(landing.marks) do
                                            local show=duration>0 and now<mark.expiry-mark.life+duration
                                            mark.mesh.visible(show)
                                            if show then shown=shown+1 end
                                        end
                                        ExecuteInGameThreadWithDelay(450,function()
                                            system:ExecuteConsoleCommand(player,"HighResShot 1",controller)
                                            log(("LIFETIME_STILL %d active=%d"):format(duration,shown))
                                            ExecuteInGameThreadWithDelay(700,function() exposure(i+1) end)
                                        end)
                                    end
                                    exposure(1)
                                end)
                            end)
                        end)
                    end)
                elseif cfg.name=="Survey" and firstDirection then
                    phase="comparison"
                    game:SetGamePaused(player,true)
                    for slot,run in pairs(playing) do
                        for p,sample in pairs(run.visible) do banks[slot][p][sample].visible(false) end
                    end
                    local surface={g=g,landing=landing,create=createLanding,track=tracks.full,keepCamera=keepCamera,
                        direction=firstDirection,seed=firstSeed,controller=controller,player=player,
                        camera=camera,game=game,system=system,mathApi=mathApi,log=log,world=world,
                        renderer=renderer,origin=firstOrigin,full=full,half=half}
                    dofile(directory.."Dose.lua")(surface,function()
                        dofile(directory.."Surface.lua")(surface,function() cleanup("END "..cfg.name) end)
                    end)
                else cleanup("END "..cfg.name) end
                return
            end
        elseif now-armed>60 then cleanup("FAILED no native combat to establish camera");return end
        local list=manager.m_arpCharacterList
        for i=1,64 do
            local vi,ai,va,aa,flags,id,age,before,after,sx,sy,sz,px,py,pz=api(24,manager:GetAddress())
            if not vi then break end
            local victim,attacker=list[vi],list[ai]
            if victim:IsValid() and attacker:IsValid() and victim:GetAddress()==va and attacker:GetAddress()==aa and victim:IsA(human) and attacker:IsA(human) and before>after and age<95 then
                local e={kind=combat.kind(flags),victim=victim,attackerAddress=aa,source=v(sx,sy,sz),target=v(px,py,pz)}
                if (e.kind=="normal" or e.kind=="charge") and observer.contact(e,now) then
                    if not focus and e.kind=="charge" and now-armed>6 then
                        local f=assert(io.open(cfg.anchor..".arena","w"));f:write(("%.4f %.4f %.4f"):format(e.origin.X,e.origin.Y,e.origin.Z));f:close();view(e.origin)
                    end
                    if focus and e.kind=="charge" then
                        local d=sub(e.origin,focus)
                        log(("CHARGE id=%d range=%.0f at %.0f %.0f %.0f"):format(id,math.sqrt(dot(d,d)),e.origin.X,e.origin.Y,e.origin.Z))
                        if dot(d,d)<1050^2 then burst(e,now-age*.001,id,after<=0) end
                    end
                end
            end
        end
    end
    game:SetGamePaused(player,true);log("PREPARE "..cfg.name)
    protect(function() load(0) end)
    LoopInGameThreadWithDelay(5,function() if phase=="seek" or phase=="record" then protect(tick) end end)
end
