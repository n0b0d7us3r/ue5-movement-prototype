# -*- coding: utf-8 -*-
import unreal, json
OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\probe_animbp_api.json"
R = {"methods": [], "errors": [], "create": {}}
# AnimationBlueprintLibrary / related
for name in sorted(dir(unreal)):
    if "AnimBlueprint" in name or "AnimationBlueprint" in name or name in ("AnimGraphNode_BlendSpacePlayer", "AnimGraphNode_StateMachine"):
        R["methods"].append(name)

BEL = unreal.BlueprintEditorLibrary
for name in sorted(dir(BEL)):
    if "anim" in name.lower() or "graph" in name.lower():
        R.setdefault("bel", []).append(name)

# Try create empty AnimBP
skel = unreal.load_asset("/Game/Voyager/Demo/Meshes/UE4_Mannequin/SK_MannequinCover_Skeleton")
factory = unreal.AnimBlueprintFactory()
factory.set_editor_property("target_skeleton", skel)
factory.set_editor_property("parent_class", unreal.AnimInstance)
# preview?
try:
    factory.set_editor_property("target_skeleton", skel)
except Exception as e:
    R["errors"].append(str(e))

asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
path = "/Game/Voyager/Demo/Animations/Soldier/ThirdPerson"
name = "AnimBP_PursuerUnarmed"
# delete if exists
existing = path + "/" + name
if unreal.EditorAssetLibrary.does_asset_exist(existing):
    unreal.EditorAssetLibrary.delete_asset(existing)
    R["create"]["deleted_old"] = True

try:
    abp = asset_tools.create_asset(name, path, unreal.AnimBlueprint, factory)
    R["create"]["asset"] = str(abp)
    R["create"]["path"] = abp.get_path_name() if abp else None
    if abp:
        # list graphs
        try:
            R["create"]["graph_names"] = [str(x) for x in BEL.list_graph_names(abp)]
        except Exception as e:
            R["errors"].append("graphs: %s" % e)
        try:
            R["create"]["graphs"] = [str(x) for x in BEL.list_graphs(abp)]
        except Exception as e:
            R["errors"].append("list_graphs: %s" % e)
        # Find anim graph
        for gname in ("AnimGraph", "EventGraph", "AnimationGraph"):
            try:
                g = BEL.find_graph(abp, gname)
                R["create"]["find_"+gname] = str(g)
            except Exception as e:
                R["create"]["find_"+gname] = str(e)
except Exception as e:
    R["errors"].append("create: %s" % e)
    import traceback
    R["errors"].append(traceback.format_exc())

json.dump(R, open(OUT,"w",encoding="utf-8"), indent=2)
print("WROTE", OUT)