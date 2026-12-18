# -*- coding: utf-8 -*-
import unreal
import json
import traceback

OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\mannequin_ui_result.json"
R = {"steps": [], "errors": [], "widgets": {}, "verify": {}}

def log(m):
    print(m); unreal.log(m); R["steps"].append(m)

# ---- 1) Default pawn = UE4 classic white mannequin ----
bp4 = unreal.load_asset("/Game/Voyager/Blueprints/Characters/ChildActors/BP_MainCharCover_UE4M")
ue4_cls = bp4.generated_class()
mesh = unreal.get_default_object(ue4_cls).get_editor_property("mesh").get_editor_property("skeletal_mesh")
log("UE4M mesh=%s" % (mesh.get_path_name() if mesh else None))

gm_bp = unreal.load_asset("/Game/Voyager/Blueprints/GameModes/BP_TestGameMode")
gm_cdo = unreal.get_default_object(gm_bp.generated_class())
gm_cdo.set_editor_property("default_pawn_class", ue4_cls)
unreal.BlueprintEditorLibrary.compile_blueprint(gm_bp)
ok = unreal.EditorAssetLibrary.save_loaded_asset(gm_bp, False)
log("Saved BP_TestGameMode=%s DefaultPawn=%s" % (ok, gm_cdo.get_editor_property("default_pawn_class").get_name()))

# Also check MainMenu GM - skip if no pawn

# ---- 2) Strip Change Mesh from widgets ----
def get_widget_tree(bp):
    # Prefer WidgetBlueprint.widget_tree if exposed; else CDO
    for obj in (bp, unreal.get_default_object(bp.generated_class())):
        for prop in ("widget_tree", "WidgetTree"):
            try:
                t = obj.get_editor_property(prop)
                if t:
                    return t
            except Exception:
                pass
    return None

def iter_panel_children(widget):
    kids = []
    if widget is None:
        return kids
    # UPanelWidget
    try:
        n = widget.get_children_count()
        for i in range(n):
            kids.append(widget.get_child_at(i))
        return kids
    except Exception:
        pass
    # UContentWidget
    try:
        c = widget.get_content()
        if c:
            kids.append(c)
        return kids
    except Exception:
        pass
    try:
        c = widget.get_editor_property("content")
        if c:
            kids.append(c)
    except Exception:
        pass
    return kids

def widget_text(w):
    for getter in (
        lambda: str(w.get_text()),
        lambda: str(w.get_editor_property("text")),
        lambda: str(w.get_editor_property("Text")),
    ):
        try:
            return getter()
        except Exception:
            pass
    return ""

def collect(w, acc, depth=0):
    if w is None or depth > 25:
        return
    acc.append(w)
    for c in iter_panel_children(w):
        collect(c, acc, depth + 1)

def remove_widget(tree, widget):
    # UWidgetTree.RemoveWidget
    try:
        tree.remove_widget(widget)
        return "remove_widget"
    except Exception as e1:
        try:
            parent = widget.get_parent()
            if parent and hasattr(parent, "remove_child"):
                parent.remove_child(widget)
                return "parent.remove_child"
        except Exception as e2:
            try:
                widget.remove_from_parent()
                return "remove_from_parent"
            except Exception as e3:
                raise RuntimeError("remove failed: %s | %s | %s" % (e1, e2, e3))

