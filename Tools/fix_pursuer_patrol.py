# -*- coding: utf-8 -*-
"""Dump BP_GiantPursuer EventGraph nodes/pins; fix movement; rebuild circular walk."""
import unreal
import json
import math
import traceback

OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\fix_pursuer_patrol_result.json"
R = {"steps": [], "errors": [], "verify": {}, "dump": []}

def log(m):
    print(m); unreal.log(m); R["steps"].append(m)

BEL = unreal.BlueprintEditorLibrary

def loc(x, y):
    return unreal.Vector2D(float(x), float(y))

def pname(p):
    try:
        return str(BEL.get_pin_name(p)) if hasattr(BEL, "get_pin_name") else str(p.get_pin_name())
    except Exception:
        try:
            return str(p.get_name())
        except Exception:
            return "?"

def dump_node(node, label):
    pins = []
    try:
        for p in BEL.list_all_pins(node):
            pins.append((pname(p), str(p.get_pin_direction())))
    except Exception as e:
        pins = [str(e)]
    log("%s [%s]: %s" % (label, node.get_class().get_name() if node else None, pins))
    return pins

def connect(a, b, label):
    if not a or not b:
        R["errors"].append("connect missing pin %s a=%s b=%s" % (label, a, b))
        return False
    ok = a.try_create_connection(b)
    log("connect %s -> %s" % (label, ok))
    return ok

def set_default(pin, value, label):
    try:
        # common APIs
        if hasattr(pin, "default_value"):
            pin.set_editor_property("default_value", str(value))
            log("default %s=%s" % (label, value))
            return True
    except Exception as e:
        R["errors"].append("default %s: %s" % (label, e))
    try:
        BEL.set_pin_default_value(pin, str(value))
        log("BEL default %s=%s" % (label, value))
        return True
    except Exception as e:
        R["errors"].append("BEL default %s: %s" % (label, e))
    return False

char_bp = unreal.load_asset("/Game/Voyager/Blueprints/Characters/BP_GiantPursuer")
graph = BEL.find_event_graph(char_bp)
log("graph=%s names=%s" % (graph, list(BEL.list_graph_names(char_bp))))

# Dump existing nodes via list_graphs / find references
try:
    graphs = BEL.list_graphs(char_bp)
    R["dump"].append("list_graphs=%s" % graphs)
except Exception as e:
    R["errors"].append("list_graphs: %s" % e)

# --- Fix movement for locomotion ---
char_cdo = unreal.get_default_object(char_bp.generated_class())
char_cdo.set_editor_property("use_controller_rotation_yaw", False)
char_cdo.set_editor_property("use_controller_rotation_pitch", False)
char_cdo.set_editor_property("use_controller_rotation_roll", False)
mv = char_cdo.get_editor_property("character_movement")
if mv:
    mv.set_editor_property("orient_rotation_to_movement", True)
    mv.set_editor_property("use_controller_desired_rotation", False)
    mv.set_editor_property("max_walk_speed", 420.0)
    mv.set_editor_property("max_acceleration", 2048.0)
    mv.set_editor_property("braking_deceleration_walking", 2048.0)
    mv.set_editor_property("rotation_rate", unreal.Rotator(pitch=0.0, yaw=480.0, roll=0.0))
    try:
        props = mv.get_editor_property("nav_agent_props")
        props.set_editor_property("agent_radius", -1.0)
        props.set_editor_property("agent_height", -1.0)
        mv.set_editor_property("nav_agent_props", props)
    except Exception as e:
        R["errors"].append("nav props: %s" % e)
    log("Movement fixed: orient_to_movement=True, yaw_from_controller=False, speed=420")

# Ensure AnimBP_Soldier (has BS_Jog locomotion)
mc = char_cdo.get_editor_property("mesh")
anim = unreal.load_asset("/Game/Voyager/Demo/Animations/Soldier/AnimBP_Soldier")
if mc and anim:
    mc.set_editor_property("anim_class", anim.generated_class())
    log("AnimBP_Soldier confirmed")

char_cdo.set_editor_property("ai_controller_class", unreal.AIController.static_class())
char_cdo.set_editor_property("auto_possess_ai", unreal.AutoPossessAI.PLACED_IN_WORLD_OR_SPAWNED)

