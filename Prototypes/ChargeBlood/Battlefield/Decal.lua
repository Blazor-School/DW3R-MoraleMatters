-- Receiver-only comparison of the game's cooked deferred decal permutation.
return function(directory,owner,g)
    local game=StaticFindObject("/Script/Engine.Default__GameplayStatics")
    local mathApi=StaticFindObject("/Script/Engine.Default__KismetMathLibrary")
    local files=StaticFindObject("/Script/Engine.Default__KismetRenderingLibrary")
    local materials=StaticFindObject("/Script/Engine.Default__KismetMaterialLibrary")
    local parent=LoadAsset("/Game/Effect/Material/MI_EFF_HN_Burn000_Dcl.MI_EFF_HN_Burn000_Dcl")
    assert(parent and parent:IsValid(),"Missing cooked effect decal")
    local finish=materials:CreateDynamicMaterialInstance(owner,parent,FName("None"),0)
    local color=files:ImportFileAsTexture2D(owner,directory.."StainColor.png")
    local mask=files:ImportFileAsTexture2D(owner,directory.."StainMask.png")
    assert(color and color:IsValid() and mask and mask:IsValid(),"Missing decal texture inputs")
    finish:SetTextureParameterValue(FName("Albedo"),color)
    finish:SetTextureParameterValue(FName("Alpha (Dither Mask)"),mask)
    finish:SetVectorParameterValue(FName("Replacement color (White)"),{R=.35,G=.015,B=.025,A=1})
    finish:SetScalarParameterValue(FName("Normal Strength"),0)
    finish:SetScalarParameterValue(FName("Emissive Brightness"),0)
    return function(hit)
        local size=.28+(hit.seed%17)/15
        local rot=mathApi:MakeRotFromXZ(g.scale(hit.n,-1),hit.dir)
        local component=game:SpawnDecalAtLocation(owner,finish,g.vector(24,26*size,21*size),hit.at,rot,0)
        assert(component and component:IsValid(),"Could not project decal")
        component:SetFadeScreenSize(0)
        return {visible=function(shown) component:SetVisibility(shown,false) end,
            clear=function() if component:IsValid() then component:K2_DestroyComponent(component) end end}
    end
end
