# -*- coding: utf-8 -*-
"""Patrol: walk in circle (radius ~650) with locomotion; drop TargetPoint waypoints."""
import unreal
import json
import math
import traceback

OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\fix_pursuer_patrol2_result.json"
R = {"steps": [], "errors": [], "verify": {}, "broken": []}

def log(m):
    print(m); unreal.log(m); R["steps"].append(m)

BEL = unreal.BlueprintEditorLibrary

def loc(x, y):
    return unreal.Vector2D(float(x), float(y))

def pname(p):
    try:
        return str(p.get_pin_name())
    except Exception:
        return "?"

def dump(node, label):
    pins = []
    if not node:
        log("%s=None" % label); return
    for p in BEL.list_all_pins(node):
        pins.append(pname(p))
    log("%s %s pins=%s" % (label, node.get_class().get_name(), pins))

def connect(a, b, label):
    if not a or not b:
        R["errors"].append("missing pin %s" % label)
        return False
    ok = a.try_create_connection(b)
    log("connect %s -> %s" % (label, ok))
    return ok

def set_val(pin, value, label):
    if not pin:
        R["errors"].append("no pin %s" % label)
        return False
    try:
        pin.set_pin_value(str(value))
        log("set_pin_value %s=%s (now %s)" % (label, value, pin.get_pin_value()))
        return True
    except Exception as e:
        R["errors"].append("set_pin_value %s: %s" % (label, e))
        return False

def find_in(node, *names):
    if not node:
        return None
    pins = list(BEL.list_input_pins(node))
    for n in names:
        p = BEL.find_input_pin(node, n)
        if p:
            return p
    for p in pins:
        pn = pname(p)
        for n in names:
            if n.lower() == pn.lower() or n.lower() in pn.lower():
                return p
    return None

char_bp = unreal.load_asset("/Game/Voyager/Blueprints/Characters/BP_GiantPursuer")
graph = BEL.find_event_graph(char_bp)

# --- 1) Break old SimpleMoveToActor / GetPlayerPawn / GetController chains ---
for node in unreal.ObjectIterator(unreal.EdGraphNode):
    path = node.get_path_name()
    if "BP_GiantPursuer" not in path or "EventGraph" not in path:
        continue
    title = ""
    try:
        title = str(BEL.get_node_title(node)) if hasattr(BEL, "get_node_title") else ""
    except Exception:
        pass
    cls = node.get_class().get_name()
    blob = (title + " " + cls + " " + path).lower()
    if any(k in blob for k in ("simplemovetoactor", "simple move to actor", "getplayerpawn", "get player pawn")):
        try:
            node.break_all_node_links()
            R["broken"].append(path)
            log("Broke links: %s title=%s" % (path, title))
        except Exception as e:
            R["errors"].append("break %s: %s" % (path, e))

# Also break ALL existing ReceiveTick then-links by re-wiring fresh tick
# Collect tick nodes
tick_nodes = []
for node in unreal.ObjectIterator(unreal.K2Node_Event):
    path = node.get_path_name()
    if "BP_GiantPursuer" in path and "EventGraph" in path:
        try:
            n = str(node.get_editor_property("event_reference").get_editor_property("member_name")) if hasattr(node, "get_editor_property") else ""
        except Exception:
            n = ""
        title = ""
        try:
            title = str(BEL.get_node_title(node))
        except Exception:
            title = path
        if "Tick" in title or "ReceiveTick" in str(n) or "Tick" in path:
            tick_nodes.append(node)
            try:
                node.break_all_node_links()
                log("Broke tick links: %s" % title)
            except Exception as e:
                R["errors"].append("tick break: %s" % e)

log("tick_nodes=%d broken=%d" % (len(tick_nodes), len(R["broken"])))

