# -*- coding: utf-8 -*-
"""Fix giant pursuer orientation (was pitch=-90 lying down) and nav agent size."""
import unreal
import json
import traceback

OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\fix_pursuer_fix_result.json"
R = {"steps": [], "errors": [], "verify": {}}
def log(m):
    print(m); unreal.log(m); R["steps"].append(m)

BEL = unreal.BlueprintEditorLibrary
char_bp = unreal.load_asset("/Game/Voyager/Blueprints/Characters/BP_GiantPursuer")
hero_bp = unreal.load_asset("/Game/Voyager/Blueprints/Characters/ChildActors/BP_MainCharCover_UE4M")
hero_cdo = unreal.get_default_object(hero_bp.generated_class())
char_cdo = unreal.get_default_object(char_bp.generated_class())

hero_mesh = hero_cdo.get_editor_property("mesh")
hero_cap = hero_cdo.get_editor_property("capsule_component")
mc = char_cdo.get_editor_property("mesh")
cap = char_cdo.get_editor_property("capsule_component")

# 1) Match hero capsule + mesh transform exactly (standing mannequin)
hh = float(hero_cap.get_editor_property("capsule_half_height"))  # ~85
rr = float(hero_cap.get_editor_property("capsule_radius"))      # ~35
cap.set_editor_property("capsule_half_height", hh)
cap.set_editor_property("capsule_radius", rr)
log("Capsule reset to hero hh=%s r=%s" % (hh, rr))

# Mesh: copy hero loc/rot, scale 1.0 on mesh (size via actor scale)
mc.set_editor_property("relative_location", hero_mesh.get_editor_property("relative_location"))
mc.set_editor_property("relative_rotation", unreal.Rotator(0.0, -90.0, 0.0))  # standing: pitch 0, yaw -90
mc.set_editor_property("relative_scale3d", unreal.Vector(1.0, 1.0, 1.0))
mesh_asset = unreal.load_asset("/Game/Voyager/Demo/Meshes/UE4_Mannequin/SK_MannequinCover")
if mesh_asset:
    mc.set_editor_property("skeletal_mesh", mesh_asset)
anim = unreal.load_asset("/Game/Voyager/Demo/Animations/Soldier/AnimBP_Soldier")
if anim:
    try:
        mc.set_editor_property("anim_class", anim.generated_class())
    except Exception as e:
        R["errors"].append("anim: %s" % e)
log("Mesh standing: loc=%s rot=%s scale=1" % (
    mc.get_editor_property("relative_location"),
    mc.get_editor_property("relative_rotation")))

# 2) Default actor scale 1.5 on CDO (makes whole pawn 1.5x including capsule)
try:
    # Character CDO may use RootComponent scale
    root = char_cdo.get_editor_property("root_component")
    if root:
        root.set_editor_property("relative_scale3d", unreal.Vector(1.5, 1.5, 1.5))
        log("Root scale 1.5")
except Exception as e:
    R["errors"].append("root scale: %s" % e)

# Also set via set_actor_scale3d if available
try:
    char_cdo.set_actor_scale3d(unreal.Vector(1.5, 1.5, 1.5))
    log("CDO actor scale 1.5")
except Exception as e:
    R["errors"].append("actor scale: %s" % e)

char_cdo.set_editor_property("ai_controller_class", unreal.AIController.static_class())
char_cdo.set_editor_property("auto_possess_ai", unreal.AutoPossessAI.PLACED_IN_WORLD_OR_SPAWNED)
mv = char_cdo.get_editor_property("character_movement")
if mv:
    # walk speed in local space; with 1.5 scale still ok
    mv.set_editor_property("max_walk_speed", 450.0)

BEL.compile_blueprint(char_bp)
unreal.EditorAssetLibrary.save_loaded_asset(char_bp, False)
log("Saved BP_GiantPursuer")

# 3) Fix RecastNavMesh agent to fit 1.5x capsule (~52.5 radius, ~255 height)
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Voyager/Demo/Levels/LevelCover")
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
navmesh = None
for a in eas.get_all_level_actors():
    if a.get_class().get_name() == "RecastNavMesh":
        navmesh = a
        break

if navmesh:
    # 1.5 * hero radius 35 = 52.5; use 56 with margin
    # 1.5 * hero height ~170 = 255; agent_height is full height
    navmesh.set_editor_property("agent_radius", 56.0)
    navmesh.set_editor_property("agent_height", 260.0)
    try:
        navmesh.set_editor_property("agent_max_step_height", 45.0)
    except Exception:
        pass
    log("RecastNavMesh agent_radius=56 agent_height=260")
    R["nav_before_rebuild"] = {
        "r": navmesh.get_editor_property("agent_radius"),
        "h": navmesh.get_editor_property("agent_height"),
    }
else:
    R["errors"].append("RecastNavMesh not found")

# Rebuild navigation
try:
    world = unreal.EditorLevelLibrary.get_editor_world()
    navsys = unreal.NavigationSystemV1.get_navigation_system(world)
    if navsys:
        # build
        try:
            unreal.NavigationSystemV1.build(world)
            log("NavigationSystemV1.build(world) OK")
        except Exception as e1:
            try:
                navsys.build()
                log("navsys.build() OK")
            except Exception as e2:
                # Alternative API
                try:
                    unreal.EditorLevelLibrary.editor_invalidate_viewports()
                except Exception:
                    pass
                R["errors"].append("nav rebuild: %s | %s" % (e1, e2))
    else:
        R["errors"].append("no navsys")
