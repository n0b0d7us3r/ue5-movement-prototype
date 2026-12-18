# -*- coding: utf-8 -*-
import unreal
import json
import traceback

OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\set_mannequin_and_strip_ui.json"
result = {"steps": [], "errors": [], "pawn_meshes": {}, "widgets": {}}

def log(m):
    print(m)
    unreal.log(m)
    result["steps"].append(m)

def mesh_info(pawn_path):
    bp = unreal.load_asset(pawn_path)
    if not bp:
        return {"error": "load_failed"}
    cdo = unreal.get_default_object(bp.generated_class())
    mesh_comp = cdo.get_editor_property("mesh")
    info = {"pawn": pawn_path, "mesh_comp": str(mesh_comp)}
    if mesh_comp:
        try:
            sk = mesh_comp.get_editor_property("skeletal_mesh")
            info["skeletal_mesh"] = sk.get_path_name() if sk else None
        except Exception as e:
            # UE5 may use skinned_asset
            try:
                sk = mesh_comp.get_editor_property("skinned_asset")
                info["skinned_asset"] = sk.get_path_name() if sk else None
            except Exception as e2:
                info["mesh_err"] = "%s / %s" % (e, e2)
        try:
            info["materials"] = []
            # get materials count
            n = mesh_comp.get_num_materials() if hasattr(mesh_comp, "get_num_materials") else -1
            info["num_materials"] = n
        except Exception:
            pass
    return info

for p in [
    "/Game/Voyager/Blueprints/Characters/ChildActors/BP_MainCharCover_UE4M",
    "/Game/Voyager/Blueprints/Characters/ChildActors/BP_MainCharCover_UE5M",
    "/Game/Voyager/Blueprints/Characters/ChildActors/BP_MainCharCoverNovaborn",
    "/Game/Voyager/Blueprints/Characters/BP_MainCharCoverParent",
]:
    result["pawn_meshes"][p] = mesh_info(p)
    log("MESH %s -> %s" % (p.split("/")[-1], result["pawn_meshes"][p].get("skeletal_mesh") or result["pawn_meshes"][p].get("skinned_asset") or result["pawn_meshes"][p]))

# Set default pawn to UE4M (classic white mannequin SK_MannequinCover)
ue4 = unreal.load_object(None, "/Game/Voyager/Blueprints/Characters/ChildActors/BP_MainCharCover_UE4M.BP_MainCharCover_UE4M_C")
if not ue4:
    # fallback load via asset
    bp4 = unreal.load_asset("/Game/Voyager/Blueprints/Characters/ChildActors/BP_MainCharCover_UE4M")
    ue4 = bp4.generated_class()
gm_bp = unreal.load_asset("/Game/Voyager/Blueprints/GameModes/BP_TestGameMode")
gm_cdo = unreal.get_default_object(gm_bp.generated_class())
gm_cdo.set_editor_property("default_pawn_class", ue4)
unreal.BlueprintEditorLibrary.compile_blueprint(gm_bp)
unreal.EditorAssetLibrary.save_loaded_asset(gm_bp, False)
log("Set DefaultPawnClass=%s" % gm_cdo.get_editor_property("default_pawn_class").get_name())

# Any other GameModes?
ar = unreal.AssetRegistryHelpers.get_asset_registry()
gms = []
for a in ar.get_assets_by_path("/Game/Voyager", recursive=True):
    cls = str(a.asset_class_path)
    name = str(a.asset_name)
    path = str(a.package_name)
    if "GameMode" in name or "GameMode" in path:
        gms.append(path)
result["gamemodes_found"] = gms
for path in gms:
    try:
        bp = unreal.load_asset(path)
        if not bp or not hasattr(bp, "generated_class"):
            continue
        try:
            cdo = unreal.get_default_object(bp.generated_class())
        except Exception:
            continue
        try:
            old = cdo.get_editor_property("default_pawn_class")
        except Exception:
            continue
        old_name = old.get_name() if old else None
        # Only change test/cover game modes that use MainCharCover*
        if old_name and ("MainCharCover" in old_name or "Novaborn" in old_name):
            cdo.set_editor_property("default_pawn_class", ue4)
            unreal.BlueprintEditorLibrary.compile_blueprint(bp)
            unreal.EditorAssetLibrary.save_loaded_asset(bp, False)
            log("Also set %s DefaultPawn -> UE4M (was %s)" % (path, old_name))
        else:
            log("Skip GM %s pawn=%s" % (path, old_name))
    except Exception as e:
        result["errors"].append("%s: %s" % (path, e))

