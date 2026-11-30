-- Four still exposures of one confirmed hit in one paused battlefield scene.
return function(env,done)
    local g=env.g
    local active={}
    local quantities={0,1,1.5,2,3}
    local function expose(i)
        for _,frame in ipairs(active) do frame.clear() end
        active={}
        local quantity=quantities[i]
        if quantity==nil then done();return end
        for p=1,math.ceil(quantity) do
            local a=math.rad(({0,-23,28})[p])
            local d=env.direction
            local forward=g.vector(d.X*math.cos(a)-d.Y*math.sin(a),d.Y*math.cos(a)+d.X*math.sin(a),0)
            local up=g.vector(0,0,1)
            local side=g.cross(up,forward)
            local at=g.add(env.origin,g.scale(side,({0,-9,9})[p]))
            local frame=env.renderer.new(env.world,at,forward,side,up,(p==2 and quantity==1.5) and env.half or env.full)
            local age=.110-({0,.017,.034})[p]
            frame.draw(math.floor(age*60+.5)/60)
            active[#active+1]=frame
        end
        ExecuteInGameThreadWithDelay(500,function()
            env.system:ExecuteConsoleCommand(env.player,"HighResShot 1",env.controller)
            env.log("DOSE_STILL "..quantity)
            ExecuteInGameThreadWithDelay(800,function() expose(i+1) end)
        end)
    end
    expose(1)
end
