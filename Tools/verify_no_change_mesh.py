import unreal, json
OUT=r"D:\PROJECT\VoyagerCoverWork\Tools\verify_no_change_mesh.json"
out={"imc":{}, "pawn":None}
for p in ["/Game/Voyager/Inputs/IMC_Default","/Game/Voyager/Inputs/IMC_Cover"]:
    imc=unreal.load_asset(p)
    maps=list(imc.get_editor_property("default_key_mappings").get_editor_property("mappings"))
    out["imc"][p]=[{"a":m.get_editor_property("action").get_name(),"k":str(m.get_editor_property("key").get_editor_property("key_name"))} for m in maps if m.get_editor_property("action") and "ChangeMesh" in m.get_editor_property("action").get_name()]
gm=unreal.load_asset("/Game/Voyager/Blueprints/GameModes/BP_TestGameMode")
out["pawn"]=unreal.get_default_object(gm.generated_class()).get_editor_property("default_pawn_class").get_name()
# list all key names still on IMC_Default for doc
out["IMC_Default_keys"]=[(m.get_editor_property("action").get_name(), str(m.get_editor_property("key").get_editor_property("key_name"))) for m in list(unreal.load_asset("/Game/Voyager/Inputs/IMC_Default").get_editor_property("default_key_mappings").get_editor_property("mappings")) if m.get_editor_property("action")]
json.dump(out, open(OUT,"w",encoding="utf-8"), indent=2)
unreal.log("VERIFY "+str(out["imc"])+" pawn="+out["pawn"])