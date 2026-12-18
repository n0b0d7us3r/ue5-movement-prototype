# -*- coding: utf-8 -*-
import unreal, json, traceback
OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\probe_animgraph_nodes.json"
R = {"steps": [], "errors": [], "nodes": [], "refs": {}}
BEL = unreal.BlueprintEditorLibrary
abp = unreal.load_asset("/Game/Voyager/Demo/Animations/Soldier/ThirdPerson/AnimBP_PursuerUnarmed")
anim_graph = BEL.find_graph(abp, "AnimGraph")
event_graph = BEL.find_graph(abp, "EventGraph")

# Existing nodes via ObjectIterator
for node in unreal.ObjectIterator(unreal.EdGraphNode):
    path = node.get_path_name()
    if "AnimBP_PursuerUnarmed" not in path:
        continue
    title = ""
    try:
        title = str(BEL.get_node_title(node))
    except Exception:
        title = node.get_class().get_name()
    pins = []
    try:
        for p in BEL.list_all_pins(node):
            pins.append(str(p.get_pin_name()))
    except Exception as e:
        pins = [str(e)]
    R["nodes"].append({"path": path, "class": node.get_class().get_name(), "title": title, "pins": pins})

# Try create_node_from_reference for blend space / sequence
candidates = [
    "BlendSpace Player",
    "BlendSpacePlayer",
    "AnimGraphNode_BlendSpacePlayer",
    "Play Blend Space",
    "Sequence Player",
    "Play Animation",
    "AnimGraphNode_SequencePlayer",
    "Output Pose",
    "Result",
    "Sink",
    "Get Pawn Owner",
    "Try Get Pawn Owner",
    "Get Owning Actor",
    "Get Velocity",
    "VSize",
    "VectorLength",
    "Event Blueprint Update Animation",
    "BlueprintUpdateAnimation",
]
for c in candidates:
    try:
        n = BEL.create_node_from_reference(anim_graph, c, unreal.Vector2D(0, 0))
        R["refs"][c] = n.get_class().get_name() if n else None
        if n:
            # don't leave junk - break pins at least
            for p in BEL.list_all_pins(n):
                try:
                    p.break_pin_links()
                except Exception:
                    pass
    except Exception as e:
        R["refs"][c] = "EXC:"+str(e)

# Also try on event graph
for c in ["Event Blueprint Update Animation", "BlueprintUpdateAnimation", "TryGetPawnOwner", "Try Get Pawn Owner"]:
    try:
        n = BEL.create_node_from_reference(event_graph, c, unreal.Vector2D(0, 100))
        R["refs"]["EG:"+c] = n.get_class().get_name() if n else None
    except Exception as e:
        R["refs"]["EG:"+c] = "EXC:"+str(e)

# AnimGraphNode_BlendSpacePlayer direct construct?
try:
    # schema add node
    R["has_bs_class"] = str(unreal.AnimGraphNode_BlendSpacePlayer.static_class())
except Exception as e:
    R["errors"].append(str(e))

# pin_type for float variable Speed
for t in ["real:double", "real:float", "float", "double", "bool", "struct:/Script/CoreUObject.Vector"]:
    try:
        R.setdefault("types", {})[t] = str(BEL.pin_type_from_text(t))
    except Exception as e:
        R.setdefault("types", {})[t] = str(e)

# Alternative: AnimationAttribute / set preview
json.dump(R, open(OUT,"w",encoding="utf-8"), indent=2)
print("WROTE", OUT, "nodes", len(R["nodes"]))