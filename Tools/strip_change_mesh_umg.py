# -*- coding: utf-8 -*-
import unreal
import json
import traceback

OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\strip_change_mesh_umg.json"
R = {"steps": [], "errors": [], "widgets": {}, "verify": {}}

def log(m):
    print(m); unreal.log(m); R["steps"].append(m)

sub = unreal.get_editor_subsystem(unreal.WidgetBlueprintEditorSubsystem)
log("subsystem=%s" % sub)

def widget_text(w):
    if w is None:
        return ""
    for fn in (
        lambda: str(w.get_text()),
        lambda: str(w.get_editor_property("text")),
    ):
        try:
            return fn()
        except Exception:
            pass
    return ""

def strip(wpath):
    info = {"removed": [], "matched": [], "rows": []}
    bp = unreal.load_asset(wpath)
    wbp = unreal.WidgetBlueprint.cast(bp)
    tree_info = sub.get_widgets(wbp)
    widgets = list(tree_info.widgets)
    info["count"] = len(widgets)
    log("%s GetWidgets count=%s" % (wpath, len(widgets)))

    # Build parent map and find Change Mesh text widgets
    targets = []
    for wi in widgets:
        w = wi.widget
        if not w:
            continue
        name = str(wi.widget_name)
        cls = wi.widget_class_path.asset_class_path.asset_name if hasattr(wi.widget_class_path, "asset_class_path") else str(wi.widget_class_path)
        txt = widget_text(w)
        # also check soft refs / bound actions
        bound = ""
        for prop in ("input_action", "InputAction", "action", "bound_action", "enhanced_input_action"):
            try:
                v = w.get_editor_property(prop)
                if v:
                    bound = str(v)
                    break
            except Exception:
                pass
        hit = False
        reason = ""
        if txt and ("Change Mesh" in txt or "ChangeMesh" in txt):
            hit = True; reason = "text:"+txt
        if "ChangeMesh" in name or "Change_Mesh" in name:
            hit = True; reason = "name:"+name
        if bound and "ChangeMesh" in bound:
            hit = True; reason = "bound:"+bound
        if hit:
            targets.append({"wi": wi, "w": w, "name": name, "parent": wi.parent, "reason": reason, "txt": txt, "cls": str(cls)})
            info["matched"].append({"name": name, "reason": reason, "txt": txt})

    # Remove parent row when it's a small panel containing the label
    to_delete = []
    for t in targets:
        rem = t["w"]
        parent = t["parent"]
        if parent:
            try:
                # Prefer removing immediate parent if it's HorizontalBox/Overlay with few kids
                pc = parent.get_children_count()
                pcls = parent.get_class().get_name()
                if pc <= 5 and any(x in pcls for x in ("Horizontal", "Overlay", "Border", "SizeBox", "ScaleBox", "Widget")):
                    rem = parent
                    # If grandparent is VerticalBox of many key rows, keep removing parent (the row)
            except Exception:
                pass
        to_delete.append(rem)

    # unique
    seen = set()
    uniq = []
    for w in to_delete:
        p = w.get_path_name()
        if p not in seen:
            seen.add(p); uniq.append(w)

    for w in uniq:
        try:
            ok = sub.remove_widget(wbp, w)
            info["removed"].append({"name": w.get_name(), "ok": bool(ok), "class": w.get_class().get_name()})
            log("RemoveWidget %s -> %s" % (w.get_name(), ok))
        except Exception as e:
            R["errors"].append("RemoveWidget %s: %s" % (w.get_name(), e))

    # Compile & save
    try:
        unreal.BlueprintEditorLibrary.compile_blueprint(wbp)
    except Exception as e:
        R["errors"].append("compile %s: %s" % (wpath, e))
    saved = unreal.EditorAssetLibrary.save_loaded_asset(wbp, False)
    info["saved"] = bool(saved)
    log("Saved %s=%s" % (wpath, saved))

    # verify
    tree2 = sub.get_widgets(wbp)
    left = []
    for wi in tree2.widgets:
        w = wi.widget
        if not w:
            continue
        txt = widget_text(w)
        nm = str(wi.widget_name)
        if (txt and "Change Mesh" in txt) or ("ChangeMesh" in nm):
            left.append({"name": nm, "text": txt})
    info["leftover"] = left
    return info

for wpath in [
    "/Game/Voyager/Blueprints/WidgetBP/WB_GameKeys",
    "/Game/Voyager/Blueprints/WidgetBP/WB_GameKeysImportant",
]:
    try:
        R["widgets"][wpath] = strip(wpath)
    except Exception:
        R["errors"].append(traceback.format_exc())

# Verify default pawn still UE4M
gm = unreal.load_asset("/Game/Voyager/Blueprints/GameModes/BP_TestGameMode")
cdo = unreal.get_default_object(gm.generated_class())
pawn = cdo.get_editor_property("default_pawn_class")
R["verify"]["default_pawn"] = pawn.get_name() if pawn else None
mesh = unreal.get_default_object(pawn).get_editor_property("mesh").get_editor_property("skeletal_mesh")
R["verify"]["default_mesh"] = mesh.get_path_name() if mesh else None

# Binary scan for leftover "Change Mesh" display string after save
import os
for rel in [
    r"Content\Voyager\Blueprints\WidgetBP\WB_GameKeys.uasset",
    r"Content\Voyager\Blueprints\WidgetBP\WB_GameKeysImportant.uasset",
]:
    path = os.path.join(r"D:\PROJECT\VoyagerCoverWork", rel)
    data = open(path, "rb").read()
    R["verify"][rel] = {
        "has_Change_Mesh_str": b"Change Mesh" in data,
        "has_IA_ChangeMesh": b"IA_ChangeMesh" in data,
    }

with open(OUT, "w", encoding="utf-8") as f:
    json.dump(R, f, indent=2, ensure_ascii=False)
log("WROTE "+OUT)