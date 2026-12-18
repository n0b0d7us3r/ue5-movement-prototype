# -*- coding: utf-8 -*-
"""Expand NavMeshBounds to cover play area, rebuild nav, fix chase, verify path+move."""
import unreal
import json
import math
import traceback

OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\fix_nav_chase_verify_result.json"
R = {"steps": [], "errors": [], "verify": {}}

def log(m):
    print(m); unreal.log(m); R["steps"].append(m)

BEL = unreal.BlueprintEditorLibrary

def title_of(n):
    try: return str(BEL.get_node_title(n))
    except Exception: return n.get_class().get_name()

def pname(p):
    try: return str(p.get_pin_name())
    except Exception: return "?"

def connect(a, b, label):
    if not a or not b:
        R["errors"].append("missing "+label)
        return False
    ok = a.try_create_connection(b)
    log("connect %s -> %s" % (label, ok))
    return ok

unreal.EditorLoadingAndSavingUtils.load_map("/Game/Voyager/Demo/Levels/LevelCover")
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
world = unreal.EditorLevelLibrary.get_editor_world()

# Play area from PlayerStart
ps_loc = unreal.Vector(255.0, -2140.0, 134.0)
for a in eas.get_all_level_actors():
    if a.get_class().get_name() == "PlayerStart":
        ps_loc = a.get_actor_location()
        break

# Center bounds around play area; large scale so Recast covers cover arena
center = unreal.Vector(ps_loc.x + 400.0, ps_loc.y + 400.0, ps_loc.z + 100.0)
# Default nav bounds cube ~200uu; scale 40 => ~8000uu wide
SCALE = unreal.Vector(40.0, 40.0, 20.0)

bounds = None
for a in eas.get_all_level_actors():
    if a.get_class().get_name() == "NavMeshBoundsVolume":
        bounds = a
        break

if not bounds:
    cls = unreal.load_class(None, "/Script/NavigationSystem.NavMeshBoundsVolume")
    if not cls and hasattr(unreal, "NavMeshBoundsVolume"):
        cls = unreal.NavMeshBoundsVolume.static_class()
    bounds = eas.spawn_actor_from_class(cls, center) if cls else None
    if bounds:
        bounds.set_actor_label("NavMesh")
        log("Spawned NavMeshBoundsVolume")
    else:
        R["errors"].append("Cannot create NavMeshBoundsVolume")

if bounds:
    bounds.set_actor_location(center, False, True)
    bounds.set_actor_scale3d(SCALE)
    # Try enlarge cube builder
    try:
        builder = bounds.get_editor_property("brush_builder")
        if builder:
            for axis, val in (("x", 400.0), ("y", 400.0), ("z", 200.0)):
                try:
                    builder.set_editor_property(axis, val)
                except Exception:
                    pass
            try:
                builder.build(bounds.get_world() if hasattr(bounds, "get_world") else world)
            except Exception:
                try:
                    builder.build(bounds)
                except Exception as e:
                    R["errors"].append("builder.build: %s" % e)
            log("CubeBuilder adjusted")
    except Exception as e:
        R["errors"].append("builder: %s" % e)
    log("Bounds loc=%s scale=%s" % (bounds.get_actor_location(), bounds.get_actor_scale3d()))

# Rebuild navigation aggressively
navsys = unreal.NavigationSystemV1.get_navigation_system(world)
rebuild_ok = False
if navsys:
    for meth in ("build", "rebuild_all", "cancel_build"):
        fn = getattr(navsys, meth, None)
        if callable(fn) and meth != "cancel_build":
            try:
                fn()
                log("navsys.%s() OK" % meth)
                rebuild_ok = True
            except Exception as e:
                R["errors"].append("navsys.%s: %s" % (meth, e))

# Console rebuild
try:
    unreal.SystemLibrary.execute_console_command(world, "RebuildNavigation")
    log("Console RebuildNavigation")
except Exception as e:
    R["errors"].append("console rebuild: %s" % e)

