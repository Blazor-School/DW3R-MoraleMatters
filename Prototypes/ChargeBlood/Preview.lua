local Preview={}
local empty={}
local origin={X=0,Y=0,Z=0}
local zeroRot={Pitch=0,Yaw=0,Roll=0}
local identity={X=0,Y=0,Z=0,W=1}
local unitScale={X=1,Y=1,Z=1}
local transform={Translation=origin,Rotation=identity,Scale3D=unitScale}

function Preview.new(world,position,forward,side,normal,generate)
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
        local parent=LoadAsset("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial")
        local finishes={
            {0.083,0.0045,0.0060,0.52},
            {0.133,0.0088,0.0096,0.53},
            {0.108,0.0079,0.0097,0.48},
            {0.128,0.0110,0.0121,0.60}
        }
        for i,color in ipairs(finishes) do
            local finish=library:CreateDynamicMaterialInstance(actor,parent,FName("None"),0)
            assert(finish:IsValid(),"Could not create preview finish")
            finish:SetVectorParameterValue(FName("Color"),{R=color[1],G=color[2],B=color[3],A=1})
            finish:SetScalarParameterValue(FName("Roughness"),color[4])
            mesh:SetMaterial(i-1,finish)
        end
        return mesh
    end)
    if not ok then actor:K2_DestroyActor(); error(component,0) end

    local function rotate(p)
        local x,y,z=p.X,p.Y,p.Z
        return {X=forward.X*x+side.X*y+normal.X*z,Y=forward.Y*x+side.Y*y+normal.Y*z,Z=forward.Z*x+side.Z*y+normal.Z*z}
    end

    local preview={}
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
