import unreal, json
gm=unreal.load_asset("/Game/Voyager/Blueprints/GameModes/BP_TestGameMode")
cdo=unreal.get_default_object(gm.generated_class())
p=cdo.get_editor_property("default_pawn_class")
m=unreal.get_default_object(p).get_editor_property("mesh").get_editor_property("skeletal_mesh")
out={"pawn":p.get_name(),"mesh":m.get_path_name() if m else None}
json.dump(out, open(r"D:\PROJECT\VoyagerCoverWork\Tools\final_verify.json","w"), indent=2)
unreal.log(str(out))