# --- 2) Movement settings for walk anim ---
char_cdo = unreal.get_default_object(char_bp.generated_class())
char_cdo.set_editor_property("use_controller_rotation_yaw", False)
char_cdo.set_editor_property("use_controller_rotation_pitch", False)
char_cdo.set_editor_property("use_controller_rotation_roll", False)
mv = char_cdo.get_editor_property("character_movement")
# Manual yaw + forward => do NOT orient_to_movement
if mv:
    mv.set_editor_property("orient_rotation_to_movement", False)
    mv.set_editor_property("use_controller_desired_rotation", False)
    mv.set_editor_property("max_walk_speed", 420.0)
    mv.set_editor_property("rotation_rate", unreal.Rotator(pitch=0.0, yaw=720.0, roll=0.0))
    try:
        props = mv.get_editor_property("nav_agent_props")
        props.set_editor_property("agent_radius", -1.0)
        props.set_editor_property("agent_height", -1.0)
        mv.set_editor_property("nav_agent_props", props)
    except Exception as e:
        R["errors"].append(str(e))
    log("Movement OK speed=420")

mc = char_cdo.get_editor_property("mesh")
anim = unreal.load_asset("/Game/Voyager/Demo/Animations/Soldier/AnimBP_Soldier")
if mc and anim:
    mc.set_editor_property("anim_class", anim.generated_class())
    # Keep standing rot
    hero_bp = unreal.load_asset("/Game/Voyager/Blueprints/Characters/ChildActors/BP_MainCharCover_UE4M")
    hero_mesh = unreal.get_default_object(hero_bp.generated_class()).get_editor_property("mesh")
    mc.set_editor_property("relative_rotation", hero_mesh.get_editor_property("relative_rotation"))
    log("Anim+rot OK")

char_cdo.set_editor_property("ai_controller_class", unreal.AIController.static_class())
char_cdo.set_editor_property("auto_possess_ai", unreal.AutoPossessAI.PLACED_IN_WORLD_OR_SPAWNED)

# --- 3) Wire circle patrol ---
# R = v / w ; v=420, R=650 => w = 420/650 rad/s ~= 37 deg/s
YAW_RATE = 37.0

tick = BEL.add_event_override(char_bp, "ReceiveTick", unreal.IntPoint(0, 0))
dump(tick, "tick")

mul = BEL.create_node_from_reference(graph, "KismetMathLibrary.Multiply_DoubleDouble", loc(280, -40))
dump(mul, "mul")
make_rot = BEL.create_node_from_reference(graph, "KismetMathLibrary.MakeRotator", loc(520, -40))
dump(make_rot, "make_rot")
add_yaw = BEL.create_node_from_reference(graph, "self.K2_AddActorWorldRotation", loc(780, -40))
dump(add_yaw, "add_yaw")
fwd = BEL.create_node_from_reference(graph, "self.GetActorForwardVector", loc(780, 160))
dump(fwd, "fwd")
ami = BEL.create_node_from_reference(graph, "self.AddMovementInput", loc(1100, 40))
dump(ami, "ami")

# exec: Tick -> AddYaw -> AMI
connect(BEL.find_then_pin(tick), BEL.find_execute_pin(add_yaw), "tick->yaw")
connect(BEL.find_then_pin(add_yaw), BEL.find_execute_pin(ami), "yaw->ami")

# DeltaSeconds * 37 -> Yaw
delta = None
for p in BEL.list_all_pins(tick):
    if "Delta" in pname(p):
        delta = p
        break
mul_a = find_in(mul, "A")
mul_b = find_in(mul, "B")
if delta and mul_a:
    connect(delta, mul_a, "dt->mul.A")
if mul_b:
    set_val(mul_b, str(YAW_RATE), "yaw_rate")

mul_out = BEL.find_result_pin(mul)
yaw_pin = find_in(make_rot, "Yaw")
pitch_pin = find_in(make_rot, "Pitch")
roll_pin = find_in(make_rot, "Roll")
if mul_out and yaw_pin:
    connect(mul_out, yaw_pin, "mul->Yaw")
if pitch_pin:
    set_val(pitch_pin, "0.0", "Pitch")
if roll_pin:
    set_val(roll_pin, "0.0", "Roll")

rot_out = BEL.find_result_pin(make_rot)
drot = find_in(add_yaw, "DeltaRotation")
if rot_out and drot:
    connect(rot_out, drot, "rot->DeltaRotation")