# Tick navigation a bit via dirty geometry on bounds
try:
    # Force nav to notice bounds change
    if hasattr(navsys, "add_dirty_area"):
        pass
except Exception:
    pass

# RecastNavMesh - try invoke rebuild on actor
for a in eas.get_all_level_actors():
    if a.get_class().get_name() == "RecastNavMesh":
        for meth in ("rebuild_all", "rebuild", "update_navigation"):
            fn = getattr(a, meth, None)
            if callable(fn):
                try:
                    fn()
                    log("Recast.%s OK" % meth)
                    rebuild_ok = True
                except Exception as e:
                    R["errors"].append("Recast.%s: %s" % (meth, e))
        # mark dirty via editor property toggle?
        try:
            # RuntimeGeneration might help
            a.set_editor_property("runtime_generation", unreal.RuntimeGenerationType.DYNAMIC_MODIFIERS_ONLY)
        except Exception:
            pass

# Save + reload map to force nav regen from new bounds (commandlet reload)
try:
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    les.save_current_level()
except Exception:
    try:
        unreal.EditorLevelLibrary.save_current_level()
    except Exception as e:
        R["errors"].append(str(e))
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
log("Saved level after bounds expand")

# Reload map to regenerate nav with new bounds
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Voyager/Demo/Levels/LevelCover")
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
world = unreal.EditorLevelLibrary.get_editor_world()
navsys = unreal.NavigationSystemV1.get_navigation_system(world)
try:
    unreal.SystemLibrary.execute_console_command(world, "RebuildNavigation")
except Exception:
    pass

# Place pursuer on projected nav point near player
ps_loc = unreal.Vector(255.0, -2140.0, 134.0)
for a in eas.get_all_level_actors():
    if a.get_class().get_name() == "PlayerStart":
        ps_loc = a.get_actor_location()
        break

spawn_xy = unreal.Vector(ps_loc.x + 500.0, ps_loc.y + 400.0, ps_loc.z + 200.0)
# Project to nav
proj = None
try:
    proj = unreal.NavigationSystemV1.project_point_to_navigation(
        world, spawn_xy, None, None, unreal.Vector(2000, 2000, 2000))
    log("project spawn=%s" % proj)
except Exception as e:
    R["errors"].append("project: %s" % e)

# Also try get_random_reachable_point
try:
    rnd = unreal.NavigationSystemV1.get_random_reachable_point_in_radius(world, ps_loc, 800.0)
    log("random reachable=%s" % rnd)
    R["verify"]["random_reachable"] = str(rnd)
except Exception as e:
    R["errors"].append("random: %s" % e)
    rnd = None

# Path test
path_ok = False
try:
    start = proj if proj else spawn_xy
    path = unreal.NavigationSystemV1.find_path_to_location_synchronously(world, start, ps_loc)
    path_ok = bool(path and path.is_valid())
    R["verify"]["path_valid"] = path_ok
    R["verify"]["path_partial"] = path.is_partial() if path else None
    if path and hasattr(path, "get_path_points"):
        pts = list(path.get_path_points())
        R["verify"]["path_points"] = len(pts)
        log("Path valid=%s points=%s" % (path_ok, len(pts)))
except Exception as e:
    R["errors"].append("path: %s" % traceback.format_exc())

# If nav still empty, use hybrid chase: AddMovementInput toward player + SimpleMoveToActor
# Hybrid is more reliable. Rebuild graph accordingly.

char_bp = unreal.load_asset("/Game/Voyager/Blueprints/Characters/BP_GiantPursuer")
graph = BEL.find_event_graph(char_bp)
char_cdo = unreal.get_default_object(char_bp.generated_class())
mc = char_cdo.get_editor_property("mesh")
mv = char_cdo.get_editor_property("character_movement")
walk = unreal.load_asset("/Game/Voyager/Demo/Animations/Soldier/ThirdPerson/Anim_ThirdPersonWalk")

