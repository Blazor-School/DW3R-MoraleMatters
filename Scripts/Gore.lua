local Gore = {}

local function valid(object) return object and object:IsValid() end

local function requireObject(path)
    local object = StaticFindObject(path)
    assert(valid(object), "Required blood effect resource unavailable: " .. path)
    return object
end

function Gore.new(geometry, combatModule, renderer, config, log, bridge)
    local gore = {}
    local resources, stage, combat, worldAddress, managerAddress, generation
    local stopped, debugAt, lastEvidence
    local emittedKinds = {}

    local function native(operation, argument)
        if operation == 2 then return bridge(24,argument) end
    end

    function gore.clear()
        if not stage then return end
        local previous = stage
        stage,combat = nil,nil
        bridge(23,0)
        previous.clear()
        if config.DebugMode then log("Battlefield blood cleared.") end
    end

    local function protect(action)
        if stopped then return end
        local ok, failure = pcall(action)
        if not ok then
            stopped = true
            local cleaned, cleanupFailure = pcall(gore.clear)
            log("Battlefield blood disabled: " .. tostring(failure))
            if not cleaned then log("Battlefield blood cleanup failed: " .. tostring(cleanupFailure)) end
        end
    end

    function gore.observe(player, manager, battleGeneration)
        protect(function()
            if not valid(player) or not valid(manager) then gore.clear(); return end
            local world = player:GetWorld()
            if not valid(world) then gore.clear(); return end
            if stage and valid(stage.actor) and world:GetAddress() == worldAddress and manager:GetAddress() == managerAddress and battleGeneration == generation then
                combat.refreshPlayers()
                return
            end
            gore.clear()
            if not resources then
                resources = renderer.resources()
                resources.game = requireObject("/Script/Engine.Default__GameplayStatics")
                resources.human = requireObject("/Script/Refine.AppCharacterHuman")
                resources.officer = requireObject("/Script/Refine.AppCharacterBushouBase")
                resources.player = requireObject("/Script/Refine.AppCharacterPlayer")
                resources.chest = FName("SK_Spine02")
            end
            stage = renderer.new(resources,geometry,world,config,log)
            combat = combatModule.new(geometry,resources,manager,config,native)
            combat.refreshPlayers()
            worldAddress,managerAddress,generation = world:GetAddress(),manager:GetAddress(),battleGeneration
            debugAt,lastEvidence,emittedKinds = 0,0,{}
            bridge(23,1)
            if config.DebugMode then log("Battlefield blood ready.") end
        end)
    end

    function gore.update()
        if not stage then return end
        protect(function()
            if not valid(stage.actor) then gore.clear(); return end
            local now = resources.game:GetTimeSeconds(stage.actor)
            if not stage.update(now) then return end
            combat.sampleCameras(now)
            local hits = combat.collect(now)
            local emitted = 0
            for _, hit in ipairs(hits) do
                if emitted >= 3 then break end
                if combat.contact(hit,now) and stage.emit(hit,now) then
                    emitted = emitted+1
                    emittedKinds[hit.kind] = (emittedKinds[hit.kind] or 0)+1
                    if config.DebugMode and (lastEvidence == 0 or now-lastEvidence >= 0.22) and emittedKinds[hit.kind] <= 12 then
                        lastEvidence = now
                        log(string.format("Battlefield blood impact id=%d type=%s flags=%X HP lost=%.2f contact=%s age=%dms distance=%.1fm",hit.id,hit.kind,hit.flags,hit.damage,hit.contact,hit.age,hit.distance/100))
                    end
                end
            end
            if config.DebugMode and now >= debugAt then
                debugAt = now+4
                local calls,zero,noLoss,confirmed,overflow = bridge(25)
                local counts = stage.stats
                log(string.format("Battlefield blood frame=%d candidates=%d zero=%d unchangedHP=%d confirmed=%d queueOverflow=%d sprays=%d streams=%d drops=%d ground=%d wall=%d pools=%d budgetDenied=%d normal=%d charge=%d musou=%d projectile=%d mounted=%d elemental=%d",
                    resources.system:GetFrameCount(),calls,zero,noLoss,confirmed,overflow,counts.sprays,counts.streams,counts.drops,counts.ground,counts.wall,counts.pools,counts.denied,
                    emittedKinds.normal or 0,emittedKinds.charge or 0,emittedKinds.musou or 0,emittedKinds.projectile or 0,emittedKinds.mounted or 0,emittedKinds.elemental or 0))
            end
        end)
    end

    return gore
end

return Gore