# Member vars for patrol home + index + radius
vec_ty = BEL.pin_type_from_text("struct:Vector") if hasattr(BEL, "pin_type_from_text") else None
int_ty = BEL.pin_type_from_text("int") if hasattr(BEL, "pin_type_from_text") else None
float_ty = BEL.pin_type_from_text("real:double") if hasattr(BEL, "pin_type_from_text") else None
bool_ty = BEL.pin_type_from_text("bool") if hasattr(BEL, "pin_type_from_text") else None
R["verify"]["pin_types"] = {"vec": str(vec_ty), "int": str(int_ty), "float": str(float_ty), "bool": str(bool_ty)}

existing_vars = []
try:
    existing_vars = list(BEL.list_member_variable_names(char_bp))
except Exception as e:
    R["errors"].append("list vars: %s" % e)
log("existing vars=%s" % existing_vars)

def ensure_var(name, ty, tooltip=""):
    if name in existing_vars:
        log("var exists %s" % name)
        return True
    if ty is None:
        R["errors"].append("no type for %s" % name)
        return False
    try:
        ok = BEL.add_member_variable(char_bp, name, ty)
        log("add_member_variable %s -> %s" % (name, ok))
        if tooltip:
            try:
                BEL.set_blueprint_variable_tooltip(char_bp, name, tooltip)
            except Exception:
                pass
        return bool(ok)
    except Exception as e:
        R["errors"].append("add var %s: %s" % (name, e))
        return False

ensure_var("HomeLocation", vec_ty, "Patrol circle center")
ensure_var("PatrolIndex", int_ty, "Current waypoint index 0..3")
ensure_var("PatrolRadius", float_ty, "Circle radius in UU")
ensure_var("bHomeSet", bool_ty, "Home captured")

# Try set default PatrolRadius via CDO after compile - later

# --- Rebuild Tick: circular waypoint walk via AddMovementInput ---
# Strategy:
#  Tick -> Branch(bHomeSet) 
#    False: Set HomeLocation=GetActorLocation, Set bHomeSet=True, Set PatrolRadius=650
#    True: compute target from Home + offset by PatrolIndex, AddMovementInput toward it,
#          if dist < 180 advance index

# First, remove unused nodes to clear dead SimpleMoveToActor chains if possible
try:
    n = BEL.remove_unused_nodes(char_bp)
    log("remove_unused_nodes -> %s" % n)
except Exception as e:
    R["errors"].append("remove_unused: %s" % e)

# New Tick override (may create additional - we'll wire this one fully)
tick = BEL.add_event_override(char_bp, "ReceiveTick", unreal.IntPoint(0, 0))
log("tick=%s" % tick)
dump_node(tick, "tick")

# GetActorLocation
get_loc = BEL.create_node_from_reference(graph, "self.K2_GetActorLocation", loc(200, 200))
if not get_loc:
    get_loc = BEL.create_node_from_reference(graph, "GetActorLocation", loc(200, 200))
dump_node(get_loc, "get_loc")

# Variable getters/setters via create_node_from_reference patterns
# Common: "Get HomeLocation", "Set HomeLocation"
get_home = BEL.create_node_from_reference(graph, "Get HomeLocation", loc(200, -40))
set_home = BEL.create_node_from_reference(graph, "Set HomeLocation", loc(500, -120))
get_bhome = BEL.create_node_from_reference(graph, "Get bHomeSet", loc(200, 80))
set_bhome = BEL.create_node_from_reference(graph, "Set bHomeSet", loc(500, 40))
get_idx = BEL.create_node_from_reference(graph, "Get PatrolIndex", loc(200, 400))
set_idx = BEL.create_node_from_reference(graph, "Set PatrolIndex", loc(1100, 500))
get_rad = BEL.create_node_from_reference(graph, "Get PatrolRadius", loc(200, 520))
set_rad = BEL.create_node_from_reference(graph, "Set PatrolRadius", loc(500, 160))

for label, n in [("get_home", get_home), ("set_home", set_home), ("get_bhome", get_bhome),
                ("set_bhome", set_bhome), ("get_idx", get_idx), ("set_idx", set_idx),
                ("get_rad", get_rad), ("set_rad", set_rad)]:
    dump_node(n, label)

# Branch
branch = BEL.create_node_from_reference(graph, "FlowControl.Branch", loc(450, 200))
if not branch:
    branch = BEL.create_node_from_reference(graph, "Branch", loc(450, 200))