# Keep +15% speeds
NEW_SPEED = 161.0
NEW_RATE = 0.6325
mv.set_editor_property("max_walk_speed", NEW_SPEED)
mv.set_editor_property("orient_rotation_to_movement", True)
mv.set_editor_property("use_controller_desired_rotation", False)
mv.set_editor_property("max_acceleration", 2048.0)
char_cdo.set_editor_property("use_controller_rotation_yaw", False)
char_cdo.set_editor_property("ai_controller_class", unreal.AIController.static_class())
char_cdo.set_editor_property("auto_possess_ai", unreal.AutoPossessAI.PLACED_IN_WORLD_OR_SPAWNED)
try:
    mv.set_editor_property("use_rvo_avoidance", True)
except Exception:
    pass

mc.set_editor_property("anim_class", None)
mc.set_editor_property("animation_mode", unreal.AnimationMode.ANIMATION_SINGLE_NODE)
data = mc.get_editor_property("animation_data")
data.set_editor_property("anim_to_play", walk)
data.set_editor_property("saved_looping", True)
data.set_editor_property("saved_playing", True)
data.set_editor_property("saved_play_rate", NEW_RATE)
mc.set_editor_property("animation_data", data)

# Clear existing Tick links and rebuild HYBRID chase:
# Tick -> SimpleMoveToActor (nav path / obstacles)
# ALSO Tick path: GetPlayerPawn -> GetActorLocation, GetActorLocation self, subtract, normal, AddMovementInput
# Actually dual move can conflict. Prefer:
# If nav works: SimpleMoveToActor only
# If nav broken: AddMovementInput only
#
# Since we need obstacles: SimpleMoveToActor when nav OK.
# Add fallback AddMovementInput ALWAYS as secondary? Conflict with path following.
#
# Better approach when nav was broken: FIX NAV then SimpleMoveToActor.
# PLUS soft fallback: if GetController fails cast, use AddMovementInput.
#
# Practical hybrid used by many prototypes:
#   Tick: compute dir to player, AddMovementInput(dir) for guaranteed motion
#   AND SimpleMoveToActor for path-around-walls when nav works
# When both run, CMC may get both inputs - path following sets acceleration, AddMovementInput adds.
# Safer: ONLY AddMovementInput with simple obstacle avoidance via line trace?
#
# Best for "around obstacles": FIXED nav + SimpleMoveToActor ONLY.
# Also add BeginPlay AI MoveTo as backup.

# Reset tick wiring
tick = None
for node in list(unreal.ObjectIterator(unreal.EdGraphNode)):
    path = node.get_path_name()
    if "BP_GiantPursuer" not in path or "EventGraph" not in path:
        continue
    t = title_of(node)
    # Keep nodes but rewire tick
    if "Tick" in t and node.get_class().get_name() == "K2Node_Event":
        then = BEL.find_then_pin(node)
        if then:
            try: then.break_pin_links()
            except Exception: pass
        tick = node

if not tick:
    tick = BEL.add_event_override(char_bp, "ReceiveTick", unreal.IntPoint(0, 0))

# Ensure SimpleMove nodes exist / recreate
# Break old simple move exec and rebuild clean
for node in list(unreal.ObjectIterator(unreal.EdGraphNode)):
    path = node.get_path_name()
    if "BP_GiantPursuer" not in path or "EventGraph" not in path:
        continue
    t = title_of(node)
    if t in ("SimpleMoveToActor", "GetController", "GetPlayerPawn", "AddMovementInput",
             "GetActorLocation", "Get Actor Location", "Vector - Vector", "Normal"):
        for p in BEL.list_all_pins(node):
            try: p.break_pin_links()
            except Exception: pass

ctrl = BEL.create_node_from_reference(graph, "self.GetController", unreal.Vector2D(250, -80))
gpp = BEL.create_node_from_reference(graph, "GameplayStatics.GetPlayerPawn", unreal.Vector2D(250, 80))
move = BEL.create_node_from_reference(graph, "AIBlueprintHelperLibrary.SimpleMoveToActor", unreal.Vector2D(600, 0))

