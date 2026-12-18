import unreal, json
OUT=r"D:\PROJECT\VoyagerCoverWork\Tools\pursuer_final.json"
R={}
bp=unreal.load_asset("/Game/Voyager/Blueprints/Characters/BP_GiantPursuer")
unreal.BlueprintEditorLibrary.compile_blueprint(bp)
cdo=unreal.get_default_object(bp.generated_class())
mc=cdo.get_editor_property("mesh")
R["pawn_class"]=str(bp.generated_class().get_name())
R["ai"]=str(cdo.get_editor_property("ai_controller_class"))
R["mesh"]=mc.get_editor_property("skeletal_mesh").get_path_name()
R["mesh_scale"]=str(mc.get_editor_property("relative_scale3d"))
R["capsule_hh"]=cdo.get_editor_property("capsule_component").get_editor_property("capsule_half_height")
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Voyager/Demo/Levels/LevelCover")
eas=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
R["actors"]=[{"label":a.get_actor_label(),"class":a.get_class().get_name(),"loc":str(a.get_actor_location())}
             for a in eas.get_all_level_actors() if "GiantPursuer" in a.get_actor_label() or "GiantPursuer" in a.get_class().get_name()]
# AI asset gone?
R["ai_bp_exists"]=unreal.EditorAssetLibrary.does_asset_exist("/Game/Voyager/Blueprints/Characters/BP_GiantPursuerAI")
json.dump(R, open(OUT,"w",encoding="utf-8"), indent=2)
unreal.log("FINAL "+str(R))