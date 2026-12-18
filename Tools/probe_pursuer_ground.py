# -*- coding: utf-8 -*-
import unreal, json, traceback

OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\fix_pursuer_ground.json"
R = {"hero": {}, "pursuer": {}, "nav": [], "steps": [], "errors": []}
def log(m):
    print(m); unreal.log(m); R["steps"].append(m)

def dump_char(path, key):
    bp = unreal.load_asset(path)
    cdo = unreal.get_default_object(bp.generated_class())
    mc = cdo.get_editor_property("mesh")
    cap = cdo.get_editor_property("capsule_component")
    info = {
        "class": bp.generated_class().get_name(),
        "actor_scale": str(cdo.get_actor_scale3d()) if hasattr(cdo, "get_actor_scale3d") else None,
    }
    if mc:
        info["mesh"] = mc.get_editor_property("skeletal_mesh").get_path_name() if mc.get_editor_property("skeletal_mesh") else None
        info["mesh_loc"] = str(mc.get_editor_property("relative_location"))
        info["mesh_rot"] = str(mc.get_editor_property("relative_rotation"))
        info["mesh_scale"] = str(mc.get_editor_property("relative_scale3d"))
        try:
            info["anim"] = str(mc.get_editor_property("anim_class"))
        except Exception as e:
            info["anim"] = str(e)
    if cap:
        info["cap_hh"] = cap.get_editor_property("capsule_half_height")
        info["cap_r"] = cap.get_editor_property("capsule_radius")
    R[key] = info
    log("%s %s" % (key, info))

dump_char("/Game/Voyager/Blueprints/Characters/ChildActors/BP_MainCharCover_UE4M", "hero")
dump_char("/Game/Voyager/Blueprints/Characters/BP_GiantPursuer", "pursuer")
dump_char("/Game/Voyager/Blueprints/Characters/BP_MainCharCoverParent", "parent")

# Load level, inspect nav + pursuer actor
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Voyager/Demo/Levels/LevelCover")
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
for a in eas.get_all_level_actors():
    cn = a.get_class().get_name()
    lbl = a.get_actor_label()
    if "Nav" in cn or "Nav" in lbl or "Recast" in cn:
        entry = {"label": lbl, "class": cn, "loc": str(a.get_actor_location()), "scale": str(a.get_actor_scale3d())}
        # try agent props on RecastNavMesh
        for prop in ("agent_radius", "agent_height", "agent_max_slope", "agent_max_step_height", "cell_size", "cell_height",
                     "AgentRadius", "AgentHeight"):
            try:
                entry[prop] = a.get_editor_property(prop)
            except Exception:
                pass
        R["nav"].append(entry)
    if "GiantPursuer" in lbl or "GiantPursuer" in cn:
        R["pursuer_actor"] = {
            "label": lbl, "class": cn,
            "loc": str(a.get_actor_location()),
            "rot": str(a.get_actor_rotation()),
            "scale": str(a.get_actor_scale3d()),
        }

json.dump(R, open(OUT, "w", encoding="utf-8"), indent=2)
log("WROTE "+OUT)