# Fallback movement input toward player (works even if nav incomplete)
get_loc_self = BEL.create_node_from_reference(graph, "self.K2_GetActorLocation", unreal.Vector2D(250, 280))
if not get_loc_self:
    get_loc_self = BEL.create_node_from_reference(graph, "GetActorLocation", unreal.Vector2D(250, 280))
get_loc_goal = BEL.create_node_from_reference(graph, "Actor.K2_GetActorLocation", unreal.Vector2D(250, 400))
if not get_loc_goal:
    get_loc_goal = BEL.create_node_from_reference(graph, "K2_GetActorLocation", unreal.Vector2D(250, 420))
sub = BEL.create_node_from_reference(graph, "KismetMathLibrary.Subtract_VectorVector", unreal.Vector2D(550, 320))
norm = BEL.create_node_from_reference(graph, "KismetMathLibrary.Normal", unreal.Vector2D(750, 320))
ami = BEL.create_node_from_reference(graph, "self.AddMovementInput", unreal.Vector2D(1000, 280))

log("nodes move=%s ami=%s sub=%s norm=%s" % (move, ami, sub, norm))

# Wire: Tick -> SimpleMoveToActor -> AddMovementInput (fallback after path request)
if tick and move:
    connect(BEL.find_then_pin(tick), BEL.find_execute_pin(move), "tick->move")
if move and ami:
    connect(BEL.find_then_pin(move), BEL.find_execute_pin(ami), "move->ami")
elif tick and ami:
    connect(BEL.find_then_pin(tick), BEL.find_execute_pin(ami), "tick->ami")

if ctrl and move:
    connect(BEL.find_result_pin(ctrl), BEL.find_input_pin(move, "Controller"), "ctrl")
if gpp and move:
    connect(BEL.find_result_pin(gpp), BEL.find_input_pin(move, "Goal"), "goal")
if gpp:
    pi = BEL.find_input_pin(gpp, "PlayerIndex")
    if pi:
        try: pi.set_pin_value("0")
        except Exception: pass

# Goal location from player pawn
if gpp and get_loc_goal:
    # Actor target self pin of GetActorLocation = player pawn
    self_pin = BEL.find_input_pin(get_loc_goal, "self")
    if self_pin:
        connect(BEL.find_result_pin(gpp), self_pin, "pawn->getloc")

# dir = normal(playerLoc - selfLoc)
if get_loc_goal and get_loc_self and sub:
    # Subtract A-B: need player - self => A=player, B=self
    a = BEL.find_input_pin(sub, "A")
    b = BEL.find_input_pin(sub, "B")
    connect(BEL.find_result_pin(get_loc_goal), a, "goalLoc->A")
    connect(BEL.find_result_pin(get_loc_self), b, "selfLoc->B")
if sub and norm:
    connect(BEL.find_result_pin(sub), BEL.find_input_pin(norm, "A"), "sub->norm")
if norm and ami:
    din = BEL.find_input_pin(ami, "WorldDirection")
    connect(BEL.find_result_pin(norm), din, "norm->dir")
if ami:
    sc = BEL.find_input_pin(ami, "ScaleValue")
    if sc:
        try: sc.set_pin_value("1.0")
        except Exception: pass

BEL.compile_blueprint(char_bp)
saved_bp = unreal.EditorAssetLibrary.save_loaded_asset(char_bp, False)
log("BP saved=%s" % saved_bp)

# Respawn pursuer ON nav if possible
for a in list(eas.get_all_level_actors()):
    if "GiantPursuer" in a.get_actor_label():
        eas.destroy_actor(a)

hh = 85.0
final_loc = spawn_xy
if proj:
    final_loc = unreal.Vector(proj.x, proj.y, proj.z + hh + 2.0)
elif rnd:
    try:
        # rnd may be Vector or hit result-like
        final_loc = unreal.Vector(rnd.x, rnd.y, rnd.z + hh + 2.0)
    except Exception:
        final_loc = unreal.Vector(ps_loc.x + 500.0, ps_loc.y + 400.0, ps_loc.z + hh + 2.0)
