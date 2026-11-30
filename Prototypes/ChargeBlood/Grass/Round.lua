return function(directory,player,g,renderer,full)
    local function api(name) return StaticFindObject("/Script/Engine.Default__"..name) end
    local game,sys,mathApi=api("GameplayStatics"),api("KismetSystemLibrary"),api("KismetMathLibrary")
    local world=player:GetWorld()
    local pc=game:GetPlayerController(player,0)
    local v=g.vector
    local at=v(60602.93,-33730.78,725.19)
    local wide=v(60150,-34402,1145)
    local cam=world:SpawnActor(StaticFindObject("/Script/Engine.CameraActor"),wide,{Pitch=0,Yaw=0,Roll=0})
    local landing=dofile(directory.."Landing.lua")(directory,world,g,renderer,sys,dofile(directory.."Tracks.lua"))
    local function view(eye,aim)
        cam:K2_SetActorLocationAndRotation(eye,mathApi:FindLookAtRotation(eye,aim),false,{},true)
        pc:SetViewTargetWithBlend(cam,0,0,0,false)
    end
    local function log(s) print("[Grass] "..s.."\n") end
    local E={directory=directory,player=player,g=g,renderer=renderer,full=full,game=game,sys=sys,mathApi=mathApi,
        world=world,pc=pc,landing=landing,at=at,wide=wide,cam=cam,view=view,log=log}
    local horse=player:GetRidedHorse()
    local subject=player:IsRiding() and horse and horse:IsValid() and horse or player
    subject:K2_TeleportTo(g.add(at,v(-280,-180,35)),{Pitch=0,Yaw=32,Roll=0})
    view(wide,g.add(at,v(0,0,-8)))
    local last=""
    ExecuteInGameThreadWithDelay(1000,function()
        game:SetGamePaused(player,true)
        log("READY")
        LoopInGameThreadWithDelay(200,function()
            local f=io.open(directory.."GrassTask.txt","r")
            if not f then return end
            local line=f:read("*l");f:close()
            if line==last or E.busy then return end
            last=line
            local name=line:match("^(%a+)")
            if name=="Probe" or name=="Controls" or name=="Battle" then
                E.busy=true
                local ok,err=pcall(function() dofile(directory..name..".lua")(E,function() E.busy=false;log("DONE "..line) end) end)
                if not ok then E.busy=false;log("FAILED "..tostring(err)) end
            end
        end)
    end)
end
