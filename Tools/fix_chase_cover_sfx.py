# -*- coding: utf-8 -*-
"""Chase player via nav (SimpleMoveToActor), +15% speed/anim, mute cover PlaySound2D."""
import unreal
import json
import traceback

OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\fix_chase_cover_sfx_result.json"
R = {"steps": [], "errors": [], "verify": {}, "sfx_broken": [], "chase": {}}

def log(m):
    print(m); unreal.log(m); R["steps"].append(m)

BEL = unreal.BlueprintEditorLibrary

def title_of(node):
    try:
        return str(BEL.get_node_title(node))
    except Exception:
        return node.get_class().get_name()

def pname(p):
    try:
        return str(p.get_pin_name())
    except Exception:
        return "?"

def connect(a, b, label):
    if not a or not b:
        R["errors"].append("missing pin %s" % label)
        return False
    ok = a.try_create_connection(b)
    log("connect %s -> %s" % (label, ok))
    return ok

def set_val(pin, value, label):
    if not pin:
        return False
    try:
        pin.set_pin_value(str(value))
        log("set %s=%s" % (label, pin.get_pin_value()))
        return True
    except Exception as e:
        R["errors"].append("set %s: %s" % (label, e))
        return False

def break_all(node, label):
    n = 0
    for p in BEL.list_all_pins(node):
        try:
            if list(p.list_connected_pins()):
                p.break_pin_links()
                n += 1
        except Exception as e:
            R["errors"].append("break %s: %s" % (label, e))
    log("Broke %d linked pins on %s" % (n, label))
    return n

# ========== 1) Mute cover use sounds ==========
COVER_BPS = [
    "/Game/Voyager/Blueprints/Actions/ChildClasses/BP_ActionCover",
    "/Game/Voyager/Blueprints/Characters/BP_MainCharCoverParent",
]

for bp_path in COVER_BPS:
    bp = unreal.load_asset(bp_path)
    if not bp:
        R["errors"].append("missing "+bp_path)
        continue
    short = bp_path.split("/")[-1]
    killed = 0
    for node in list(unreal.ObjectIterator(unreal.EdGraphNode)):
        path = node.get_path_name()
        if short not in path:
            continue
        # Skip ubergraph duplicates if possible — still break them
        t = title_of(node)
        if t == "PlaySound2D" or "Play Sound 2D" in t:
            # Only mute cover-use related graphs for CoverSystem aim? User asked cover use.
            # For BP_ActionCover: all PlaySound2D
            # For MainCharCoverParent: all PlaySound2D in EventGraph
            # Skip BP_CoverSystem aim for now unless path contains ActionCover/MainChar
            break_all(node, "%s::%s" % (short, t))
            R["sfx_broken"].append(path)
            killed += 1
    BEL.compile_blueprint(bp)
    saved = unreal.EditorAssetLibrary.save_loaded_asset(bp, False)
    log("Muted %d PlaySound2D in %s saved=%s" % (killed, short, saved))

# Also check CoverSystem — only if sound is clearly cover enter. Dump remaining PlaySound2D there but mute CoverDirection / enter style only.
# User: sound when using cover — ActionCover is the main one. MainCharCoverParent too.

# ========== 2) Pursuer: +15% speed/anim + chase ==========
OLD_SPEED = 140.0
OLD_RATE = 0.55
NEW_SPEED = OLD_SPEED * 1.15  # 161
NEW_RATE = OLD_RATE * 1.15    # 0.6325
log("Speed %s->%s Rate %s->%s" % (OLD_SPEED, NEW_SPEED, OLD_RATE, NEW_RATE))

char_bp = unreal.load_asset("/Game/Voyager/Blueprints/Characters/BP_GiantPursuer")
graph = BEL.find_event_graph(char_bp)
char_cdo = unreal.get_default_object(char_bp.generated_class())
mc = char_cdo.get_editor_property("mesh")
mv = char_cdo.get_editor_property("character_movement")
walk = unreal.load_asset("/Game/Voyager/Demo/Animations/Soldier/ThirdPerson/Anim_ThirdPersonWalk")

# Movement for AI path following + obstacle avoidance
char_cdo.set_editor_property("use_controller_rotation_yaw", False)
char_cdo.set_editor_property("use_controller_rotation_pitch", False)
char_cdo.set_editor_property("use_controller_rotation_roll", False)
char_cdo.set_editor_property("ai_controller_class", unreal.AIController.static_class())
char_cdo.set_editor_property("auto_possess_ai", unreal.AutoPossessAI.PLACED_IN_WORLD_OR_SPAWNED)