# --- Widget Change Mesh removal ---
# Try WidgetBlueprintLibrary / UMG editor APIs
bel_methods = [x for x in dir(unreal.BlueprintEditorLibrary) if "widget" in x.lower() or "umg" in x.lower()]
result["bel_widget_methods"] = bel_methods
umg = [x for x in dir(unreal) if "Widget" in x and ("Blueprint" in x or "Editor" in x or "Tree" in x)]
result["umg_types"] = umg[:40]

for wpath in ["/Game/Voyager/Blueprints/WidgetBP/WB_GameKeys", "/Game/Voyager/Blueprints/WidgetBP/WB_GameKeysImportant"]:
    winfo = {"removed": [], "found": []}
    try:
        bp = unreal.load_asset(wpath)
        # Member variables that might list input actions
        try:
            names = list(unreal.BlueprintEditorLibrary.list_member_variable_names(bp))
            winfo["member_vars"] = names
        except Exception as e:
            winfo["member_vars_err"] = str(e)
        # Graphs
        try:
            graphs = unreal.BlueprintEditorLibrary.list_graph_names(bp)
            winfo["graphs"] = [str(x) for x in graphs]
        except Exception as e:
            winfo["graphs_err"] = str(e)

        # Widget tree via WidgetBlueprint
        # In UE, WidgetBlueprint has widget_tree
        try:
            tree = bp.get_editor_property("widget_tree")
        except Exception:
            tree = None
            # try generated class CDO
            try:
                # WidgetBlueprint inherits Blueprint; property might be on generated class default object differently
                tree = None
            except Exception:
                pass
        winfo["tree"] = str(tree)

        # Use EditorAssetLibrary / WidgetBlueprintFactory path
        # Try unreal.WidgetBlueprintLibrary - not for editing
        # Approach: get all widgets via WidgetTree.GetAllWidgets
        if tree is None:
            # WidgetBlueprint in Python often exposes:
            for prop in ("widget_tree", "WidgetTree"):
                try:
                    tree = bp.get_editor_property(prop)
                    break
                except Exception:
                    pass
        if tree:
            all_widgets = []
            try:
                # UWidgetTree::GetAllWidgets
                if hasattr(tree, "get_all_widgets"):
                    all_widgets = list(tree.get_all_widgets())
                else:
                    # protected? try EditorUtility
                    pass
            except Exception as e:
                winfo["get_all_err"] = str(e)
            # Alternative: RootWidget recurse
            try:
                root = tree.root_widget if hasattr(tree, "root_widget") else tree.get_editor_property("root_widget")
                winfo["root"] = str(root)
            except Exception as e:
                winfo["root_err"] = str(e)

            def collect(w, acc, depth=0):
                if w is None or depth > 20:
                    return
                try:
                    nm = w.get_name()
                except Exception:
                    nm = "?"
                txt = None
                for prop in ("text", "Text"):
                    try:
                        txt = str(w.get_editor_property(prop))
                        break
                    except Exception:
                        pass
                # CommonTextBlock / TextBlock
                try:
                    if hasattr(w, "get_text"):
                        txt = str(w.get_text())
                except Exception:
                    pass
                acc.append({"name": nm, "class": w.get_class().get_name(), "text": txt, "path": w.get_path_name()})
                # children via panel
                try:
                    if hasattr(w, "get_all_children"):
                        for c in w.get_all_children():
                            collect(c, acc, depth+1)
                except Exception:
                    pass
                try:
                    n = w.get_children_count() if hasattr(w, "get_children_count") else 0
                    for i in range(n):
                        collect(w.get_child_at(i), acc, depth+1)
                except Exception:
                    pass

            widgets = []
            try:
                root = tree.get_editor_property("root_widget")
                collect(root, widgets)
            except Exception as e:
                winfo["collect_err"] = str(e)
            winfo["widget_count"] = len(widgets)
            change = [w for w in widgets if w.get("text") and ("Change Mesh" in w["text"] or "ChangeMesh" in w["text"])]
            winfo["change_text_widgets"] = change
            # Also match by name
            change_name = [w for w in widgets if "ChangeMesh" in (w.get("name") or "") or "Change_Mesh" in (w.get("name") or "")]
            winfo["change_name_widgets"] = change_name
            result["widgets"][wpath] = winfo
            log("%s widgets=%s change_text=%s" % (wpath, len(widgets), len(change)))
        else:
            # Dump available properties on WidgetBlueprint
            props = []
            for p in dir(bp):
                if "widget" in p.lower() or "tree" in p.lower():
                    props.append(p)
            winfo["bp_dir_widgetish"] = props
            result["widgets"][wpath] = winfo
            log("%s no widget_tree; props=%s" % (wpath, props))
    except Exception:
        result["errors"].append(traceback.format_exc())

with open(OUT, "w", encoding="utf-8") as f:
    json.dump(result, f, indent=2, ensure_ascii=False)
log("WROTE "+OUT)