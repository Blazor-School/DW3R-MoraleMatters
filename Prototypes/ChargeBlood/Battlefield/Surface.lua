-- Post-battle receiver inspection. Replay one confirmed Charge release on
-- fixed samples from the same arena under the game's own lighting.
return function(env,finish)
    local g=env.g
    local v,add,sub,mul=g.vector,g.add,g.sub,g.scale
    local up=v(0,0,1)
    local delay=ExecuteInGameThreadWithDelay
    local samples={}
    local footprints=env.landing
    env.keepCamera()
    for _,sample in ipairs({{"outcrop",.37,.073},{"path",.31,.224},{"grass",.49,.895}}) do
        local origin,ray={},{}
        if env.controller:DeprojectScreenPositionToWorld(sample[2]*1920,sample[3]*1080,origin,ray) then
            local at,n,hit=footprints.trace(origin,add(origin,mul(ray,20000)))
            if at then
                local name=footprints.receiver(hit)
                if name then
                    local ok,asset=pcall(function() return hit.Component:get().StaticMesh:GetFullName() end)
                    env.log(("SURVEY %s %s %s zNormal=%.3f"):format(sample[1],name,ok and asset or "",n.Z))
                    samples[#samples+1]={label=sample[1],at=at,n=n,name=name}
                end
            end
        end
    end
    local function shot() env.system:ExecuteConsoleCommand(env.player,"Shot",env.controller) end
    local function nextSample(i)
        local s=samples[i]
        if not s then finish();return end
        local dir=s.n.Z<.65 and g.unit(v(-s.n.X,-s.n.Y,0),env.direction) or env.direction
        local side=g.cross(up,dir)
        local marker=env.track[1][14]
        local offset=add(mul(dir,marker[1]),add(mul(side,marker[2]),mul(up,marker[3])))
        local from=sub(s.at,offset)
        local eye=add(s.at,add(mul(s.n,125),add(mul(dir,-100),mul(up,75))))
        env.game:SetGamePaused(env.player,false)
        env.camera:K2_SetActorLocationAndRotation(eye,env.mathApi:FindLookAtRotation(eye,s.at),false,{},true)
        env.controller:SetViewTargetWithBlend(env.camera,0,0,0,false)
        delay(600,function()
            env.game:SetGamePaused(env.player,true)
            env.keepCamera()
            shot()
            delay(500,function()
                local replay=env.create()
                replay.schedule("full",from,dir,side,up,0,env.seed,65,env.seed,s.name)
                replay.tick(2)
                local count=replay.stats()
                env.log(("SURFACE %s clusters=%d receiver=%s"):format(s.label,count,s.name))
                delay(600,function()
                    shot()
                    delay(500,function()
                        replay.clear()
                        local projected
                        local ok,reason=pcall(function()
                            projected=env.create(true)
                            projected.schedule("full",from,dir,side,up,0,env.seed,65,env.seed,s.name)
                            projected.tick(2)
                        end)
                        if not ok then
                            env.log("DECAL_ERROR "..s.label.." "..tostring(reason))
                            if projected then projected.clear() end
                            nextSample(i+1)
                            return
                        end
                        delay(600,function()
                            shot()
                            env.log(("DECAL %s clusters=%d"):format(s.label,projected.stats()))
                            delay(500,function() projected.clear();nextSample(i+1) end)
                        end)
                    end)
                end)
            end)
        end)
    end
    nextSample(1)
end
