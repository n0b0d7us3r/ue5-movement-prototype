# -*- coding: utf-8 -*-
import unreal
import json
import traceback

OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\strip_nodes3.json"
result = {"found": [], "removed": [], "errors": [], "actions": []}

def log(m):
    print(m); unreal.log(m); result["actions"].append(m)

# Docstring
try:
    result["find_doc"] = unreal.BlueprintEditorLibrary.find_node_references.__doc__
except Exception as e:
    result["find_doc"] = str(e)

bp = unreal.load_asset("/Game/Voyager/Blueprints/GameModes/BP_TestGameMode")
gi = unreal.BlueprintEditorLibrary.find_graph(bp, "GameInputs")
eg = unreal.BlueprintEditorLibrary.find_graph(bp, "EventGraph")

for gname, g in (("GameInputs", gi), ("EventGraph", eg)):
    if not g:
        continue
    for query in ("ChangeMesh", "IA_ChangeMesh", "Change Mesh", "InpActEvt_IA_ChangeMesh"):
        try:
            refs = unreal.BlueprintEditorLibrary.find_node_references(g, query)
            items = list(refs) if refs is not None else []
            log("%s query=%s count=%s" % (gname, query, len(items)))
            for n in items:
                try:
                    title = str(unreal.BlueprintEditorLibrary.get_node_title(n))
                except Exception:
                    title = str(n)
                entry = {"graph": gname, "query": query, "title": title, "class": n.get_class().get_name(), "path": n.get_path_name()}
                result["found"].append(entry)
                # Try remove via remove_unused after disconnect - check node methods
                node_methods = [x for x in dir(n) if "remov" in x.lower() or "break" in x.lower() or "destroy" in x.lower()]
                entry["node_methods"] = node_methods
        except Exception as e:
            result["errors"].append("%s %s: %s" % (gname, query, e))

# If we found nodes, try GraphSchema remove - check create_node_from_reference sibling APIs
# Use EditorPythonScript / execute console: "KE * DestroyNode" - no

# Attempt: remove_graph GameInputs is BAD
# Attempt: for each found node, use BlueprintEditorLibrary.set_node_comment and break pins via find_node_references_from_pins

# Check if AIGraphNode or parent has destroy_node
if result["found"]:
    n0 = None
    # reload refs
    refs = list(unreal.BlueprintEditorLibrary.find_node_references(gi, "ChangeMesh"))
    if refs:
        n0 = refs[0]
        log("Sample node class members with destroy/break: %s" % [x for x in dir(n0) if not x.startswith("_")][:60])
        # Try unreal.SystemLibrary / EditorLevelLibrary style - EdGraphNode::DestroyNode is C++
        try:
            # Some UE versions expose:
            n0.destroy_node()
            log("destroy_node() OK")
            result["removed"].append(n0.get_path_name())
        except Exception as e:
            result["errors"].append("destroy_node: %s" % e)
        try:
            # Alternative package
            unreal.BlueprintEditorLibrary.remove_unused_nodes(bp)
            log("remove_unused_nodes called")
        except Exception as e:
            result["errors"].append("remove_unused: %s" % e)

# Compile & save
try:
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    unreal.EditorAssetLibrary.save_loaded_asset(bp, False)
    log("Compiled+saved BP_TestGameMode")
except Exception as e:
    result["errors"].append("compile: %s" % e)

with open(OUT, "w", encoding="utf-8") as f:
    json.dump(result, f, indent=2, ensure_ascii=False)
log("WROTE "+OUT)