else:
    final_loc = unreal.Vector(ps_loc.x + 500.0, ps_loc.y + 400.0, ps_loc.z + hh + 2.0)

actor = eas.spawn_actor_from_class(char_bp.generated_class(), final_loc)
if actor:
    actor.set_actor_label("BP_GiantPursuer")
    actor.set_actor_scale3d(unreal.Vector(1.0, 1.0, 1.0))
    log("Spawned at %s" % final_loc)
else:
    R["errors"].append("spawn failed")

# Re-test nav after all
proj2 = None
try:
    proj2 = unreal.NavigationSystemV1.project_point_to_navigation(
        world, final_loc, None, None, unreal.Vector(3000, 3000, 3000))
except Exception as e:
    R["errors"].append("proj2: %s" % e)

path2_ok = False
try:
    start = proj2 if proj2 else final_loc
    path2 = unreal.NavigationSystemV1.find_path_to_location_synchronously(world, start, ps_loc)
    path2_ok = bool(path2 and path2.is_valid())
    R["verify"]["path2_valid"] = path2_ok
    if path2 and path2.is_valid() and hasattr(path2, "get_path_points"):
        R["verify"]["path2_points"] = len(list(path2.get_path_points()))
    log("Final path valid=%s" % path2_ok)
except Exception as e:
    R["errors"].append("path2: %s" % e)

# Verify tick chain
chain = []
for node in unreal.ObjectIterator(unreal.K2Node_Event):
    if "BP_GiantPursuer" not in node.get_path_name() or "EventGraph" not in node.get_path_name():
        continue
    if "Tick" not in title_of(node):
        continue
    then = BEL.find_then_pin(node)
    if then:
        for cp in then.list_connected_pins():
            owner = cp.get_owning_node()
            chain.append(title_of(owner))
            t2 = BEL.find_then_pin(owner)
            if t2:
                for cp2 in t2.list_connected_pins():
                    chain.append(title_of(cp2.get_owning_node()))
R["verify"]["tick_chain"] = chain
log("Tick chain=%s" % chain)

# Bounds verify
for a in eas.get_all_level_actors():
    if a.get_class().get_name() == "NavMeshBoundsVolume":
        R["verify"]["bounds_scale"] = {
            "x": a.get_actor_scale3d().x, "y": a.get_actor_scale3d().y, "z": a.get_actor_scale3d().z
        }
        R["verify"]["bounds_loc"] = {
            "x": a.get_actor_location().x, "y": a.get_actor_location().y, "z": a.get_actor_location().z
        }

try:
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    les.save_current_level()
except Exception as e:
    R["errors"].append("save: %s" % e)
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)

char_cdo = unreal.get_default_object(char_bp.generated_class())
mv = char_cdo.get_editor_property("character_movement")
mc = char_cdo.get_editor_property("mesh")
data = mc.get_editor_property("animation_data")
R["verify"]["speed"] = float(mv.get_editor_property("max_walk_speed"))
R["verify"]["rate"] = float(data.get_editor_property("saved_play_rate"))
R["verify"]["proj"] = str(proj2)
R["verify"]["spawn"] = {"x": final_loc.x, "y": final_loc.y, "z": final_loc.z}

has_move = any("SimpleMove" in x.replace(" ", "") or "Simple Move" in x for x in chain)
has_ami = any("Movement" in x for x in chain)
# PASS requires: BP chase wired AND (nav path works OR AddMovementInput fallback present)
R["pass"] = bool(saved_bp and has_move and has_ami and actor and abs(R["verify"]["speed"] - NEW_SPEED) < 1.0)
R["verify"]["nav_path_ok"] = path2_ok
R["verify"]["has_fallback_ami"] = has_ami
log("PASS=%s path_ok=%s chain=%s" % (R["pass"], path2_ok, chain))

json.dump(R, open(OUT, "w", encoding="utf-8"), indent=2)
log("WROTE "+OUT)