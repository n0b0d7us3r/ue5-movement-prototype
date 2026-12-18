# -*- coding: utf-8 -*-
import unreal
import json
import traceback

OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\change_mesh_probe.json"

def log(m):
    print(m)
    unreal.log(m)

result = {"refs": [], "imc_change_mesh": [], "gamemode": {}, "errors": []}

# Find assets referencing IA_ChangeMesh / ChangeMesh
try:
    ar = unreal.AssetRegistryHelpers.get_asset_registry()
    # Filter by path
    assets = ar.get_assets_by_path("/Game/Voyager", recursive=True)
    for a in assets:
        name = str(a.asset_name)
        path = str(a.package_name)
        if "ChangeMesh" in name or "ChangeMesh" in path:
            result["refs"].append({"name": name, "path": path, "class": str(a.asset_class_path)})
except Exception:
    result["errors"].append(traceback.format_exc())

# Dump IMC mappings mentioning ChangeMesh
for imc_path in ["/Game/Voyager/Inputs/IMC_Default", "/Game/Voyager/Inputs/IMC_Cover", "/Game/Voyager/Inputs/IMC_HolsterWeapon", "/Game/Voyager/Inputs/IMC_MountedGun"]:
    try:
        imc = unreal.load_asset(imc_path)
        if not imc:
            continue
        dkm = imc.get_editor_property("default_key_mappings")
        maps = dkm.get_editor_property("mappings")
        for i, m in enumerate(maps):
            act = m.get_editor_property("action")
            an = act.get_name() if act else ""
            if "ChangeMesh" in an:
                key = m.get_editor_property("key")
                kn = str(key.get_editor_property("key_name")) if key else "?"
                result["imc_change_mesh"].append({"imc": imc_path, "index": i, "action": an, "key": kn})
    except Exception as e:
        result["errors"].append("%s: %s" % (imc_path, e))

# Inspect BP_TestGameMode for variables related to mesh/skin index
try:
    bp = unreal.load_asset("/Game/Voyager/Blueprints/GameModes/BP_TestGameMode")
    result["gamemode"]["loaded"] = bool(bp)
    # List blueprint variables via EditorAssetLibrary / BlueprintEditorLibrary
    try:
        ubp = unreal.BlueprintEditorLibrary.get_blueprint_asset(bp)  # may fail
    except Exception:
        ubp = bp
    # Use reflection on generated class CDO
    try:
        gen = bp.generated_class()
        cdo = unreal.get_default_object(gen)
        result["gamemode"]["cdo"] = str(cdo)
        # default pawn
        try:
            result["gamemode"]["default_pawn_class"] = str(cdo.get_editor_property("default_pawn_class"))
        except Exception as e:
            result["gamemode"]["default_pawn_err"] = str(e)
        # Dump interesting properties
        props = []
        for p in dir(cdo):
            pl = p.lower()
            if any(x in pl for x in ("mesh", "skin", "char", "pawn", "mannequin", "novaborn", "skeleton", "index", "switch")):
                try:
                    val = getattr(cdo, p)
                    if callable(val):
                        continue
                    props.append({"name": p, "val": str(val)[:200]})
                except Exception:
                    pass
        result["gamemode"]["interesting_attrs"] = props
    except Exception as e:
        result["gamemode"]["gen_err"] = traceback.format_exc()
except Exception:
    result["errors"].append(traceback.format_exc())

# Also check parent character for mesh switch vars
for path in [
    "/Game/Voyager/Blueprints/Characters/BP_MainCharCoverParent",
    "/Game/Voyager/Blueprints/Characters/ChildActors/BP_MainCharCoverNovaborn",
    "/Game/Voyager/Blueprints/Characters/ChildActors/BP_MainCharCover_UE5M",
    "/Game/Voyager/Blueprints/Characters/ChildActors/BP_MainCharCover_UE4M",
]:
    try:
        bp = unreal.load_asset(path)
        gen = bp.generated_class()
        cdo = unreal.get_default_object(gen)
        entry = {"path": path, "props": []}
        for p in dir(cdo):
            pl = p.lower()
            if any(x in pl for x in ("mesh", "skin", "skeleton", "index", "switch", "change")):
                try:
                    val = getattr(cdo, p)
                    if callable(val):
                        continue
                    entry["props"].append({"name": p, "val": str(val)[:300]})
                except Exception:
                    pass
        # Also try get_editor_property for common names
        for prop in ("owner_skeleton_type", "OwnerSkeletonType", "mesh_index", "MeshIndex", "character_meshes", "CharacterMeshes"):
            try:
                entry["props"].append({"name": "EP:"+prop, "val": str(cdo.get_editor_property(prop))[:300]})
            except Exception:
                pass
        result.setdefault("chars", []).append(entry)
    except Exception as e:
        result.setdefault("chars", []).append({"path": path, "err": str(e)})

with open(OUT, "w", encoding="utf-8") as f:
    json.dump(result, f, indent=2, ensure_ascii=False)
log("WROTE " + OUT)