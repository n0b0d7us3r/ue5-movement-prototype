# -*- coding: utf-8 -*-
import unreal
import json
import traceback

OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\gamemode_vars.json"

def log(m):
    print(m); unreal.log(m)

bp = unreal.load_asset("/Game/Voyager/Blueprints/GameModes/BP_TestGameMode")
gen = bp.generated_class()
cdo = unreal.get_default_object(gen)

# Enumerate ALL editor properties via unreal reflection if available
info = {"class": str(gen), "vars": [], "new_vars": []}

# Blueprint variable names via EditorSubsystem / Kismet
try:
    # UE5: unreal.BlueprintEditorLibrary.get_blueprint_variable_names? 
    libs = [x for x in dir(unreal.BlueprintEditorLibrary) if "var" in x.lower() or "graph" in x.lower() or "node" in x.lower()]
    info["BlueprintEditorLibrary_methods"] = libs
except Exception as e:
    info["bel_err"] = str(e)

# Try AssetEditorSubsystem / load all UPROPERTY via class
try:
    cls = cdo.get_class()
    # iterate fields
    fields = []
    # In Unreal Python, use unreal.SystemLibrary or struct reflection
    for name in sorted(dir(cdo)):
        if name.startswith("_"):
            continue
        try:
            val = getattr(cdo, name)
        except Exception:
            continue
        if callable(val):
            continue
        s = str(val)
        if len(s) > 500:
            s = s[:500]+"..."
        fields.append({"name": name, "type": type(val).__name__, "val": s})
    info["all_noncallable"] = fields
except Exception:
    info["err"] = traceback.format_exc()

# Find soft class paths / arrays containing MainChar
for f in info.get("all_noncallable", []):
    if any(x in (f["val"]+f["name"]).lower() for x in ("mainchar", "mesh", "skin", "pawn", "novaborn", "ue5", "ue4", "index", "switch", "array")):
        info["vars"].append(f)

# Graph nodes mentioning ChangeMesh - use BlueprintEditorLibrary.find_event or export
try:
    # Get Ubergraph
    graphs = []
    try:
        graphs = list(bp.get_editor_property("ubergraph_pages"))
    except Exception as e:
        info["uber_err"] = str(e)
    try:
        fg = bp.get_editor_property("function_graphs")
        info["function_graphs_count"] = len(fg) if fg else 0
    except Exception as e:
        info["fg_err"] = str(e)
    info["ubergraph_pages"] = len(graphs) if graphs else 0
except Exception:
    info["graph_err"] = traceback.format_exc()

# Dependency: who references IA_ChangeMesh
try:
    ar = unreal.AssetRegistryHelpers.get_asset_registry()
    deps = ar.get_referencers("/Game/Voyager/Inputs/DigitalBoolInputActions/IA_ChangeMesh", unreal.AssetRegistryDependencyOptions(True, True, True, True))
    info["ia_change_mesh_referencers"] = [str(x) for x in deps]
except Exception as e:
    info["ref_err"] = traceback.format_exc()

with open(OUT, "w", encoding="utf-8") as f:
    json.dump(info, f, indent=2, ensure_ascii=False)
log("WROTE "+OUT)