if mv:
    mv.set_editor_property("max_walk_speed", NEW_SPEED)
    mv.set_editor_property("max_acceleration", 1200.0)
    mv.set_editor_property("braking_deceleration_walking", 1200.0)
    mv.set_editor_property("orient_rotation_to_movement", True)
    mv.set_editor_property("use_controller_desired_rotation", False)
    mv.set_editor_property("rotation_rate", unreal.Rotator(pitch=0.0, yaw=480.0, roll=0.0))
    # RVO avoidance (dynamic); navmesh handles static obstacles
    for prop, val in (
        ("use_rvo_avoidance", True),
        ("avoidance_consideration_radius", 400.0),
        ("avoidance_weight", 0.5),
    ):
        try:
            mv.set_editor_property(prop, val)
            log("set %s=%s" % (prop, val))
        except Exception as e:
            R["errors"].append("%s: %s" % (prop, e))
    try:
        props = mv.get_editor_property("nav_agent_props")
        props.set_editor_property("agent_radius", -1.0)
        props.set_editor_property("agent_height", -1.0)
        mv.set_editor_property("nav_agent_props", props)
    except Exception as e:
        R["errors"].append("nav props: %s" % e)

# Keep unarmed walk, +15% play rate
mc.set_editor_property("anim_class", None)
mc.set_editor_property("animation_mode", unreal.AnimationMode.ANIMATION_SINGLE_NODE)
data = mc.get_editor_property("animation_data")
data.set_editor_property("anim_to_play", walk)
data.set_editor_property("saved_looping", True)
data.set_editor_property("saved_playing", True)
data.set_editor_property("saved_play_rate", NEW_RATE)
mc.set_editor_property("animation_data", data)
log("Anim SingleNode walk rate=%s" % NEW_RATE)

# --- Rebuild Tick: SimpleMoveToActor(player) for nav pathing around obstacles ---
# Break old circle-walk chain
CIRCLE_KILL = (
    "add actor world rotation", "addactorworldrotation",
    "getactorforwardvector", "get actor forward vector",
    "makerotator", "make rotator",
    "float * float", "multiply",
)
for node in list(unreal.ObjectIterator(unreal.EdGraphNode)):
    path = node.get_path_name()
    if "BP_GiantPursuer" not in path or "EventGraph" not in path:
        continue
    t = title_of(node).lower()
    if any(k in t.replace(" ", "") for k in [k.replace(" ", "") for k in CIRCLE_KILL]) or any(k in t for k in CIRCLE_KILL):
        break_all(node, title_of(node))

# Break Tick then links then rewire
tick = None
for node in unreal.ObjectIterator(unreal.K2Node_Event):
    path = node.get_path_name()
    if "BP_GiantPursuer" not in path or "EventGraph" not in path:
        continue
    t = title_of(node)
    if "Tick" in t:
        then = BEL.find_then_pin(node)
        if then:
            try:
                then.break_pin_links()
            except Exception:
                pass
        tick = node  # keep last
        log("Reset Tick: %s" % t)

if not tick:
    tick = BEL.add_event_override(char_bp, "ReceiveTick", unreal.IntPoint(0, 0))
    log("Created Tick %s" % tick)

# Create chase nodes
ctrl = BEL.create_node_from_reference(graph, "self.GetController", unreal.Vector2D(300, -40))
if not ctrl:
    ctrl = BEL.create_node_from_reference(graph, "GetController", unreal.Vector2D(300, -40))
gpp = BEL.create_node_from_reference(graph, "GameplayStatics.GetPlayerPawn", unreal.Vector2D(300, 120))
if not gpp:
    gpp = BEL.create_node_from_reference(graph, "GetPlayerPawn", unreal.Vector2D(300, 120))
move = BEL.create_node_from_reference(graph, "AIBlueprintHelperLibrary.SimpleMoveToActor", unreal.Vector2D(700, 40))
if not move:
    move = BEL.create_node_from_reference(graph, "SimpleMoveToActor", unreal.Vector2D(700, 40))

log("ctrl=%s gpp=%s move=%s" % (ctrl, gpp, move))
if ctrl:
    log("ctrl pins=%s" % [pname(p) for p in BEL.list_all_pins(ctrl)])
if gpp:
    log("gpp pins=%s" % [pname(p) for p in BEL.list_all_pins(gpp)])
if move:
    log("move pins=%s" % [pname(p) for p in BEL.list_all_pins(move)])

# Wire Tick -> SimpleMoveToActor
if tick and move:
    connect(BEL.find_then_pin(tick), BEL.find_execute_pin(move), "tick->move")