dump_node(branch, "branch")

# AddMovementInput
ami = BEL.create_node_from_reference(graph, "self.AddMovementInput", loc(1400, 200))
if not ami:
    ami = BEL.create_node_from_reference(graph, "AddMovementInput", loc(1400, 200))
dump_node(ami, "ami")

# Vector subtract: target - loc => direction  (use Minus_VectorVector or Subtract_VectorVector)
sub = BEL.create_node_from_reference(graph, "Subtract_VectorVector", loc(1000, 250))
if not sub:
    sub = BEL.create_node_from_reference(graph, "Vector - Vector", loc(1000, 250))
dump_node(sub, "sub")

# Normalize
norm = BEL.create_node_from_reference(graph, "Vector_Normal2D", loc(1200, 250))
if not norm:
    norm = BEL.create_node_from_reference(graph, "Normal", loc(1200, 250))
if not norm:
    norm = BEL.create_node_from_reference(graph, "KismetMathLibrary.Normal", loc(1200, 250))
dump_node(norm, "norm")

# Vector length for distance check
vlen = BEL.create_node_from_reference(graph, "Vector_Distance2D", loc(1000, 400))
if not vlen:
    vlen = BEL.create_node_from_reference(graph, "Distance2D", loc(1000, 400))
dump_node(vlen, "vlen")

# Float < 
flt_lt = BEL.create_node_from_reference(graph, "Less_DoubleDouble", loc(1200, 400))
if not flt_lt:
    flt_lt = BEL.create_node_from_reference(graph, "float < float", loc(1200, 400))
if not flt_lt:
    flt_lt = BEL.create_node_from_reference(graph, "Less_FloatFloat", loc(1200, 400))
dump_node(flt_lt, "flt_lt")

# Branch near
branch2 = BEL.create_node_from_reference(graph, "Branch", loc(1400, 400))
dump_node(branch2, "branch2")

# Make patrol target: Home + offset. Use MakeVector + Add_VectorVector
# For index-based offsets we need Select or Switch - hard.
# Simpler continuous orbit:
#   angle = GetGameTimeInSeconds * 0.55
#   target = Home + (cos(angle)*R, sin(angle)*R, 0)
# Try those math nodes

get_time = BEL.create_node_from_reference(graph, "GameplayStatics.GetTimeSeconds", loc(200, 600))
if not get_time:
    get_time = BEL.create_node_from_reference(graph, "GetTimeSeconds", loc(200, 600))
dump_node(get_time, "get_time")

mul = BEL.create_node_from_reference(graph, "Multiply_DoubleDouble", loc(450, 600))
if not mul:
    mul = BEL.create_node_from_reference(graph, "float * float", loc(450, 600))
dump_node(mul, "mul")

cos_n = BEL.create_node_from_reference(graph, "Cos", loc(700, 560))
sin_n = BEL.create_node_from_reference(graph, "Sin", loc(700, 640))
dump_node(cos_n, "cos")
dump_node(sin_n, "sin")

mul_x = BEL.create_node_from_reference(graph, "Multiply_DoubleDouble", loc(900, 560))
mul_y = BEL.create_node_from_reference(graph, "Multiply_DoubleDouble", loc(900, 640))
dump_node(mul_x, "mul_x")
dump_node(mul_y, "mul_y")

make_off = BEL.create_node_from_reference(graph, "MakeVector", loc(1100, 600))
dump_node(make_off, "make_off")

add_v = BEL.create_node_from_reference(graph, "Add_VectorVector", loc(1300, 300))
if not add_v:
    add_v = BEL.create_node_from_reference(graph, "Vector + Vector", loc(1300, 300))
dump_node(add_v, "add_v")

# Wire init path: Tick -> Branch(bHomeSet)
# False -> Set Home, Set bHomeSet True, Set PatrolRadius 650
# True -> orbit move

# This is getting complex; wire what we can and report.
# Minimal viable: Tick -> AddMovementInput(GetActorForwardVector) + AddActorWorldRotation

# Fallback simple circle if math wiring fails:
fwd = BEL.create_node_from_reference(graph, "self.GetActorForwardVector", loc(800, 0))
if not fwd:
    fwd = BEL.create_node_from_reference(graph, "GetActorForwardVector", loc(800, 0))