def strip_change_mesh(wpath):
    info = {"path": wpath, "removed": [], "matched": [], "all_texts": []}
    bp = unreal.load_asset(wpath)
    tree = get_widget_tree(bp)
    info["tree"] = str(tree)
    if not tree:
        R["errors"].append("no tree for %s" % wpath)
        return info
    try:
        root = tree.get_editor_property("root_widget")
    except Exception:
        root = getattr(tree, "root_widget", None)
    widgets = []
    collect(root, widgets)
    info["count"] = len(widgets)

    # Identify Change Mesh related widgets
    targets = []
    for w in widgets:
        txt = widget_text(w)
        nm = w.get_name()
        if txt:
            # store short texts
            if len(txt) < 80:
                info["all_texts"].append({"name": nm, "text": txt, "class": w.get_class().get_name()})
        hit = False
        if txt and ("Change Mesh" in txt or "ChangeMesh" in txt or "change mesh" in txt.lower()):
            hit = True
        if "ChangeMesh" in nm or "Change_Mesh" in nm:
            hit = True
        # Also Input Action bound widgets referencing IA_ChangeMesh
        for prop in ("input_action", "InputAction", "action", "bound_action"):
            try:
                v = w.get_editor_property(prop)
                if v and "ChangeMesh" in str(v):
                    hit = True
                    info["matched"].append({"via": prop, "name": nm, "val": str(v)[:200]})
            except Exception:
                pass
        if hit:
            targets.append(w)
            info["matched"].append({"name": nm, "class": w.get_class().get_name(), "text": txt})

    # Prefer removing the parent row (horizontal box containing the label) when possible
    to_remove = []
    for w in targets:
        rem = w
        try:
            parent = w.get_parent()
            # If parent is a small row panel with few children, remove parent
            if parent:
                try:
                    pc = parent.get_children_count()
                    if pc <= 4:
                        rem = parent
                        # maybe grandparent is the key row
                        gp = parent.get_parent()
                        if gp:
                            try:
                                gc = gp.get_children_count()
                                # if grandparent is vertical list of keys, remove parent row only
                                if gc >= 2:
                                    rem = parent
                            except Exception:
                                pass
                except Exception:
                    pass
        except Exception:
            pass
        to_remove.append(rem)

    # Unique by path name
    seen = set()
    uniq = []
    for w in to_remove:
        p = w.get_path_name()
        if p not in seen:
            seen.add(p)
            uniq.append(w)

    for w in uniq:
        try:
            how = remove_widget(tree, w)
            info["removed"].append({"name": w.get_name(), "how": how, "class": w.get_class().get_name()})
            log("Removed %s from %s via %s" % (w.get_name(), wpath, how))
        except Exception as e:
            R["errors"].append("remove %s in %s: %s" % (w.get_name(), wpath, e))

    # Compile & save
    try:
        unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    except Exception as e:
        R["errors"].append("compile %s: %s" % (wpath, e))
    ok = unreal.EditorAssetLibrary.save_loaded_asset(bp, False)
    info["saved"] = bool(ok)
    log("Saved %s=%s" % (wpath, ok))
    return info

for wpath in [
    "/Game/Voyager/Blueprints/WidgetBP/WB_GameKeys",
    "/Game/Voyager/Blueprints/WidgetBP/WB_GameKeysImportant",
]:
    try:
        R["widgets"][wpath] = strip_change_mesh(wpath)
    except Exception:
        R["errors"].append(traceback.format_exc())

# ---- 3) Verify ----
gm_bp = unreal.load_asset("/Game/Voyager/Blueprints/GameModes/BP_TestGameMode")
gm_cdo = unreal.get_default_object(gm_bp.generated_class())
R["verify"]["default_pawn"] = gm_cdo.get_editor_property("default_pawn_class").get_name()
mesh = unreal.get_default_object(gm_cdo.get_editor_property("default_pawn_class")).get_editor_property("mesh").get_editor_property("skeletal_mesh")
R["verify"]["default_mesh"] = mesh.get_path_name() if mesh else None

# Re-scan widgets for leftover Change Mesh text
for wpath in R["widgets"]:
    bp = unreal.load_asset(wpath)
    tree = get_widget_tree(bp)
    left = []
    if tree:
        root = tree.get_editor_property("root_widget")
        widgets = []
        collect(root, widgets)
        for w in widgets:
            txt = widget_text(w)
            if txt and ("Change Mesh" in txt or "ChangeMesh" in txt):
                left.append({"name": w.get_name(), "text": txt})
            if "ChangeMesh" in w.get_name():
                left.append({"name": w.get_name(), "text": txt})
    R["verify"][wpath] = {"leftover_change_mesh": left}

with open(OUT, "w", encoding="utf-8") as f:
    json.dump(R, f, indent=2, ensure_ascii=False)
log("WROTE " + OUT)