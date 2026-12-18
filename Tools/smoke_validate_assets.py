# -*- coding: utf-8 -*-
import unreal
import json
import traceback

OUT = r"D:\PROJECT\VoyagerCoverTest\Tools\smoke_result.json"

def log(m):
    print(m)
    unreal.log(m)

result = {"ok": False, "checks": {}, "errors": []}
try:
    assets = [
        "/Game/Voyager/Inputs/IMC_Default",
        "/Game/Voyager/Inputs/IMC_Cover",
        "/Game/Voyager/Inputs/DigitalBoolInputActions/IA_Cover",
        "/Game/Voyager/Inputs/DigitalBoolInputActions/IA_LeaveCover",
        "/Game/Voyager/Inputs/DigitalBoolInputActions/IA_AimCover",
        "/Game/Voyager/Blueprints/Characters/ChildActors/BP_MainCharCover_UE5M",
        "/Game/Voyager/Blueprints/GameModes/BP_TestGameMode",
        "/Game/Voyager/Demo/Levels/LevelCover",
        "/Game/Voyager/Blueprints/BP_CoverSystem",
        "/Game/Voyager/Blueprints/BP_CoverPlane",
    ]
    for p in assets:
        a = unreal.load_asset(p)
        result["checks"][p] = bool(a)
        log("ASSET %s -> %s" % (p, bool(a)))
        if not a:
            result["errors"].append("missing:" + p)

    # Dump cover key again briefly
    imc = unreal.load_asset("/Game/Voyager/Inputs/IMC_Default")
    dkm = imc.get_editor_property("default_key_mappings")
    cover_keys = []
    for m in dkm.get_editor_property("mappings"):
        act = m.get_editor_property("action")
        if act and act.get_name() == "IA_Cover":
            cover_keys.append(str(m.get_editor_property("key").get_editor_property("key_name")))
    result["IA_Cover_keys"] = cover_keys
    log("IA_Cover keys: %s" % cover_keys)

    # Confirm no CoverPursuit modules in this project
    try:
        mods = unreal.SystemLibrary.get_game_name()
        result["game_name"] = str(mods)
    except Exception as e:
        result["game_name_err"] = str(e)

    result["ok"] = all(result["checks"].values()) and ("SpaceBar" in cover_keys)
    log("SMOKE_OK=%s" % result["ok"])
except Exception:
    result["errors"].append(traceback.format_exc())
    log(traceback.format_exc())

with open(OUT, "w", encoding="utf-8") as f:
    json.dump(result, f, indent=2, ensure_ascii=False)