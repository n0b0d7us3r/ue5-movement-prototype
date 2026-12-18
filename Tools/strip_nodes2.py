# -*- coding: utf-8 -*-
import unreal
import json
import traceback

OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\strip_nodes2.json"
result = {"found": [], "actions": [], "errors": []}

def log(m):
    print(m); unreal.log(m); result["actions"].append(m)

bp = unreal.load_asset("/Game/Voyager/Blueprints/GameModes/BP_TestGameMode")
ia = unreal.load_asset("/Game/Voyager/Inputs/DigitalBoolInputActions/IA_ChangeMesh")
gi = unreal.BlueprintEditorLibrary.find_graph(bp, "GameInputs")
eg = unreal.BlueprintEditorLibrary.find_graph(bp, "EventGraph")

for gname, g in (("GameInputs", gi), ("EventGraph", eg)):
    if not g:
        continue
    try:
        refs = unreal.BlueprintEditorLibrary.find_node_references(g, ia)
        log("%s find_node_references type=%s val=%s" % (gname, type(refs).__name__, str(refs)[:1000]))
        # refs might be array of nodes
        try:
            for n in refs:
                title = ""
                try:
                    title = str(unreal.BlueprintEditorLibrary.get_node_title(n))
                except Exception:
                    title = str(n)
                result["found"].append({"graph": gname, "title": title, "class": n.get_class().get_name(), "path": n.get_path_name()})
        except Exception as e:
            result["errors"].append("iter refs %s: %s" % (gname, e))
    except Exception as e:
        result["errors"].append("%s: %s" % (gname, traceback.format_exc()))

# Try to remove found nodes via graph schema break_node_links + remove
# Search for RemoveNode in unreal module
removers = [x for x in dir(unreal) if "emove" in x and "Node" in x]
result["removers"] = removers
# Also EditorGraphUtils / KismetEditorUtilities
for name in ("KismetEditorUtilities", "BlueprintEditorUtils", "EdGraphSchema_K2", "GraphNodeFactory"):
    result["has_"+name] = hasattr(unreal, name)
    if hasattr(unreal, name):
        result["dir_"+name] = [x for x in dir(getattr(unreal, name)) if "node" in x.lower() or "remov" in x.lower() or "break" in x.lower()][:50]

# Widget key hints - load and check if we can clear ChangeMesh text bindings
for wpath in ["/Game/Voyager/Blueprints/WidgetBP/WB_GameKeys", "/Game/Voyager/Blueprints/WidgetBP/WB_GameKeysImportant"]:
    try:
        w = unreal.load_asset(wpath)
        # soft: just note referencer remains for UI
        result.setdefault("widgets", {})[wpath] = "loaded"
        # Try to find soft references in CDO defaults as strings
        cdo = unreal.get_default_object(w.generated_class())
        # can't easily edit UMG text
    except Exception as e:
        result.setdefault("widgets", {})[wpath] = str(e)

# Disable IA_ChangeMesh by setting value type / consume - make triggers empty if possible
try:
    # InputAction has Triggers, Modifiers arrays - clear them? Won't stop Enhanced Input event if mapped.
    # Set bTriggerWhenPaused etc. Best: leave unbound.
    # Optionally rename display name
    ia.set_editor_property("action_description", unreal.Text("DISABLED_skin_switch"))
    unreal.EditorAssetLibrary.save_loaded_asset(ia, False)
    log("Marked IA_ChangeMesh description DISABLED")
except Exception as e:
    result["errors"].append("ia desc: %s" % e)

# Final IMC verify + pawn verify
for imc_path in ["/Game/Voyager/Inputs/IMC_Default", "/Game/Voyager/Inputs/IMC_Cover"]:
    imc = unreal.load_asset(imc_path)
    maps = list(imc.get_editor_property("default_key_mappings").get_editor_property("mappings"))
    left = [m.get_editor_property("action").get_name() for m in maps if m.get_editor_property("action") and "ChangeMesh" in m.get_editor_property("action").get_name()]
    log("IMC %s ChangeMesh=%s total=%s" % (imc_path, left, len(maps)))

gm = unreal.get_default_object(bp.generated_class())
log("DefaultPawn=%s" % gm.get_editor_property("default_pawn_class").get_name())

with open(OUT, "w", encoding="utf-8") as f:
    json.dump(result, f, indent=2, ensure_ascii=False)
log("WROTE "+OUT)