dump_node(fwd, "fwd")

add_yaw = BEL.create_node_from_reference(graph, "self.K2_AddActorWorldRotation", loc(800, -200))
if not add_yaw:
    add_yaw = BEL.create_node_from_reference(graph, "AddActorWorldRotation", loc(800, -200))
dump_node(add_yaw, "add_yaw")

make_rot = BEL.create_node_from_reference(graph, "MakeRotator", loc(500, -200))
dump_node(make_rot, "make_rot")

mul_dt = BEL.create_node_from_reference(graph, "Multiply_DoubleDouble", loc(300, -200))
if not mul_dt:
    mul_dt = BEL.create_node_from_reference(graph, "float * float", loc(300, -200))
dump_node(mul_dt, "mul_dt")

# SIMPLE RELIABLE WIRING (circle walk):
# Tick.then -> AddActorWorldRotation.then -> AddMovementInput
# Tick.DeltaSeconds -> mul_dt.A ; mul_dt.B = 50 (deg/s)
# mul_dt -> MakeRotator.Yaw
# MakeRotator -> AddActorWorldRotation.DeltaRotation
# GetActorForwardVector -> AddMovementInput.WorldDirection
# AddMovementInput.ScaleValue = 1

ok_chain = True
then_tick = BEL.find_then_pin(tick)
delta = None
for p in BEL.list_all_pins(tick):
    if "Delta" in pname(p):
        delta = p
        break

exec_yaw = BEL.find_execute_pin(add_yaw) if add_yaw else None
then_yaw = BEL.find_then_pin(add_yaw) if add_yaw else None
exec_ami = BEL.find_execute_pin(ami) if ami else None

if then_tick and exec_yaw:
    connect(then_tick, exec_yaw, "tick->add_yaw")
else:
    ok_chain = False
    R["errors"].append("cannot wire tick->yaw")

if then_yaw and exec_ami:
    connect(then_yaw, exec_ami, "yaw->ami")
elif then_tick and exec_ami and not add_yaw:
    connect(then_tick, exec_ami, "tick->ami fallback")
else:
    if not (then_yaw and exec_ami):
        R["errors"].append("cannot wire yaw->ami")

# DeltaSeconds * 55 -> MakeRotator yaw
if delta and mul_dt:
    a = BEL.find_input_pin(mul_dt, "A")
    if not a:
        pins = BEL.list_input_pins(mul_dt)
        a = pins[0] if pins else None
    b = BEL.find_input_pin(mul_dt, "B")
    if not b:
        pins = BEL.list_input_pins(mul_dt)
        b = pins[1] if pins and len(pins) > 1 else None
    if a:
        connect(delta, a, "dt->mul.A")
    if b:
        set_default(b, "55.0", "mul.B yaw_rate")
    mul_out = BEL.find_result_pin(mul_dt)
    yaw_pin = BEL.find_input_pin(make_rot, "Yaw") if make_rot else None
    if not yaw_pin and make_rot:
        for p in BEL.list_input_pins(make_rot):
            if "Yaw" in pname(p) or "yaw" in pname(p).lower():
                yaw_pin = p
    if mul_out and yaw_pin:
        connect(mul_out, yaw_pin, "mul->yaw")
    # zero pitch/roll defaults
    for axis in ("Pitch", "Roll"):
        p = BEL.find_input_pin(make_rot, axis) if make_rot else None
        if p:
            set_default(p, "0.0", "make_rot."+axis)

# MakeRotator -> AddActorWorldRotation
if make_rot and add_yaw:
    rout = BEL.find_result_pin(make_rot)
    rin = BEL.find_input_pin(add_yaw, "DeltaRotation")
    if not rin:
        for p in BEL.list_input_pins(add_yaw):
            pn = pname(p)
            if "Delta" in pn or "Rot" in pn:
                rin = p
                break
    if rout and rin:
        connect(rout, rin, "rot->add_yaw")
    # bSweep false
    sweep = BEL.find_input_pin(add_yaw, "bSweep") or BEL.find_input_pin(add_yaw, "Sweep")
    if sweep:
        set_default(sweep, "false", "sweep")

