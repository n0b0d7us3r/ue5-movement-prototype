# -*- coding: utf-8 -*-
import unreal, json, traceback
OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\probe_single_node_anim.json"
R = {"steps": [], "errors": [], "mc_props": [], "modes": []}
BEL = unreal.BlueprintEditorLibrary
char_bp = unreal.load_asset("/Game/Voyager/Blueprints/Characters/BP_GiantPursuer")
cdo = unreal.get_default_object(char_bp.generated_class())
mc = cdo.get_editor_property("mesh")

# List interesting mesh props
for p in sorted(dir(mc)):
    if any(k in p.lower() for k in ("anim", "play", "sequence", "mode", "override", "skeletal")):
        R["mc_props"].append(p)

# AnimationMode enum
try:
    R["modes"] = [str(x) for x in unreal.AnimationMode]
except Exception as e:
    R["errors"].append(str(e))

# Current mode
try:
    R["animation_mode"] = str(mc.get_editor_property("animation_mode"))
except Exception as e:
    R["errors"].append("mode:"+str(e))
try:
    R["anim_class"] = str(mc.get_editor_property("anim_class"))
except Exception as e:
    R["errors"].append(str(e))

# AnimationData
for prop in ("animation_data", "AnimationData", "override_animation_data", "anim_to_play"):
    try:
        R[prop] = str(mc.get_editor_property(prop))
    except Exception as e:
        R[prop] = "ERR:"+str(e)

# AnimBlueprintDslToolset
if hasattr(unreal, "AnimBlueprintDslToolset"):
    R["dsl_methods"] = [m for m in dir(unreal.AnimBlueprintDslToolset) if not m.startswith("_")]

# Try construct AnimGraphNode and add to graph
abp = unreal.load_asset("/Game/Voyager/Demo/Animations/Soldier/ThirdPerson/AnimBP_PursuerUnarmed")
anim_graph = BEL.find_graph(abp, "AnimGraph")
try:
    # spawn node object
    bs_node = unreal.AnimGraphNode_BlendSpacePlayer()
    R["bs_node"] = str(bs_node)
except Exception as e:
    R["errors"].append("construct bs: "+traceback.format_exc())

# Schema
try:
    schema = anim_graph.get_editor_property("schema")
    R["schema"] = str(schema)
    R["schema_methods"] = [m for m in dir(schema) if "node" in m.lower() or "create" in m.lower() or "add" in m.lower()][:40]
except Exception as e:
    R["errors"].append("schema: "+str(e))

# EdGraph methods
R["graph_methods"] = [m for m in dir(anim_graph) if not m.startswith("_") and any(k in m.lower() for k in ("node","add","create","schema"))]

json.dump(R, open(OUT,"w",encoding="utf-8"), indent=2)
print("WROTE", OUT)