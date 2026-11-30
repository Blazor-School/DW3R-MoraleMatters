local Preview={}
local empty={}
local origin={X=0,Y=0,Z=0}
local zeroRot={Pitch=0,Yaw=0,Roll=0}
local identity={X=0,Y=0,Z=0,W=1}
local unitScale={X=1,Y=1,Z=1}
local transform={Translation=origin,Rotation=identity,Scale3D=unitScale}

function Preview.new(world,position,forward,side,normal,generate,finishName)
    local actorClass=StaticFindObject("/Script/Engine.Actor")
    local rootClass=StaticFindObject("/Script/Engine.SceneComponent")
    local meshClass=StaticFindObject("/Script/ProceduralMeshComponent.ProceduralMeshComponent")
    local library=StaticFindObject("/Script/Engine.Default__KismetMaterialLibrary")
    local actor=world:SpawnActor(actorClass,position,zeroRot)
    assert(actor and actor:IsValid(),"Charge preview could not create its scene actor")

    local ok,component=pcall(function()
        assert(actor:AddComponentByClass(rootClass,false,transform,false):IsValid(),"Missing preview root")
        local mesh=actor:AddComponentByClass(meshClass,false,transform,false)
        assert(mesh:IsValid(),"Missing procedural mesh component")
        mesh:K2_SetWorldTransform({Translation=position,Rotation=identity,Scale3D=unitScale},false,{},true)
        mesh:SetCollisionEnabled(0)
        mesh:SetCastShadow(false)
        local asset="/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"
        if finishName then
            local name=finishName=="transmission" and "MI_Transmission_DS" or "MI_Default_Blend"
            asset="/InterchangeAssets/gltf/MaterialInstances/"..name.."."..name
        end
        local parent=LoadAsset(asset)
        assert(parent and parent:IsValid(),"Material failed to load "..asset)
        local finish=library:CreateDynamicMaterialInstance(actor,parent,FName("None"),0)
        assert(finish:IsValid(),"Could not instance "..asset)
        if finishName then
            finish:SetVectorParameterValue(FName("BaseColorFactor"),{R=.19,G=.006,B=.011,A=.78})
            for name,value in pairs({RoughnessFactor=.32,MetallicFactor=0,SpecularFactor=.34,IOR=1.35,TransmissionFactor=.55}) do
                finish:SetScalarParameterValue(FName(name),value)
            end
            print("[ChargeParticleStudy] material "..finish:GetFullName().." parent "..parent:GetFullName().."\n")
        else
            finish:SetVectorParameterValue(FName("Color"),{R=.083,G=.0045,B=.006,A=1})
            finish:SetScalarParameterValue(FName("Roughness"),.52)
        end
        mesh:SetMaterial(0,finish)
        return mesh
    end)
    if not ok then actor:K2_DestroyActor(); error(component,0) end

    local function rotate(p)
        local x,y,z=p.X,p.Y,p.Z
        return {X=forward.X*x+side.X*y+normal.X*z,Y=forward.Y*x+side.Y*y+normal.Y*z,Z=forward.Z*x+side.Z*y+normal.Z*z}
    end

    local preview={}
    function preview.visible(shown)
        actor:SetActorHiddenInGame(not shown)
    end

    function preview.place(location,rotation)
        actor:K2_SetActorLocationAndRotation(location,rotation,false,{},true)
    end

    function preview.draw(age)
        assert(actor:IsValid(),"Lost Charge preview actor")
        local sections,stats=generate(age)
        for i,data in ipairs(sections) do
            if #data.triangles>0 then
                for index,point in ipairs(data.vertices) do data.vertices[index]=rotate(point) end
                for index,normalVector in ipairs(data.normals) do data.normals[index]=rotate(normalVector) end
                component:CreateMeshSection_LinearColor(i-1,data.vertices,data.triangles,data.normals,
                    empty,empty,empty,empty,empty,empty,false,false)
            else
                component:ClearMeshSection(i-1)
            end
        end
        return stats
    end

    function preview.clear()
        if actor:IsValid() then actor:K2_DestroyActor() end
    end

    return preview
end

return Preview