set_val(find_in(add_yaw, "bSweep", "Sweep"), "false", "bSweep")
set_val(find_in(add_yaw, "bTeleport", "Teleport"), "true", "bTeleport")

fout = BEL.find_result_pin(fwd)
din = find_in(ami, "WorldDirection")
if fout and din:
    connect(fout, din, "fwd->dir")
set_val(find_in(ami, "ScaleValue"), "1.0", "scale")
set_val(find_in(ami, "bForce", "Force"), "false", "bForce")

BEL.compile_blueprint(char_bp)
saved_bp = unreal.EditorAssetLibrary.save_loaded_asset(char_bp, only_if_is_dirty=False)
log("Saved BP=%s" % saved_bp)

# --- 4) Level: waypoints on radius + pursuer at center ---
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Voyager/Demo/Levels/LevelCover")
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
for a in list(eas.get_all_level_actors()):
    lbl = a.get_actor_label()
    if "GiantPursuer" in lbl or lbl.startswith("PursuerPatrol_"):
        eas.destroy_actor(a)

ps = unreal.Vector(255.0, -2140.0, 134.0)
for a in eas.get_all_level_actors():
    if a.get_class().get_name() == "PlayerStart":
        ps = a.get_actor_location()
        break

RADIUS = 650.0
hh = 85.0
center = unreal.Vector(ps.x + 500.0, ps.y + 400.0, float(ps.z) + hh + 2.0)
R["verify"]["center"] = {"x": center.x, "y": center.y, "z": center.z}
R["verify"]["radius"] = RADIUS
R["verify"]["yaw_rate_deg"] = YAW_RATE
R["verify"]["expected_radius_from_speed"] = 420.0 / math.radians(YAW_RATE)

tp_cls = unreal.TargetPoint.static_class() if hasattr(unreal, "TargetPoint") else unreal.load_class(None, "/Script/Engine.TargetPoint")
wps = []
for i in range(4):
    ang = math.radians(90.0 * i)
    p = unreal.Vector(center.x + RADIUS * math.cos(ang), center.y + RADIUS * math.sin(ang), center.z)
    wps.append({"i": i, "x": p.x, "y": p.y, "z": p.z})
    if tp_cls:
        tp = eas.spawn_actor_from_class(tp_cls, p)
        if tp:
            tp.set_actor_label("PursuerPatrol_%d" % i)
            log("WP %d %s" % (i, p))
R["verify"]["waypoints"] = wps

actor = eas.spawn_actor_from_class(char_bp.generated_class(), center)
if actor:
    actor.set_actor_label("BP_GiantPursuer")
    actor.set_actor_scale3d(unreal.Vector(1.0, 1.0, 1.0))
    log("Pursuer at %s" % center)
    R["verify"]["spawn"] = {"x": center.x, "y": center.y, "z": center.z}
else:
    R["errors"].append("spawn failed")

try:
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if les:
        les.save_current_level()
        log("Level saved via LevelEditorSubsystem")
    else:
        unreal.EditorLevelLibrary.save_current_level()
        log("Level saved via EditorLevelLibrary")
except Exception as e:
    R["errors"].append("save level: %s" % e)

unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
log("Packages saved")

# verify
char_cdo = unreal.get_default_object(char_bp.generated_class())
mc = char_cdo.get_editor_property("mesh")
rot = mc.get_editor_property("relative_rotation")
R["verify"]["mesh_rot"] = {"pitch": float(rot.pitch), "yaw": float(rot.yaw)}
R["verify"]["anim"] = str(mc.get_editor_property("anim_class"))
R["verify"]["use_controller_yaw"] = char_cdo.get_editor_property("use_controller_rotation_yaw")
R["verify"]["max_walk_speed"] = char_cdo.get_editor_property("character_movement").get_editor_property("max_walk_speed")
R["pass"] = (
    actor is not None
    and abs(float(rot.pitch)) < 1.0
    and len(wps) == 4
    and saved_bp
)
log("PASS=%s" % R["pass"])
json.dump(R, open(OUT, "w", encoding="utf-8"), indent=2)
log("WROTE " + OUT)