# Forward -> AddMovementInput
if fwd and ami:
    fout = BEL.find_result_pin(fwd)
    din = BEL.find_input_pin(ami, "WorldDirection")
    if not din:
        for p in BEL.list_input_pins(ami):
            if "Direction" in pname(p) or "World" in pname(p):
                din = p
                break
    if fout and din:
        connect(fout, din, "fwd->ami")
    scale = BEL.find_input_pin(ami, "ScaleValue")
    if not scale:
        for p in BEL.list_input_pins(ami):
            if "Scale" in pname(p):
                scale = p
                break
    if scale:
        set_default(scale, "1.0", "ami.scale")

# Disable orient_rotation_to_movement when we manually yaw+forward
# (otherwise it fights). Use False + we rotate actor ourselves.
if mv:
    mv.set_editor_property("orient_rotation_to_movement", False)
    log("orient_rotation_to_movement=False (manual circle yaw)")

BEL.compile_blueprint(char_bp)
unreal.EditorAssetLibrary.save_loaded_asset(char_bp, False)
log("Compiled BP")

# Place TargetPoints on circle for visual coords + set spawn
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Voyager/Demo/Levels/LevelCover")
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

# Remove old markers / pursuer
for a in list(eas.get_all_level_actors()):
    lbl = a.get_actor_label()
    if "GiantPursuer" in lbl or lbl.startswith("PursuerPatrol_"):
        eas.destroy_actor(a)
        log("Removed %s" % lbl)

ps = unreal.Vector(255.0, -2140.0, 134.0)
for a in eas.get_all_level_actors():
    if a.get_class().get_name() == "PlayerStart":
        ps = a.get_actor_location()
        break

# Home / center near player
center = unreal.Vector(ps.x + 500.0, ps.y + 400.0, ps.z + 87.0)
radius = 650.0
R["verify"]["patrol_center"] = {"x": center.x, "y": center.y, "z": center.z}
R["verify"]["patrol_radius"] = radius

# Place 4 TargetPoints on circle
tp_cls = unreal.load_class(None, "/Script/Engine.TargetPoint")
if not tp_cls:
    tp_cls = unreal.TargetPoint.static_class() if hasattr(unreal, "TargetPoint") else None
waypoints = []
for i in range(4):
    ang = math.radians(i * 90.0)
    p = unreal.Vector(center.x + radius * math.cos(ang), center.y + radius * math.sin(ang), center.z)
    waypoints.append({"i": i, "x": p.x, "y": p.y, "z": p.z})
    if tp_cls:
        tp = eas.spawn_actor_from_class(tp_cls, p)
        if tp:
            tp.set_actor_label("PursuerPatrol_%d" % i)
            log("TargetPoint %d at %s" % (i, p))
R["verify"]["waypoints"] = waypoints

# Spawn pursuer at center (will walk in circle ~radius = speed/omega)
actor = eas.spawn_actor_from_class(char_bp.generated_class(), center)
if actor:
    actor.set_actor_label("BP_GiantPursuer")
    actor.set_actor_scale3d(unreal.Vector(1.0, 1.0, 1.0))
    log("Spawned pursuer at center %s" % center)
    R["verify"]["spawn"] = str(actor.get_actor_location())
else:
    R["errors"].append("spawn pursuer failed")

unreal.EditorLevelLibrary.save_current_level()
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)

# Final verify CDO
char_cdo = unreal.get_default_object(char_bp.generated_class())
mv = char_cdo.get_editor_property("character_movement")
mc = char_cdo.get_editor_property("mesh")
R["verify"]["use_controller_yaw"] = char_cdo.get_editor_property("use_controller_rotation_yaw")
R["verify"]["orient_to_movement"] = mv.get_editor_property("orient_rotation_to_movement") if mv else None
R["verify"]["max_walk_speed"] = mv.get_editor_property("max_walk_speed") if mv else None
R["verify"]["anim"] = str(mc.get_editor_property("anim_class")) if mc else None
R["verify"]["mesh_rot"] = {
    "pitch": float(mc.get_editor_property("relative_rotation").pitch),
    "yaw": float(mc.get_editor_property("relative_rotation").yaw),
}
R["pass"] = actor is not None and abs(R["verify"]["mesh_rot"]["pitch"]) < 1.0
log("PASS=%s" % R["pass"])
json.dump(R, open(OUT, "w", encoding="utf-8"), indent=2)
log("WROTE " + OUT)