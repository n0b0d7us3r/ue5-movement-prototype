import unreal, json
OUT = r"D:\PROJECT\VoyagerCoverTest\Tools\gamemode_info.json"
gm = unreal.load_asset("/Game/Voyager/Blueprints/GameModes/BP_TestGameMode")
info = {"gm": str(gm)}
# Try CDO defaults via BlueprintEditorLibrary / GeneratedClass
try:
    gen = gm.generated_class
    info["generated"] = str(gen)
    cdo = unreal.get_default_object(gen)
    info["cdo"] = str(cdo)
    for prop in ("default_pawn_class", "DefaultPawnClass", "hud_class", "player_controller_class"):
        try:
            v = cdo.get_editor_property(prop)
            info[prop] = str(v)
        except Exception as e:
            info[prop] = "ERR:"+str(e)
except Exception as e:
    info["err"] = str(e)
with open(OUT,"w",encoding="utf-8") as f:
    json.dump(info,f,indent=2)
unreal.log(str(info))