# -*- coding: utf-8 -*-
import unreal
import json
import traceback

OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\widget_tree_access.json"
R = {"tries": [], "errors": []}

def log(m):
    print(m); unreal.log(m)

bp = unreal.load_asset("/Game/Voyager/Blueprints/WidgetBP/WB_GameKeys")
cdo = unreal.get_default_object(bp.generated_class())
log("bp class=%s cdo class=%s" % (bp.get_class().get_name(), cdo.get_class().get_name()))

# List all properties that might be widget tree via unreal reflection
# try EditorPropertyIterator - not available; brute force get_editor_property on common names
names = [
    "widget_tree", "WidgetTree", "widgettree",
    "tree", "RootWidget", "root_widget",
]
for n in names:
    for obj, label in ((bp, "bp"), (cdo, "cdo")):
        try:
            v = obj.get_editor_property(n)
            R["tries"].append({"obj": label, "prop": n, "ok": True, "val": str(v)[:300], "type": type(v).__name__})
            log("OK %s.%s = %s" % (label, n, type(v).__name__))
        except Exception as e:
            R["tries"].append({"obj": label, "prop": n, "ok": False, "err": str(e)[:200]})

# dir filter
R["bp_dir"] = [x for x in dir(bp) if "widget" in x.lower() or "tree" in x.lower()]
R["cdo_dir"] = [x for x in dir(cdo) if "widget" in x.lower() or "tree" in x.lower()]

# Try WidgetBlueprint specific - maybe need EditorSubsystem
for cls_name in ("WidgetBlueprint", "WidgetBlueprintEditorUtils", "UMGEditorProjectSettings", "WidgetBlueprintLibrary"):
    R["has_"+cls_name] = hasattr(unreal, cls_name)
    if hasattr(unreal, cls_name):
        R["dir_"+cls_name] = [x for x in dir(getattr(unreal, cls_name)) if "tree" in x.lower() or "widget" in x.lower() or "remove" in x.lower() or "get" in x.lower()][:60]

# Cast bp to WidgetBlueprint
try:
    wbp = unreal.WidgetBlueprint.cast(bp)
    R["cast"] = str(wbp)
    if wbp:
        for n in names:
            try:
                v = wbp.get_editor_property(n)
                R["tries"].append({"obj": "wbp_cast", "prop": n, "ok": True, "val": str(v)[:300]})
            except Exception as e:
                R["tries"].append({"obj": "wbp_cast", "prop": n, "ok": False, "err": str(e)[:200]})
except Exception as e:
    R["cast_err"] = str(e)

# Try accessing via generated class default object WidgetTree field with getattr
for attr in ("widget_tree", "WidgetTree"):
    try:
        v = getattr(cdo, attr)
        R["tries"].append({"obj": "cdo_getattr", "prop": attr, "ok": True, "val": str(v)[:300], "type": type(v).__name__})
        log("getattr cdo.%s type=%s" % (attr, type(v).__name__))
        if v:
            # list methods
            R["tree_methods"] = [x for x in dir(v) if not x.startswith("_")][:80]
            try:
                root = v.get_editor_property("root_widget")
                R["root"] = str(root)
            except Exception as e:
                R["root_err"] = str(e)
            try:
                root = getattr(v, "root_widget", None)
                R["root_attr"] = str(root)
            except Exception as e:
                R["root_attr_err"] = str(e)
    except Exception as e:
        R["tries"].append({"obj": "cdo_getattr", "prop": attr, "ok": False, "err": str(e)[:200]})

# AssetRegistry / export as text
try:
    # FWidgetBlueprintEditorUtils - not exposed
    # Try duplicating approach: create WidgetTree from CDO via BlueprintEditorLibrary
    pass
except Exception:
    pass

# Check if CoverSystem / key list is a data array variable on the widget BP
try:
    vars = list(unreal.BlueprintEditorLibrary.list_member_variable_names(bp))
    R["member_vars_short"] = [v for v in vars if not v.startswith("/Script/")]
except Exception as e:
    R["errors"].append(str(e))

# Inspect binary still has Change Mesh - may be FText in localization
# Try CommonUI action widgets: search for EnhancedInputAction or InputAction property on all named widgets via recursion once we have tree

with open(OUT, "w", encoding="utf-8") as f:
    json.dump(R, f, indent=2, ensure_ascii=False)
log("WROTE "+OUT)