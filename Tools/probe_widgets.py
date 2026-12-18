# -*- coding: utf-8 -*-
import unreal
import json
import traceback

OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\strip_widget_hints.json"
result = {"widgets": {}, "errors": [], "actions": []}

def log(m):
    print(m); unreal.log(m); result["actions"].append(m)

def walk_widget_tree(widget, depth=0, acc=None):
    if acc is None:
        acc = []
    if widget is None or depth > 12:
        return acc
    try:
        name = widget.get_name()
    except Exception:
        name = str(widget)
    entry = {"name": name, "class": widget.get_class().get_name() if hasattr(widget, "get_class") else "?", "depth": depth}
    # text
    for prop in ("text", "Text", "label", "Label", "action", "input_action", "bound_action"):
        try:
            entry[prop] = str(widget.get_editor_property(prop))[:200]
        except Exception:
            pass
    acc.append(entry)
    # children
    for child_prop in ("slots", "Slots", "content", "Content", "root_widget", "widget_tree"):
        try:
            child = widget.get_editor_property(child_prop)
            if child is None:
                continue
            if hasattr(child, "__iter__") and not isinstance(child, (str, bytes)):
                for c in child:
                    try:
                        # Slot may have content
                        cont = None
                        try:
                            cont = c.get_editor_property("content")
                        except Exception:
                            cont = c
                        walk_widget_tree(cont, depth+1, acc)
                    except Exception:
                        pass
            else:
                walk_widget_tree(child, depth+1, acc)
        except Exception:
            pass
    return acc

for wpath in ["/Game/Voyager/Blueprints/WidgetBP/WB_GameKeys", "/Game/Voyager/Blueprints/WidgetBP/WB_GameKeysImportant"]:
    try:
        bp = unreal.load_asset(wpath)
        cdo = unreal.get_default_object(bp.generated_class())
        info = {"cdo": str(cdo), "attrs": []}
        for p in dir(cdo):
            pl = p.lower()
            if any(x in pl for x in ("key", "input", "action", "mesh", "change", "text", "widget", "list", "entry", "row")):
                try:
                    v = getattr(cdo, p)
                    if callable(v):
                        continue
                    info["attrs"].append({"name": p, "val": str(v)[:300]})
                except Exception:
                    pass
        # Widget tree
        try:
            tree = cdo.get_editor_property("widget_tree")
            info["tree"] = str(tree)
            if tree:
                try:
                    root = tree.get_editor_property("root_widget")
                    info["root"] = str(root)
                    info["walk"] = walk_widget_tree(root)[:80]
                except Exception as e:
                    info["root_err"] = str(e)
        except Exception as e:
            info["tree_err"] = str(e)
        result["widgets"][wpath] = info
        log("Probed %s attrs=%s" % (wpath, len(info["attrs"])))
    except Exception:
        result["errors"].append(traceback.format_exc())

with open(OUT, "w", encoding="utf-8") as f:
    json.dump(result, f, indent=2, ensure_ascii=False)
log("WROTE "+OUT)