# -*- coding: utf-8 -*-
"""Rebuild RecastNavMesh to match SupportedAgents; verify pursuer still standing."""
import unreal
import json
import traceback

OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\fix_nav_rebuild_result.json"
R = {"steps": [], "errors": [], "verify": {}, "nav_warnings": []}

def log(m):
    print(m); unreal.log(m); R["steps"].append(m)

BEL = unreal.BlueprintEditorLibrary

# Verify pursuer CDO still standing
char_bp = unreal.load_asset("/Game/Voyager/Blueprints/Characters/BP_GiantPursuer")
char_cdo = unreal.get_default_object(char_bp.generated_class())
mc = char_cdo.get_editor_property("mesh")
cap = char_cdo.get_editor_property("capsule_component")
rot = mc.get_editor_property("relative_rotation")
R["verify"]["mesh_rot"] = {"pitch": float(rot.pitch), "yaw": float(rot.yaw), "roll": float(rot.roll)}
R["verify"]["mesh_scale"] = str(mc.get_editor_property("relative_scale3d"))
R["verify"]["cap"] = [float(cap.get_editor_property("capsule_half_height")), float(cap.get_editor_property("capsule_radius"))]
log("Pursuer CDO rot=%s" % R["verify"]["mesh_rot"])

unreal.EditorLoadingAndSavingUtils.load_map("/Game/Voyager/Demo/Levels/LevelCover")
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
world = unreal.EditorLevelLibrary.get_editor_world()

# Destroy all RecastNavMesh actors (invalid agent types from prior AgentRadius edits)
destroyed = 0
for a in list(eas.get_all_level_actors()):
    if a.get_class().get_name() == "RecastNavMesh":
        log("Destroying %s r=%s h=%s" % (
            a.get_actor_label(),
            a.get_editor_property("agent_radius"),
            a.get_editor_property("agent_height")))
        eas.destroy_actor(a)
        destroyed += 1
R["verify"]["destroyed_nav"] = destroyed

# Ensure NavMeshBoundsVolume exists
has_bounds = False
for a in eas.get_all_level_actors():
    if "NavMeshBounds" in a.get_class().get_name() or "NavMeshBounds" in a.get_actor_label():
        has_bounds = True
        log("Bounds: %s loc=%s scale=%s" % (a.get_actor_label(), a.get_actor_location(), a.get_actor_scale3d()))
R["verify"]["has_bounds"] = has_bounds

# Try editor build navigation
built = False
try:
    if hasattr(unreal, "EditorBuildUtils"):
        ok = unreal.EditorBuildUtils.editor_build(world, "Navigation")
        log("EditorBuildUtils.editor_build Navigation -> %s" % ok)
        built = bool(ok)
    else:
        log("No EditorBuildUtils in unreal module")
except Exception as e:
    R["errors"].append("EditorBuildUtils: %s" % e)

# Console command fallback
try:
    unreal.SystemLibrary.execute_console_command(world, "RebuildNavigation")
    log("Console RebuildNavigation issued")
except Exception as e:
    R["errors"].append("console: %s" % e)

# NavigationSystem methods
try:
    navsys = unreal.NavigationSystemV1.get_navigation_system(world)
    if navsys:
        R["verify"]["navsys"] = navsys.get_class().get_name()
        for name in dir(navsys):
            if "build" in name.lower() or "rebuild" in name.lower() or "supported" in name.lower():
                R.setdefault("navsys_methods", []).append(name)
        for meth in ("rebuild_all", "build", "cancel_build"):
            fn = getattr(navsys, meth, None)
            if callable(fn):
                try:
                    fn()
                    log("navsys.%s() OK" % meth)
                    built = True
                except Exception as e:
                    R["errors"].append("navsys.%s: %s" % (meth, e))
except Exception:
    R["errors"].append(traceback.format_exc())

# Spawn RecastNavMesh if missing after destroy
still = [a for a in eas.get_all_level_actors() if a.get_class().get_name() == "RecastNavMesh"]
if not still:
    try:
        # Prefer engine class
        cls = unreal.load_class(None, "/Script/NavigationSystem.RecastNavMesh")
        if not cls:
            cls = unreal.RecastNavMesh.static_class() if hasattr(unreal, "RecastNavMesh") else None
        if cls:
            nm = eas.spawn_actor_from_class(cls, unreal.Vector(0, 0, 0))
            if nm:
                log("Spawned fresh RecastNavMesh label=%s r=%s h=%s" % (
                    nm.get_actor_label(),
                    nm.get_editor_property("agent_radius"),
                    nm.get_editor_property("agent_height")))
                still = [nm]
            else:
                R["errors"].append("spawn RecastNavMesh returned None")
        else:
            R["errors"].append("RecastNavMesh class not found")
    except Exception:
        R["errors"].append("spawn Recast:\n" + traceback.format_exc())

# Tick / flush
try:
    unreal.EditorLevelLibrary.editor_invalidate_viewports()
except Exception:
    pass

# Readback nav
nav_info = []
for a in eas.get_all_level_actors():
    if a.get_class().get_name() == "RecastNavMesh":
        info = {
            "label": a.get_actor_label(),
            "r": a.get_editor_property("agent_radius"),
            "h": a.get_editor_property("agent_height"),
        }
        nav_info.append(info)
        log("Nav present %s" % info)
R["verify"]["nav"] = nav_info

# Confirm pursuer actor still in level and upright-ish
pursuers = []
for a in eas.get_all_level_actors():
    if "GiantPursuer" in a.get_actor_label():
        pursuers.append({
            "label": a.get_actor_label(),
            "loc": str(a.get_actor_location()),
            "rot": str(a.get_actor_rotation()),
            "scale": str(a.get_actor_scale3d()),
        })
R["verify"]["pursuers"] = pursuers
log("Pursuers in level: %s" % pursuers)

try:
    unreal.EditorLevelLibrary.save_current_level()
    log("Level saved")
except Exception as e:
    R["errors"].append("save level: %s" % e)
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
log("Packages saved")

standing = abs(R["verify"]["mesh_rot"]["pitch"]) < 1.0
nav_ok = len(R["verify"].get("nav", [])) > 0
R["pass"] = standing and nav_ok
R["verify"]["standing_ok"] = standing
R["verify"]["nav_ok"] = nav_ok
log("PASS=%s standing=%s nav_ok=%s" % (R["pass"], standing, nav_ok))

json.dump(R, open(OUT, "w", encoding="utf-8"), indent=2)
log("WROTE " + OUT)