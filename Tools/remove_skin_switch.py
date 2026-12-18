# -*- coding: utf-8 -*-
"""Remove skin/mesh switching: unbind IA_ChangeMesh, keep Novaborn (3rd) as default pawn."""
import unreal
import json
import traceback

OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\remove_skin_switch_result.json"
result = {"steps": [], "errors": []}

def log(m):
    print(m)
    unreal.log(m)
    result["steps"].append(m)

def save_asset(asset):
    unreal.EditorAssetLibrary.save_loaded_asset(asset, only_if_is_dirty=False)

# --- 1) Confirm default pawn is Novaborn (3rd skin) ---
gm_bp = unreal.load_asset("/Game/Voyager/Blueprints/GameModes/BP_TestGameMode")
gm_cdo = unreal.get_default_object(gm_bp.generated_class())
pawn = gm_cdo.get_editor_property("default_pawn_class")
log("DefaultPawnClass=%s" % pawn.get_name() if pawn else "None")
# Force-set to Novaborn in case anything else
novaborn = unreal.load_object(None, "/Game/Voyager/Blueprints/Characters/ChildActors/BP_MainCharCoverNovaborn.BP_MainCharCoverNovaborn_C")
if novaborn:
    gm_cdo.set_editor_property("default_pawn_class", novaborn)
    # Mark BP dirty via setting on CDO + compile
    unreal.BlueprintEditorLibrary.compile_blueprint(gm_bp)
    save_asset(gm_bp)
    log("Ensured DefaultPawnClass=BP_MainCharCoverNovaborn_C")
else:
    result["errors"].append("Novaborn class not found")

# --- 2) Remove IA_ChangeMesh mappings from IMCs ---
ia_change = unreal.load_asset("/Game/Voyager/Inputs/DigitalBoolInputActions/IA_ChangeMesh")
for imc_path in ["/Game/Voyager/Inputs/IMC_Default", "/Game/Voyager/Inputs/IMC_Cover"]:
    imc = unreal.load_asset(imc_path)
    dkm = imc.get_editor_property("default_key_mappings")
    maps = list(dkm.get_editor_property("mappings"))
    before = len(maps)
    # Prefer UnmapKey API if available
    removed = 0
    if ia_change:
        # Collect keys mapped to ChangeMesh then unmap
        keys = []
        for m in maps:
            act = m.get_editor_property("action")
            if act and act.get_name() == "IA_ChangeMesh":
                keys.append(m.get_editor_property("key"))
        for k in keys:
            try:
                imc.unmap_key(ia_change, k)
                removed += 1
                log("Unmapped %s from %s key=%s" % (imc_path, "IA_ChangeMesh", k.get_editor_property("key_name")))
            except Exception as e:
                result["errors"].append("unmap %s: %s" % (imc_path, e))
    # Fallback: rebuild mappings array without ChangeMesh
    dkm = imc.get_editor_property("default_key_mappings")
    maps = list(dkm.get_editor_property("mappings"))
    kept = []
    for m in maps:
        act = m.get_editor_property("action")
        an = act.get_name() if act else ""
        if an == "IA_ChangeMesh":
            removed += 1
            continue
        kept.append(m)
    if len(kept) != len(maps):
        try:
            dkm.set_editor_property("mappings", kept)
            imc.set_editor_property("default_key_mappings", dkm)
            log("Filtered mappings %s: %s -> %s" % (imc_path, before, len(kept)))
        except Exception as e:
            # Try MapKey reverse: clear all ChangeMesh via unmap_all
            try:
                if hasattr(imc, "unmap_all") and ia_change:
                    imc.unmap_all(ia_change)
                    log("unmap_all IA_ChangeMesh on %s" % imc_path)
                else:
                    result["errors"].append("filter mappings failed %s: %s" % (imc_path, e))
            except Exception as e2:
                result["errors"].append("unmap_all failed %s: %s" % (imc_path, e2))
    save_asset(imc)
    # Verify
    maps2 = list(imc.get_editor_property("default_key_mappings").get_editor_property("mappings"))
    left = [m.get_editor_property("action").get_name() for m in maps2 if m.get_editor_property("action") and m.get_editor_property("action").get_name()=="IA_ChangeMesh"]
    log("Verify %s ChangeMesh left=%s count_maps=%s" % (imc_path, len(left), len(maps2)))

# --- 3) Inspect / neutralize BP_TestGameMode ChangeMesh event ---
try:
    names = unreal.BlueprintEditorLibrary.list_member_variable_names(gm_bp)
    log("GM member vars: %s" % list(names))
except Exception as e:
    result["errors"].append("list_member_variable_names: %s" % e)

try:
    graphs = unreal.BlueprintEditorLibrary.list_graph_names(gm_bp)
    log("GM graphs: %s" % list(graphs))
except Exception as e:
    result["errors"].append("list_graph_names: %s" % e)

# Find nodes related to ChangeMesh
try:
    # list_graphs returns EdGraph objects?
    graphs = unreal.BlueprintEditorLibrary.list_graphs(gm_bp)
    change_nodes = []
    for g in graphs:
        try:
            gname = unreal.BlueprintEditorLibrary.get_node_title(g) if False else str(g)
        except Exception:
            gname = str(g)
        nodes = []
        try:
            nodes = g.get_editor_property("nodes")
        except Exception:
            try:
                nodes = list(g.nodes)
            except Exception as e:
                result["errors"].append("nodes of %s: %s" % (gname, e))
                continue
        for n in nodes:
            try:
                title = str(unreal.BlueprintEditorLibrary.get_node_title(n))
            except Exception:
                title = str(n)
            if "ChangeMesh" in title or "Change Mesh" in title or "IA_ChangeMesh" in title:
                change_nodes.append({"graph": gname, "title": title, "class": n.get_class().get_name()})
                # Break links / remove if API allows
                try:
                    # Comment out by disabling - no standard disable; try destroy
                    # EdGraphNode remove via graph
                    pass
                except Exception:
                    pass
    log("ChangeMesh nodes: %s" % json.dumps(change_nodes))
    result["change_nodes"] = change_nodes
except Exception as e:
    result["errors"].append("graph scan: %s\n%s" % (e, traceback.format_exc()))

# Try to remove unused nodes after we could break references - for now document
# Also strip UI key hints that mention ChangeMesh in widgets - soft: note only

# --- 4) Re-verify default pawn ---
gm_bp = unreal.load_asset("/Game/Voyager/Blueprints/GameModes/BP_TestGameMode")
gm_cdo = unreal.get_default_object(gm_bp.generated_class())
pawn = gm_cdo.get_editor_property("default_pawn_class")
result["final_default_pawn"] = pawn.get_name() if pawn else None
log("FINAL DefaultPawn=%s" % result["final_default_pawn"])

with open(OUT, "w", encoding="utf-8") as f:
    json.dump(result, f, indent=2, ensure_ascii=False)
log("WROTE " + OUT)