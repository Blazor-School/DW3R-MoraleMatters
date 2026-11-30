"""Validate the Charge prototype mesh at key ages without launching DW3R."""
from pathlib import Path
from lupa.lua54 import LuaRuntime

folder = Path(__file__).resolve().parent
lua = LuaRuntime()
lua.globals().root = folder.parent.parent.as_posix()
lua.execute("""
local g=dofile(root.."/Scripts/GoreGeometry.lua")
local surface=dofile(root.."/Prototypes/ChargeBlood/Surface.lua").new(g,513)
local seen={}
for _,age in ipairs({0,0.016,0.061,0.125,0.195,0.26,0.39,0.70}) do
    local parts,stats=surface(age)
    local triangles=0
    for _,part in ipairs(parts) do
        assert(#part.vertices==#part.normals)
        assert(#part.triangles%3==0)
        for _,point in ipairs(part.vertices) do assert(g.finite(point)) end
        for _,normal in ipairs(part.normals) do
            assert(g.finite(normal) and math.abs(g.dot(normal,normal)-1)<0.001)
        end
        for _,index in ipairs(part.triangles) do assert(index>=0 and index<#part.vertices) end
        triangles=triangles+#part.triangles//3
    end
    seen[age]={stats=stats,triangles=triangles,sheet=#parts[1].triangles}
    print(("%.3fs: %d triangles, %d active perforations, %d rim segments, %d filaments, %d drops"):format(
        age,triangles,stats.openings,stats.rimSegments,stats.filaments,stats.drops))
end
assert(seen[0].triangles==0 and seen[0.70].triangles==0)
assert(seen[0.061].sheet>0 and seen[0.125].stats.rimSegments>seen[0.061].stats.rimSegments)
assert(seen[0.125].stats.openings>seen[0.061].stats.openings)
assert(seen[0.26].stats.drops>seen[0.061].stats.drops and seen[0.39].sheet==0)
print("Charge prototype mesh checks passed.")
""")
