# -*- coding: utf-8 -*-
import unreal, json
OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\probe_pursuer_move.json"
R = {"steps": [], "errors": [], "hero": {}, "pursuer": {}, "graph": [], "anims": []}
def log(m):
    print(m); unreal.log(m); R["steps"].append(m)

BEL = unreal.BlueprintEditorLibrary

def dump_char(path, key):
    bp = unreal.load_asset(path)
    cdo = unreal.get_default_object(bp.generated_class())
    mc = cdo.get_editor_property("mesh")
    mv = cdo.get_editor_property("character_movement")
    info = {
        "ai": str(cdo.get_editor_property("ai_controller_class")),
        "auto_possess": str(cdo.get_editor_property("auto_possess_ai")),
    }
    if mc:
        sm = mc.get_editor_property("skeletal_mesh")
        info["mesh"] = sm.get_path_name() if sm else None
        info["anim"] = str(mc.get_editor_property("anim_class"))
        info["mesh_scale"] = str(mc.get_editor_property("relative_scale3d"))
        info["mesh_rot"] = str(mc.get_editor_property("relative_rotation"))
    if mv:
        for p in ("max_walk_speed", "max_acceleration", "braking_deceleration_walking",
                  "gravity_scale", "default_land_movement_mode", "movement_mode",
                  "orient_rotation_to_movement", "use_controller_desired_rotation",
                  "nav_agent_props"):
            try:
                info[p] = str(mv.get_editor_property(p))
            except Exception as e:
                info[p] = "ERR:%s" % e
    # Character rotation
    for p in ("use_controller_rotation_yaw", "use_controller_rotation_pitch", "use_controller_rotation_roll"):
        try:
            info[p] = cdo.get_editor_property(p)
        except Exception as e:
            info[p] = str(e)
    R[key] = info
    log("%s %s" % (key, info))

dump_char("/Game/Voyager/Blueprints/Characters/ChildActors/BP_MainCharCover_UE4M", "hero")
dump_char("/Game/Voyager/Blueprints/Characters/BP_GiantPursuer", "pursuer")
dump_char("/Game/Voyager/Blueprints/Characters/BP_MainCharCoverParent", "parent")

# Event graph nodes on pursuer
char_bp = unreal.load_asset("/Game/Voyager/Blueprints/Characters/BP_GiantPursuer")
graph = BEL.find_event_graph(char_bp)
nodes = BEL.get_graph_nodes(graph) if hasattr(BEL, "get_graph_nodes") else []
if not nodes:
    try:
        nodes = graph.get_editor_property("nodes")
    except Exception as e:
        R["errors"].append("nodes: %s" % e)
        nodes = []
for n in nodes:
    try:
        title = n.get_node_title(unreal.NodeTitleType.FULL_TITLE) if hasattr(n, "get_node_title") else str(n)
    except Exception:
        title = n.get_class().get_name()
    R["graph"].append({"class": n.get_class().get_name(), "title": str(title)})
log("graph nodes=%d" % len(R["graph"]))

# Search anim blueprints
regs = [
    "/Game/Voyager/Demo/Animations",
    "/Game/Voyager",
    "/Game",
]
seen = set()
for root in regs:
    try:
        assets = unreal.EditorAssetLibrary.list_assets(root, True, False)
    except Exception:
        continue
    for a in assets:
        if "AnimBP" in a or "ABP_" in a or "AnimBlueprint" in a:
            if a not in seen:
                seen.add(a)
                R["anims"].append(a)
log("anims found=%d" % len(R["anims"]))

json.dump(R, open(OUT, "w", encoding="utf-8"), indent=2)
log("WROTE "+OUT)