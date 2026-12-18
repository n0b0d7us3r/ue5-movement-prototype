# -*- coding: utf-8 -*-
import unreal, json, traceback
OUT=r"D:\PROJECT\VoyagerCoverWork\Tools\ai_probe.json"
R={"apis":{},"errors":[]}
def has(name):
    R["apis"][name]=hasattr(unreal,name)
for n in ["BlueprintFactory","BlueprintEditorLibrary","AIController","Character","SkeletalMesh","EditorLevelLibrary","EditorActorSubsystem","AssetToolsHelpers","BehaviorTreeFactory","BlackboardDataFactory","AnimBlueprintFactory","DataAssetFactory","AIBlueprintHelperLibrary","NavigationSystemV1","EditorAssetLibrary","WidgetBlueprintEditorSubsystem"]:
    has(n)
# BlueprintEditorLibrary node methods
if hasattr(unreal,"BlueprintEditorLibrary"):
    R["bel"]=[x for x in dir(unreal.BlueprintEditorLibrary) if any(k in x.lower() for k in ("node","graph","pin","connect","create","add","event"))]
# EditorActorSubsystem methods
if hasattr(unreal,"EditorActorSubsystem"):
    R["eas"]=[x for x in dir(unreal.EditorActorSubsystem) if any(k in x.lower() for k in ("spawn","place","actor","select"))][:40]
# Check mesh exists
mesh=unreal.load_asset("/Game/Voyager/Demo/Meshes/UE4_Mannequin/SK_MannequinCover")
R["mesh"]=str(mesh)
# AnimBP for mannequin if any simple idle/run
ar=unreal.AssetRegistryHelpers.get_asset_registry()
anims=[]
for a in ar.get_assets_by_path("/Game/Voyager/Demo", recursive=True):
    n=str(a.asset_name)
    if "AnimBP" in n and ("Soldier" in n or "Mannequin" in n or "ThirdPerson" in n):
        anims.append(str(a.package_name))
R["animbps"]=anims[:20]
# Player starts / existing pawns in LevelCover
try:
    unreal.EditorLoadingAndSavingUtils.load_map("/Game/Voyager/Demo/Levels/LevelCover")
    eas=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    actors=eas.get_all_level_actors()
    starts=[]
    for a in actors:
        cn=a.get_class().get_name()
        if "PlayerStart" in cn or "Player" in a.get_actor_label():
            starts.append({"label":a.get_actor_label(),"class":cn,"loc":str(a.get_actor_location())})
    R["player_starts"]=starts[:10]
    R["actor_count"]=len(actors)
except Exception as e:
    R["errors"].append(traceback.format_exc())
json.dump(R, open(OUT,"w",encoding="utf-8"), indent=2)
unreal.log("WROTE "+OUT)