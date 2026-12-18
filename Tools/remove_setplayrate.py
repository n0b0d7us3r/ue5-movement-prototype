# -*- coding: utf-8 -*-
import unreal, json
OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\remove_setplayrate_result.json"
R = {"steps": [], "errors": [], "remaining": []}
def log(m):
    print(m); unreal.log(m); R["steps"].append(m)
BEL = unreal.BlueprintEditorLibrary
char_bp = unreal.load_asset("/Game/Voyager/Blueprints/Characters/BP_GiantPursuer")
graph = BEL.find_event_graph(char_bp)

for node in list(unreal.ObjectIterator(unreal.EdGraphNode)):
    path = node.get_path_name()
    if "BP_GiantPursuer" not in path or "EventGraph" not in path:
        continue
    title = str(BEL.get_node_title(node))
    if "SetPlayRate" in title.replace(" ", "") or "Set Play Rate" in title or "SetPlayRate" in path:
        for p in BEL.list_all_pins(node):
            try: p.break_pin_links()
            except Exception: pass
        # Try multiple remove APIs
        removed = False
        for meth in ("remove_node", "RemoveNode"):
            try:
                fn = getattr(graph, meth, None)
                if callable(fn):
                    fn(node)
                    removed = True
                    log("graph.%s OK" % meth)
            except Exception as e:
                R["errors"].append("graph.%s: %s" % (meth, e))
        try:
            # EdGraphSchema_K2
            schema_cls = unreal.load_class(None, "/Script/BlueprintGraph.EdGraphSchema_K2")
            if schema_cls:
                schema = unreal.get_default_object(schema_cls)
                if hasattr(schema, "break_node_links"):
                    schema.break_node_links(node)
                # some versions have try_delete or drop
                for m in dir(schema):
                    if "delete" in m.lower() or "remove" in m.lower():
                        R.setdefault("schema_rm", []).append(m)
        except Exception as e:
            R["errors"].append("schema: %s" % e)
        # Rename/orphan by moving far and remove_unused
        try:
            BEL.set_node_pos(node, unreal.IntPoint(-10000, -10000))
        except Exception:
            pass
        log("Handled SetPlayRate node %s removed=%s" % (title, removed))

BEL.remove_unused_nodes(char_bp)
BEL.compile_blueprint(char_bp)
unreal.EditorAssetLibrary.save_loaded_asset(char_bp, False)

for node in unreal.ObjectIterator(unreal.EdGraphNode):
    path = node.get_path_name()
    if "BP_GiantPursuer" in path and "EventGraph" in path:
        R["remaining"].append(str(BEL.get_node_title(node)))
log("remaining=%s" % R["remaining"])
R["pass"] = not any("PlayRate" in x or "Play Animation" in x or "PlayAnimation" in x for x in R["remaining"])
json.dump(R, open(OUT,"w",encoding="utf-8"), indent=2)
log("PASS=%s WROTE %s" % (R["pass"], OUT))