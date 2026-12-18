# -*- coding: utf-8 -*-
"""Stand pursuer upright and keep nav agent / capsule matched.

Root cause of lying: unreal.Rotator(0, -90, 0) is (roll, pitch, yaw) -> pitch=-90.
Fix: copy hero RelativeRotation, or Rotator(pitch=0, yaw=-90, roll=0).

Nav errors: 1.5x capsule/agent mismatch. Keep capsule = hero (default Recast
AgentRadius), scale only the skeletal mesh to 1.5 and adjust mesh Z.
"""
import unreal
import json
import traceback

OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\fix_pursuer_stand_nav_result.json"
R = {"steps": [], "errors": [], "verify": {}}


def log(m):
    print(m)
    unreal.log(m)
    R["steps"].append(m)


BEL = unreal.BlueprintEditorLibrary

char_bp = unreal.load_asset("/Game/Voyager/Blueprints/Characters/BP_GiantPursuer")
hero_bp = unreal.load_asset("/Game/Voyager/Blueprints/Characters/ChildActors/BP_MainCharCover_UE4M")
hero_cdo = unreal.get_default_object(hero_bp.generated_class())
char_cdo = unreal.get_default_object(char_bp.generated_class())

hero_mesh = hero_cdo.get_editor_property("mesh")
hero_cap = hero_cdo.get_editor_property("capsule_component")
mc = char_cdo.get_editor_property("mesh")
cap = char_cdo.get_editor_property("capsule_component")
root = char_cdo.get_editor_property("root_component")

hh = float(hero_cap.get_editor_property("capsule_half_height"))
rr = float(hero_cap.get_editor_property("capsule_radius"))
hero_rot = hero_mesh.get_editor_property("relative_rotation")
hero_loc = hero_mesh.get_editor_property("relative_location")
log("Hero capsule hh=%s r=%s mesh_rot=%s mesh_loc=%s" % (hh, rr, hero_rot, hero_loc))

# 1) Capsule = hero (matches default Recast AgentRadius ~35)
cap.set_editor_property("capsule_half_height", hh)
cap.set_editor_property("capsule_radius", rr)

# 2) Actor/root scale 1.0 — size via mesh only (avoids nav agent resize)
if root:
    root.set_editor_property("relative_scale3d", unreal.Vector(1.0, 1.0, 1.0))
try:
    char_cdo.set_actor_scale3d(unreal.Vector(1.0, 1.0, 1.0))
except Exception as e:
    R["errors"].append("actor scale: %s" % e)

# 3) Mesh standing: COPY hero rotation (do not construct Rotator positionally)
mesh_scale = 1.5
mesh_z = float(hero_loc.z) * mesh_scale
standing_rot = unreal.Rotator(pitch=float(hero_rot.pitch), yaw=float(hero_rot.yaw), roll=float(hero_rot.roll))
mc.set_editor_property("relative_rotation", standing_rot)
mc.set_editor_property("relative_rotation", hero_rot)
mc.set_editor_property("relative_location", unreal.Vector(float(hero_loc.x), float(hero_loc.y), mesh_z))
mc.set_editor_property("relative_scale3d", unreal.Vector(mesh_scale, mesh_scale, mesh_scale))

mesh_asset = unreal.load_asset("/Game/Voyager/Demo/Meshes/UE4_Mannequin/SK_MannequinCover")
if mesh_asset:
    mc.set_editor_property("skeletal_mesh", mesh_asset)
anim = unreal.load_asset("/Game/Voyager/Demo/Animations/Soldier/AnimBP_Soldier")
if anim:
    try:
        mc.set_editor_property("anim_class", anim.generated_class())
    except Exception as e:
        R["errors"].append("anim: %s" % e)

log("After mesh set rot=%s loc=%s scale=%s" % (
    mc.get_editor_property("relative_rotation"),
    mc.get_editor_property("relative_location"),
    mc.get_editor_property("relative_scale3d")))

char_cdo.set_editor_property("ai_controller_class", unreal.AIController.static_class())
char_cdo.set_editor_property("auto_possess_ai", unreal.AutoPossessAI.PLACED_IN_WORLD_OR_SPAWNED)
mv = char_cdo.get_editor_property("character_movement")
if mv:
    mv.set_editor_property("max_walk_speed", 450.0)
    try:
        props = mv.get_editor_property("nav_agent_props")
        props.set_editor_property("agent_radius", rr)
        props.set_editor_property("agent_height", hh * 2.0)
        mv.set_editor_property("nav_agent_props", props)
        log("NavAgentProps r=%s h=%s" % (rr, hh * 2.0))
    except Exception as e:
        R["errors"].append("nav_agent_props: %s" % e)

BEL.compile_blueprint(char_bp)
unreal.EditorAssetLibrary.save_loaded_asset(char_bp, False)
log("Saved BP_GiantPursuer")

# 4) Level: leave Recast at SupportedAgents defaults (do NOT set AgentRadius on instance)
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Voyager/Demo/Levels/LevelCover")
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
navmesh = None
for a in eas.get_all_level_actors():
    if a.get_class().get_name() == "RecastNavMesh":
        navmesh = a
        break

