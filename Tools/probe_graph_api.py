# -*- coding: utf-8 -*-
import unreal, json
OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\probe_graph_api.json"
R = {"methods": [], "events": [], "errors": []}
BEL = unreal.BlueprintEditorLibrary
char_bp = unreal.load_asset("/Game/Voyager/Blueprints/Characters/BP_GiantPursuer")
for name in sorted(dir(BEL)):
    if any(k in name.lower() for k in ("node", "graph", "event", "pin", "variable", "member", "clear", "remove", "delete")):
        R["methods"].append(name)
try:
    for e in BEL.list_events(char_bp):
        R["events"].append(str(e))
except Exception as e:
    R["errors"].append(str(e))
# Ubergraph pages
try:
    graphs = BEL.get_all_graphs(char_bp) if hasattr(BEL, "get_all_graphs") else None
    R["graphs"] = str(graphs)
except Exception as e:
    R["errors"].append("graphs:"+str(e))
json.dump(R, open(OUT,"w",encoding="utf-8"), indent=2)
print("WROTE", OUT, "methods", len(R["methods"]))