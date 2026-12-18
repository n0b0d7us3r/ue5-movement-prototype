# -*- coding: utf-8 -*-
import unreal
import json
import traceback

OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\strip_change_mesh_nodes.json"
result = {"nodes_found": [], "removed": [], "errors": [], "graph_node_props": {}}

def log(m):
    print(m); unreal.log(m)

bp = unreal.load_asset("/Game/Voyager/Blueprints/GameModes/BP_TestGameMode")
graphs = unreal.BlueprintEditorLibrary.list_graphs(bp)

def get_nodes(graph):
    for prop in ("nodes", "Nodes"):
        try:
            return list(graph.get_editor_property(prop))
        except Exception as e:
            result["errors"].append("get_editor_property %s: %s" % (prop, e))
    # Schema helpers
    try:
        return list(unreal.BlueprintEditorLibrary.get_nodes_in_comment(graph))  # wrong
    except Exception:
        pass
    return []

# Probe one graph for available properties via dir
g0 = None
for g in graphs:
    if "GameInputs" in str(g.get_path_name()):
        g0 = g
        break
if not g0 and graphs:
    g0 = graphs[0]
if g0:
    props = []
    for n in dir(g0):
        if "node" in n.lower() or "pin" in n.lower() or "schema" in n.lower():
            props.append(n)
    result["graph_node_props"]["dir_filtered"] = props
    result["graph_path"] = g0.get_path_name()
    # Try UEdGraph::Nodes via get_editor_property with exact name from C++
    try:
        # In UE Python, array properties often use snake_case
        result["try_nodes"] = str(type(g0.get_editor_property("nodes")))
    except Exception as e:
        result["try_nodes"] = str(e)

# Use EditorUtility / GraphEditor - find_node_references for IA_ChangeMesh asset
ia = unreal.load_asset("/Game/Voyager/Inputs/DigitalBoolInputActions/IA_ChangeMesh")
try:
    refs = unreal.BlueprintEditorLibrary.find_node_references(bp, ia)
    result["find_node_references"] = str(refs)[:2000]
except Exception as e:
    result["errors"].append("find_node_references: %s\n%s" % (e, traceback.format_exc()))

# Alternative: KismetSystemLibrary / export text
try:
    # Get all nodes via AssetEditor
    subsystem = unreal.get_engine_subsystem(unreal.AssetEditorSubsystem) if hasattr(unreal, "AssetEditorSubsystem") else None
except Exception as e:
    subsystem = None
    result["errors"].append("AssetEditorSubsystem: %s" % e)

# Try GraphSchema_K2 remove node through undocumented API
# Scan binary still shows InpActEvt - use EditorScriptingUtilities EdGraph?
try:
    import unreal as u
    # UE 5.4+ may have unreal.EdGraphEditingLibrary or similar
    candidates = [x for x in dir(unreal) if "Graph" in x or "Kismet" in x or "Blueprint" in x]
    result["unreal_graphish"] = [c for c in candidates if any(k in c for k in ("Graph", "Node", "Kismet", "Blueprint"))][:80]
except Exception as e:
    result["errors"].append(str(e))

# Try accessing Nodes via _post_load / get_editor_property with capital N through reflection
for g in graphs:
    path = g.get_path_name()
    # FProperty iteration isn't exposed; try both cases via EditorAssetLibrary
    try:
        # Some builds expose: graph.nodes as method
        ns = getattr(g, "nodes", None)
        result.setdefault("getattr_nodes", {})[path] = str(type(ns)) + " " + str(ns)[:100]
    except Exception as e:
        result.setdefault("getattr_nodes", {})[path] = str(e)

# Use BlueprintEditorLibrary.find_event_graph + create_node search in GameInputs
try:
    # get_nodes via Schema - open Documentation
    # In 5.5: unreal.BlueprintEditorLibrary has no get_nodes; use:
    #   unreal.EdGraphLibrary or GraphEditor
    if hasattr(unreal, "EdGraphLibrary"):
        result["has_EdGraphLibrary"] = True
    if hasattr(unreal, "GraphEditor"):
        result["has_GraphEditor"] = dir(unreal.GraphEditor)[:40]
except Exception as e:
    result["errors"].append(str(e))

# Practical approach: use AssetExportTask to export BP as text, edit, reimport - heavy
# Or: replace IA_ChangeMesh InputAction asset with a dead/disabled one - hacky
# Better: clear Enhanced Input binding on the event by removing IMC mappings (DONE)
# AND delete nodes via UBlueprintEditorLibrary::RemoveNode if exists

methods = [x for x in dir(unreal.BlueprintEditorLibrary) if "remov" in x.lower() or "delet" in x.lower() or "node" in x.lower()]
result["bel_node_methods"] = methods

# Try find_graph GameInputs and iterate using EditorUtilityWidget patterns
gi = unreal.BlueprintEditorLibrary.find_graph(bp, "GameInputs")
result["gameinputs"] = str(gi)
if gi:
    # pins on graph object
    for attr in ("get_nodes", "Nodes", "nodes", "schema", "get_schema"):
        try:
            v = getattr(gi, attr)
            result["gi_"+attr] = str(v)[:300]
            if callable(v):
                try:
                    result["gi_"+attr+"_call"] = str(v())[:500]
                except Exception as e:
                    result["gi_"+attr+"_call_err"] = str(e)
        except Exception as e:
            result["gi_"+attr+"_err"] = str(e)

with open(OUT, "w", encoding="utf-8") as f:
    json.dump(result, f, indent=2, ensure_ascii=False)
log("WROTE "+OUT)