if ctrl and move:
    connect(BEL.find_result_pin(ctrl), BEL.find_input_pin(move, "Controller"), "ctrl->move")
if gpp and move:
    goal = BEL.find_input_pin(move, "Goal")
    if not goal:
        for p in BEL.list_input_pins(move):
            if "Goal" in pname(p):
                goal = p
    connect(BEL.find_result_pin(gpp), goal, "pawn->goal")
if gpp:
    # PlayerIndex 0
    set_val(BEL.find_input_pin(gpp, "PlayerIndex"), "0", "PlayerIndex")

BEL.remove_unused_nodes(char_bp)
ok = BEL.compile_blueprint(char_bp)
saved = unreal.EditorAssetLibrary.save_loaded_asset(char_bp, False)
log("Pursuer compile=%s saved=%s" % (ok, saved))

# Verify tick chain
chain = []
for node in unreal.ObjectIterator(unreal.K2Node_Event):
    path = node.get_path_name()
    if "BP_GiantPursuer" not in path or "EventGraph" not in path:
        continue
    if "Tick" not in title_of(node):
        continue
    then = BEL.find_then_pin(node)
    if then:
        for cp in then.list_connected_pins():
            chain.append(title_of(cp.get_owning_node()))
R["chase"]["tick_targets"] = chain
log("Tick -> %s" % chain)

# Respawn pursuer in level (keep position near previous / player start)
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Voyager/Demo/Levels/LevelCover")
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
center = None
for a in list(eas.get_all_level_actors()):
    if a.get_actor_label() == "BP_GiantPursuer":
        center = a.get_actor_location()
        eas.destroy_actor(a)
if center is None:
    ps = unreal.Vector(255.0, -2140.0, 134.0)
    for a in eas.get_all_level_actors():
        if a.get_class().get_name() == "PlayerStart":
            ps = a.get_actor_location()
            break
    center = unreal.Vector(ps.x + 500.0, ps.y + 400.0, float(ps.z) + 87.0)

actor = eas.spawn_actor_from_class(char_bp.generated_class(), center)
if actor:
    actor.set_actor_label("BP_GiantPursuer")
    actor.set_actor_scale3d(unreal.Vector(1.0, 1.0, 1.0))
    log("Respawned pursuer at %s" % center)
else:
    R["errors"].append("spawn failed")

# Confirm nav still present
nav = []
for a in eas.get_all_level_actors():
    if a.get_class().get_name() == "RecastNavMesh":
        nav.append({"r": a.get_editor_property("agent_radius"), "h": a.get_editor_property("agent_height")})
R["verify"]["nav"] = nav

try:
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    les.save_current_level()
except Exception as e:
    R["errors"].append("save level: %s" % e)
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)

# Final CDO verify
char_cdo = unreal.get_default_object(char_bp.generated_class())
mc = char_cdo.get_editor_property("mesh")
mv = char_cdo.get_editor_property("character_movement")
data = mc.get_editor_property("animation_data")
R["verify"].update({
    "speed": float(mv.get_editor_property("max_walk_speed")),
    "rate": float(data.get_editor_property("saved_play_rate")),
    "anim": data.get_editor_property("anim_to_play").get_path_name() if data.get_editor_property("anim_to_play") else None,
    "mode": str(mc.get_editor_property("animation_mode")),
    "orient": bool(mv.get_editor_property("orient_rotation_to_movement")),
    "ai": str(char_cdo.get_editor_property("ai_controller_class")),
    "sfx_count": len(R["sfx_broken"]),
})
try:
    R["verify"]["rvo"] = bool(mv.get_editor_property("use_rvo_avoidance"))
except Exception:
    R["verify"]["rvo"] = None

chase_ok = any("Simple Move" in x or "SimpleMove" in x.replace(" ", "") for x in chain)
speed_ok = abs(R["verify"]["speed"] - NEW_SPEED) < 1.0
rate_ok = abs(R["verify"]["rate"] - NEW_RATE) < 0.02
sfx_ok = R["verify"]["sfx_count"] >= 2
nav_ok = len(nav) > 0
R["pass"] = bool(chase_ok and speed_ok and rate_ok and sfx_ok and nav_ok and saved)
log("PASS=%s chase=%s speed=%s rate=%s sfx=%s nav=%s" % (
    R["pass"], chase_ok, speed_ok, rate_ok, sfx_ok, nav_ok))

json.dump(R, open(OUT, "w", encoding="utf-8"), indent=2)
log("WROTE "+OUT)