-- Use the prior cooked deferred-decal material and its original texture inputs.
return function(e)
    local files=StaticFindObject("/Script/Engine.Default__KismetRenderingLibrary")
    local materials=StaticFindObject("/Script/Engine.Default__KismetMaterialLibrary")
    local parent=LoadAsset("/Game/Effect/Material/MI_EFF_HN_Burn000_Dcl.MI_EFF_HN_Burn000_Dcl")
    local color=files:ImportFileAsTexture2D(e.player,e.directory.."StainColor.png")
    local mask=files:ImportFileAsTexture2D(e.player,e.directory.."StainMask.png")
    assert(color:IsValid() and mask:IsValid())
    local finishes={}
    for _,level in ipairs({"base","bright","dark"}) do
        local mat=materials:CreateDynamicMaterialInstance(e.player,parent,FName("None"),0)
        mat:SetTextureParameterValue(FName("Albedo"),color)
        mat:SetTextureParameterValue(FName("Alpha (Dither Mask)"),mask)
        local red=({base=.35,bright=.85,dark=.15})[level]
        mat:SetVectorParameterValue(FName("Replacement color (White)"),{R=red,G=.015,B=.025,A=1})
        mat:SetScalarParameterValue(FName("Normal Strength"),0)
        mat:SetScalarParameterValue(FName("Emissive Brightness"),0)
        finishes[level]=mat
    end
    return function(p,n,dir,depth,width,level)
        local rotation=e.mathApi:MakeRotFromXZ(e.g.scale(n,-1),dir)
        local decal=e.game:SpawnDecalAtLocation(e.player,finishes[level],e.g.vector(depth,width,width*.81),p,rotation,0)
        assert(decal:IsValid());decal:SetFadeScreenSize(0)
        return {visible=function(on) decal:SetVisibility(on,false) end,clear=function()
            decal:SetVisibility(false,false);decal:K2_DestroyComponent(decal)
        end}
    end
end