except Exception:
    R["errors"].append("nav rebuild:\n" + traceback.format_exc())

# 4) Respawn pursuer on ground: trace / place at PlayerStart + offset, Z = ground + scaled half-height
for a in list(eas.get_all_level_actors()):
    if "GiantPursuer" in a.get_actor_label():
        eas.destroy_actor(a)
        log("Removed old pursuer")

ps_loc = unreal.Vector(255.0, -2140.0, 134.0)
ps_rot = unreal.Rotator(0, 0, 0)
for a in eas.get_all_level_actors():
    if a.get_class().get_name() == "PlayerStart":
        ps_loc = a.get_actor_location()
        ps_rot = a.get_actor_rotation()
        break

# Spawn XY near player; Z high then snap
xy = unreal.Vector(ps_loc.x + 500.0, ps_loc.y + 400.0, ps_loc.z + 500.0)
actor = eas.spawn_actor_from_class(char_bp.generated_class(), xy)
if not actor:
    R["errors"].append("spawn failed")
else:
    actor.set_actor_label("BP_GiantPursuer")
    actor.set_actor_scale3d(unreal.Vector(1.5, 1.5, 1.5))
    # Line trace down to floor
    world = unreal.EditorLevelLibrary.get_editor_world()
    start = unreal.Vector(xy.x, xy.y, xy.z)
    end = unreal.Vector(xy.x, xy.y, xy.z - 5000.0)
    hit = unreal.SystemLibrary.line_trace_single(
        world, start, end,
        unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
        True, [], unreal.DrawDebugTrace.NONE, True
    )
    # line_trace_single returns HitResult differently in versions - try unpack
    ground_z = ps_loc.z
    try:
        # In UE5 Python, often returns (bool, hit_result) or HitResult with blocking_hit
        if isinstance(hit, (list, tuple)) and len(hit) >= 2:
            ok, hr = hit[0], hit[1]
            if ok:
                ground_z = hr.location.z
        else:
            # HitResult object
            if getattr(hit, "blocking_hit", False) or getattr(hit, "b_blocking_hit", False):
                ground_z = hit.location.z
            elif hasattr(hit, "get_editor_property"):
                if hit.get_editor_property("blocking_hit"):
                    ground_z = hit.get_editor_property("location").z
    except Exception as e:
        R["errors"].append("trace parse: %s hit=%s" % (e, hit))
        # Fallback: use player Z
        ground_z = ps_loc.z

    # With actor scale 1.5, capsule half-height world = hh * 1.5
    world_hh = hh * 1.5
    final = unreal.Vector(xy.x, xy.y, ground_z + world_hh + 2.0)
    actor.set_actor_location(final, False, True)
    # Face toward player start
    try:
        actor.set_actor_rotation(unreal.Rotator(0.0, ps_rot.yaw + 180.0, 0.0), False)
    except Exception:
        pass
    log("Placed standing pursuer at %s (ground_z=%s world_hh=%s scale=%s)" % (
        final, ground_z, world_hh, actor.get_actor_scale3d()))
    R["verify"]["spawn"] = str(final)
    R["verify"]["scale"] = str(actor.get_actor_scale3d())
    R["verify"]["mesh_rot"] = str(mc.get_editor_property("relative_rotation"))
    R["verify"]["mesh_scale"] = str(mc.get_editor_property("relative_scale3d"))

# Rebuild nav again after actor placement (optional)
try:
    world = unreal.EditorLevelLibrary.get_editor_world()
    unreal.NavigationSystemV1.build(world)
    log("Nav rebuild after place")
except Exception as e:
    R["errors"].append("nav rebuild2: %s" % e)

try:
    unreal.EditorLevelLibrary.save_current_level()
except Exception as e:
    R["errors"].append(str(e))
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
BEL.compile_blueprint(char_bp)
unreal.EditorAssetLibrary.save_loaded_asset(char_bp, False)
log("Level+BP saved")

# Final readback
char_cdo = unreal.get_default_object(char_bp.generated_class())
mc = char_cdo.get_editor_property("mesh")
cap = char_cdo.get_editor_property("capsule_component")
R["verify"]["cdo_mesh_rot"] = str(mc.get_editor_property("relative_rotation"))
R["verify"]["cdo_mesh_loc"] = str(mc.get_editor_property("relative_location"))
R["verify"]["cdo_mesh_scale"] = str(mc.get_editor_property("relative_scale3d"))
R["verify"]["cdo_cap"] = [cap.get_editor_property("capsule_half_height"), cap.get_editor_property("capsule_radius")]
if navmesh:
    R["verify"]["nav_r"] = navmesh.get_editor_property("agent_radius")
    R["verify"]["nav_h"] = navmesh.get_editor_property("agent_height")

json.dump(R, open(OUT, "w", encoding="utf-8"), indent=2)
log("WROTE "+OUT)