if navmesh:
    try:
        world = unreal.EditorLevelLibrary.get_editor_world()
        navsys = unreal.NavigationSystemV1.get_navigation_system(world)
        if navsys:
            cfg = unreal.NavDataConfig()
            cfg.set_editor_property("name", "Default")
            cfg.set_editor_property("agent_radius", 35.0)
            cfg.set_editor_property("agent_height", 170.0)
            try:
                cfg.set_editor_property("default_query_extent", unreal.Vector(50.0, 50.0, 250.0))
            except Exception:
                pass
            try:
                navsys.override_supported_agents([cfg])
                log("override_supported_agents Default r=35 h=170")
            except Exception as e:
                R["errors"].append("override_supported_agents: %s" % e)
            for meth in ("rebuild_all", "build", "build_static"):
                try:
                    fn = getattr(navsys, meth, None)
                    if callable(fn):
                        fn()
                        log("navsys.%s() OK" % meth)
                        break
                except Exception as e:
                    R["errors"].append("navsys.%s: %s" % (meth, e))
    except Exception:
        R["errors"].append("navsys setup:\n" + traceback.format_exc())

    R["verify"]["nav_r"] = navmesh.get_editor_property("agent_radius")
    R["verify"]["nav_h"] = navmesh.get_editor_property("agent_height")
    log("RecastNavMesh readback r=%s h=%s" % (R["verify"]["nav_r"], R["verify"]["nav_h"]))
else:
    R["errors"].append("RecastNavMesh not found")

# 5) Respawn pursuer on ground near PlayerStart
for a in list(eas.get_all_level_actors()):
    if "GiantPursuer" in a.get_actor_label():
        eas.destroy_actor(a)
        log("Removed old pursuer")

ps_loc = unreal.Vector(255.0, -2140.0, 134.0)
ps_rot = unreal.Rotator(pitch=0.0, yaw=0.0, roll=0.0)
for a in eas.get_all_level_actors():
    if a.get_class().get_name() == "PlayerStart":
        ps_loc = a.get_actor_location()
        ps_rot = a.get_actor_rotation()
        break

xy = unreal.Vector(ps_loc.x + 500.0, ps_loc.y + 400.0, ps_loc.z + 800.0)
actor = eas.spawn_actor_from_class(char_bp.generated_class(), xy)
if not actor:
    R["errors"].append("spawn failed")
else:
    actor.set_actor_label("BP_GiantPursuer")
    actor.set_actor_scale3d(unreal.Vector(1.0, 1.0, 1.0))

    world = unreal.EditorLevelLibrary.get_editor_world()
    start = unreal.Vector(xy.x, xy.y, xy.z)
    end = unreal.Vector(xy.x, xy.y, xy.z - 8000.0)
    hit = unreal.SystemLibrary.line_trace_single(
        world, start, end,
        unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
        True, [], unreal.DrawDebugTrace.NONE, True,
    )
    ground_z = float(ps_loc.z)
    try:
        loc = None
        for attr in ("impact_point", "location"):
            try:
                v = hit.get_editor_property(attr) if hasattr(hit, "get_editor_property") else getattr(hit, attr, None)
                if v is not None:
                    loc = v
                    break
            except Exception:
                try:
                    loc = getattr(hit, attr)
                    break
                except Exception:
                    pass
        t = None
        try:
            t = hit.get_editor_property("time")
        except Exception:
            t = getattr(hit, "time", None)
        if loc is not None and (t is None or float(t) < 1.0):
            ground_z = float(loc.z)
            log("Trace hit ground_z=%s time=%s" % (ground_z, t))
        else:
            log("Trace weak hit time=%s loc=%s; using PlayerStart Z" % (t, loc))
    except Exception as e:
        R["errors"].append("trace parse: %s" % e)

    final = unreal.Vector(xy.x, xy.y, ground_z + hh + 2.0)
    actor.set_actor_location(final, False, True)
    try:
        actor.set_actor_rotation(unreal.Rotator(pitch=0.0, yaw=float(ps_rot.yaw) + 180.0, roll=0.0), False)
    except Exception:
        pass
    log("Placed pursuer at %s scale=%s" % (final, actor.get_actor_scale3d()))
    R["verify"]["spawn"] = {"x": final.x, "y": final.y, "z": final.z}
    R["verify"]["actor_scale"] = str(actor.get_actor_scale3d())

try:
    unreal.EditorLevelLibrary.save_current_level()
except Exception as e:
    R["errors"].append(str(e))
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
BEL.compile_blueprint(char_bp)
unreal.EditorAssetLibrary.save_loaded_asset(char_bp, False)

char_cdo = unreal.get_default_object(char_bp.generated_class())
mc = char_cdo.get_editor_property("mesh")
cap = char_cdo.get_editor_property("capsule_component")
rot = mc.get_editor_property("relative_rotation")
R["verify"]["cdo_mesh_rot"] = {"pitch": rot.pitch, "yaw": rot.yaw, "roll": rot.roll}
R["verify"]["cdo_mesh_loc"] = str(mc.get_editor_property("relative_location"))
R["verify"]["cdo_mesh_scale"] = str(mc.get_editor_property("relative_scale3d"))
R["verify"]["cdo_cap"] = [
    cap.get_editor_property("capsule_half_height"),
    cap.get_editor_property("capsule_radius"),
]
ok_stand = abs(float(rot.pitch)) < 1.0 and abs(float(rot.yaw) + 90.0) < 1.0
R["verify"]["standing_ok"] = ok_stand
R["pass"] = bool(ok_stand)
log("VERIFY standing_ok=%s rot=%s" % (ok_stand, R["verify"]["cdo_mesh_rot"]))

json.dump(R, open(OUT, "w", encoding="utf-8"), indent=2)
log("WROTE " + OUT)