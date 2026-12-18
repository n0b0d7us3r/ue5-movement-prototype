# -*- coding: utf-8 -*-
"""Deep probe: pursuer graph, movement, AI, nav, PIE-like move test."""
import unreal, json, traceback

OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\diag_pursuer_stuck.json"
R = {"steps": [], "errors": [], "graph": [], "cdo": {}, "level": {}, "nav_test": {}}

def log(m):
    print(m); unreal.log(m); R["steps"].append(m)

BEL = unreal.BlueprintEditorLibrary

def title_of(n):
    try: return str(BEL.get_node_title(n))
    except Exception: return n.get_class().get_name()

def pname(p):
    try: return str(p.get_pin_name())
    except Exception: return "?"

char_bp = unreal.load_asset("/Game/Voyager/Blueprints/Characters/BP_GiantPursuer")
cdo = unreal.get_default_object(char_bp.generated_class())
mc = cdo.get_editor_property("mesh")
mv = cdo.get_editor_property("character_movement")
cap = cdo.get_editor_property("capsule_component")
data = mc.get_editor_property("animation_data")

R["cdo"] = {
    "ai": str(cdo.get_editor_property("ai_controller_class")),
    "auto_possess": str(cdo.get_editor_property("auto_possess_ai")),
    "ctrl_yaw": cdo.get_editor_property("use_controller_rotation_yaw"),
    "speed": mv.get_editor_property("max_walk_speed"),
    "orient": mv.get_editor_property("orient_rotation_to_movement"),
    "desired_rot": mv.get_editor_property("use_controller_desired_rotation"),
    "movement_mode": str(mv.get_editor_property("default_land_movement_mode")),
    "gravity": mv.get_editor_property("gravity_scale"),
    "cap_hh": cap.get_editor_property("capsule_half_height"),
    "cap_r": cap.get_editor_property("capsule_radius"),
    "anim_mode": str(mc.get_editor_property("animation_mode")),
    "anim": data.get_editor_property("anim_to_play").get_path_name() if data.get_editor_property("anim_to_play") else None,
    "rate": data.get_editor_property("saved_play_rate"),
    "mesh_scale": str(mc.get_editor_property("relative_scale3d")),
    "mesh_rot": str(mc.get_editor_property("relative_rotation")),
    "root_scale": str(cdo.get_editor_property("root_component").get_editor_property("relative_scale3d")) if cdo.get_editor_property("root_component") else None,
}
try:
    R["cdo"]["rvo"] = mv.get_editor_property("use_rvo_avoidance")
except Exception as e:
    R["cdo"]["rvo"] = str(e)
try:
    nap = mv.get_editor_property("nav_agent_props")
    R["cdo"]["nav_agent"] = {
        "r": nap.get_editor_property("agent_radius"),
        "h": nap.get_editor_property("agent_height"),
        "can_walk": nap.get_editor_property("can_walk"),
    }
except Exception as e:
    R["cdo"]["nav_agent"] = str(e)

# Graph dump with connections
for node in unreal.ObjectIterator(unreal.EdGraphNode):
    path = node.get_path_name()
    if "BP_GiantPursuer" not in path or "EventGraph" not in path:
        continue
    entry = {"title": title_of(node), "class": node.get_class().get_name(), "path": path, "links": {}}
    for p in BEL.list_all_pins(node):
        try:
            conns = [title_of(cp.get_owning_node()) + "." + pname(cp) for cp in p.list_connected_pins()]
        except Exception:
            conns = []
        if conns:
            entry["links"][pname(p)] = conns
    R["graph"].append(entry)

unreal.EditorLoadingAndSavingUtils.load_map("/Game/Voyager/Demo/Levels/LevelCover")
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
world = unreal.EditorLevelLibrary.get_editor_world()

pursuers = []
player_starts = []
navmeshes = []
for a in eas.get_all_level_actors():
    lbl = a.get_actor_label()
    cn = a.get_class().get_name()
    if "GiantPursuer" in lbl or "GiantPursuer" in cn:
        pursuers.append({
            "label": lbl, "class": cn,
            "loc": str(a.get_actor_location()),
            "scale": str(a.get_actor_scale3d()),
            "rot": str(a.get_actor_rotation()),
        })
        # Try get controller / movement at editor time
        try:
            pursuers[-1]["controller"] = str(a.get_controller()) if hasattr(a, "get_controller") else None
        except Exception as e:
            pursuers[-1]["controller"] = str(e)
        try:
            cm = a.get_editor_property("character_movement")
            pursuers[-1]["actor_speed"] = cm.get_editor_property("max_walk_speed")
            pursuers[-1]["actor_mode"] = str(cm.get_editor_property("movement_mode"))
        except Exception as e:
            pursuers[-1]["cm_err"] = str(e)
    if cn == "PlayerStart":
        player_starts.append(str(a.get_actor_location()))
    if cn == "RecastNavMesh":
        navmeshes.append({
            "label": lbl,
            "r": a.get_editor_property("agent_radius"),
            "h": a.get_editor_property("agent_height"),
            "loc": str(a.get_actor_location()),
        })

R["level"] = {"pursuers": pursuers, "player_starts": player_starts, "nav": navmeshes}

# Nav projection test at pursuer / player start
navsys = unreal.NavigationSystemV1.get_navigation_system(world)
R["nav_test"]["navsys"] = str(navsys)
if navsys and pursuers:
    # parse loc from last pursuer - use actor
    for a in eas.get_all_level_actors():
        if a.get_actor_label() == "BP_GiantPursuer":
            loc = a.get_actor_location()
            # project point
            try:
                # get_random_point / project_point_to_navigation
                ok = unreal.NavigationSystemV1.get_path_cost(world, loc, loc)
                R["nav_test"]["path_cost_self"] = str(ok)
            except Exception as e:
                R["nav_test"]["path_cost_err"] = str(e)
            try:
                projected = unreal.NavigationSystemV1.project_point_to_navigation(world, loc, None, None, unreal.Vector(500, 500, 500))
                R["nav_test"]["project_pursuer"] = str(projected)
            except Exception as e:
                R["nav_test"]["project_err"] = str(e)
            if player_starts:
                # find path to player start
                ps = None
                for b in eas.get_all_level_actors():
                    if b.get_class().get_name() == "PlayerStart":
                        ps = b.get_actor_location()
                        break
                if ps:
                    try:
                        # NavigationPath
                        path = unreal.NavigationSystemV1.find_path_to_location_synchronously(world, loc, ps)
                        R["nav_test"]["path_to_ps"] = {
                            "valid": path.is_valid() if path else None,
                            "partial": path.is_partial() if path else None,
                            "points": path.get_path_points() if path and hasattr(path, "get_path_points") else str(path),
                        }
                    except Exception as e:
                        R["nav_test"]["find_path_err"] = traceback.format_exc()
            break

# Check if AddMovementInput still exists / SimpleMove wiring complete
R["has_simple_move"] = any("SimpleMove" in g["title"].replace(" ", "") or "Simple Move" in g["title"] for g in R["graph"])
R["has_add_move"] = any("AddMovementInput" in g["title"].replace(" ", "") or "Add Movement" in g["title"] for g in R["graph"])

json.dump(R, open(OUT, "w", encoding="utf-8"), indent=2)
log("WROTE "+OUT)