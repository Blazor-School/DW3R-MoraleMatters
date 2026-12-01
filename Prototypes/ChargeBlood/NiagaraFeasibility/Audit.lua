return function(root,log)
    local file=assert(io.open(root.."/systems.txt","r"))
    local paths={}
    for path in file:lines() do paths[#paths+1]=path end
    file:close()
    local asset=LoadAsset("/NiagaraFluids/NDC_Grid3D_Gas.NDC_Grid3D_Gas")
    log("packaged Fluids asset "..asset:GetFullName())
    local out=assert(io.open(root.."/emitter-audit.tsv","w"))
    out:write("system\temitter\tSimTarget\tGPUComputeScript\tstages\trenderers\n")
    local index,failures,finished=0,0,false
    local function names(array)
        local n={}
        array:ForEach(function(_,item)
            local value=item:get()
            if value and value:IsValid() then n[#n+1]=value:GetFullName() end
        end)
        return table.concat(n,"|")
    end
    local function system(path)
        local obj=LoadAsset(path)
        if not obj or not obj:IsValid() then error("load failed") end
        obj.EmitterHandles:ForEach(function(_,param)
            local h=param:get();local emitter=h.VersionedInstance.Emitter
            if emitter and emitter:IsValid() then
                emitter.VersionData:ForEach(function(_,p)
                    local data=p:get()
                    local shader=data.GPUComputeScript
                    out:write(path.."\t"..h.Name:ToString().."\t"..tostring(data.SimTarget).."\t"..(shader and shader:IsValid() and shader:GetFullName() or "").."\t"..names(data.SimulationStages).."\t"..names(data.RendererProperties).."\n")
                end)
            else out:write(path.."\tstateless-or-empty\t\t\t\t\n") end
        end)
    end
    LoopInGameThreadWithDelay(150,function()
        if finished then return true end
        for j=1,6 do
            index=index+1
            if not paths[index] then finished=true;out:close();log("AUDIT_DONE systems="..#paths.." errors="..failures);return true end
            local ok,err=pcall(system,paths[index])
            if not ok then failures=failures+1;if failures<=4 then log("audit error "..tostring(err)) end end
            if failures==6 and index==6 then finished=true;out:close();log("AUDIT_HALTED");return true end
        end
        out:flush()
    end)
end
