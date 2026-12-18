# -*- coding: utf-8 -*-
"""Guaranteed chase via AddActorWorldOffset(sweep) + SimpleMoveToActor; verify offset wiring."""
import unreal, json

OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\fix_chase_offset_result.json"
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
        R["errors"].append("missing "+label); return False
    ok = a.try_create_connection(b)
    log("connect %s -> %s" % (label, ok))
    if not ok: R["errors"].append("fail "+label)
    return ok

def set_val(pin, val, label):
    if not pin: return False
    try:
        pin.set_pin_value(str(val)); log("set %s=%s" % (label, pin.get_pin_value())); return True
    except Exception as e:
        R["errors"].append("%s:%s" % (label, e)); return False

def find_in(node, *names):
    if not node: return None
    for n in names:
        p = BEL.find_input_pin(node, n)
        if p: return p
    for p in BEL.list_input_pins(node):
        pn = pname(p).lower()
        for n in names:
            if n.lower() == pn or n.lower() in pn: return p
    return None

SPEED = 161.0
RATE = 0.6325

char_bp = unreal.load_asset("/Game/Voyager/Blueprints/Characters/BP_GiantPursuer")
graph = BEL.find_event_graph(char_bp)

# Clear graph links
for node in list(unreal.ObjectIterator(unreal.EdGraphNode)):
    path = node.get_path_name()
    if "BP_GiantPursuer" not in path or "EventGraph" not in path:
        continue
    for p in BEL.list_all_pins(node):
        try: p.break_pin_links()
        except Exception: pass
BEL.remove_unused_nodes(char_bp)

tick = BEL.add_event_override(char_bp, "ReceiveTick", unreal.IntPoint(0, 0))
# DeltaSeconds pin
delta = None
for p in BEL.list_all_pins(tick):
    if "Delta" in pname(p):
        delta = p; break

gpp = BEL.create_node_from_reference(graph, "GameplayStatics.GetPlayerPawn", unreal.Vector2D(200, 260))
get_self = BEL.create_node_from_reference(graph, "self.K2_GetActorLocation", unreal.Vector2D(200, 60))
get_goal = BEL.create_node_from_reference(graph, "Actor.K2_GetActorLocation", unreal.Vector2D(200, 400))
sub = BEL.create_node_from_reference(graph, "KismetMathLibrary.Subtract_VectorVector", unreal.Vector2D(480, 200))
norm = BEL.create_node_from_reference(graph, "KismetMathLibrary.Normal", unreal.Vector2D(700, 200))
# offset = dir * (speed * dt)
mul_spd = BEL.create_node_from_reference(graph, "KismetMathLibrary.Multiply_DoubleDouble", unreal.Vector2D(480, -40))
mul_vec = BEL.create_node_from_reference(graph, "KismetMathLibrary.Multiply_VectorFloat", unreal.Vector2D(920, 160))
if not mul_vec:
    mul_vec = BEL.create_node_from_reference(graph, "Multiply_VectorFloat", unreal.Vector2D(920, 160))
add_off = BEL.create_node_from_reference(graph, "self.K2_AddActorWorldOffset", unreal.Vector2D(1200, 80))
if not add_off:
    add_off = BEL.create_node_from_reference(graph, "AddActorWorldOffset", unreal.Vector2D(1200, 80))

ctrl = BEL.create_node_from_reference(graph, "self.GetController", unreal.Vector2D(200, -160))
move = BEL.create_node_from_reference(graph, "AIBlueprintHelperLibrary.SimpleMoveToActor", unreal.Vector2D(1200, -120))

log("add_off=%s mul_vec=%s mul_spd=%s" % (add_off, mul_vec, mul_spd))
for label,n in [("add_off",add_off),("mul_vec",mul_vec),("mul_spd",mul_spd),("norm",norm)]:
    if n: R["verify"][label+"_pins"] = [pname(p) for p in BEL.list_all_pins(n)]

# Exec: Tick -> AddOffset -> SimpleMove
connect(BEL.find_then_pin(tick), BEL.find_execute_pin(add_off), "tick->offset")
connect(BEL.find_then_pin(add_off), BEL.find_execute_pin(move), "offset->move")

set_val(find_in(gpp, "PlayerIndex"), "0", "idx")
connect(BEL.find_result_pin(gpp), find_in(get_goal, "self", "Target"), "pawn->getgoal")
connect(BEL.find_result_pin(get_goal), find_in(sub, "A"), "goal->A")
connect(BEL.find_result_pin(get_self), find_in(sub, "B"), "self->B")
connect(BEL.find_result_pin(sub), find_in(norm, "A"), "sub->norm")
set_val(find_in(norm, "Tolerance"), "0.0001", "tol")

# speed * delta
connect(delta, find_in(mul_spd, "A"), "dt->mul")
set_val(find_in(mul_spd, "B"), str(SPEED), "speed")

# dir * scalar
connect(BEL.find_result_pin(norm), find_in(mul_vec, "A"), "norm->mulvec.A")
# B might be named B or in float
bpin = find_in(mul_vec, "B", "InFloat", "float")
connect(BEL.find_result_pin(mul_spd), bpin, "spd->mulvec.B")

connect(BEL.find_result_pin(mul_vec), find_in(add_off, "DeltaLocation", "Delta"), "off->delta")
set_val(find_in(add_off, "bSweep", "Sweep"), "true", "sweep")
set_val(find_in(add_off, "bTeleport", "Teleport"), "false", "teleport")

connect(BEL.find_result_pin(ctrl), find_in(move, "Controller"), "ctrl")
connect(BEL.find_result_pin(gpp), find_in(move, "Goal"), "goal")

# CDO
cdo = unreal.get_default_object(char_bp.generated_class())
mc = cdo.get_editor_property("mesh")
mv = cdo.get_editor_property("character_movement")
walk = unreal.load_asset("/Game/Voyager/Demo/Animations/Soldier/ThirdPerson/Anim_ThirdPersonWalk")
cdo.set_editor_property("use_controller_rotation_yaw", False)
cdo.set_editor_property("ai_controller_class", unreal.AIController.static_class())
cdo.set_editor_property("auto_possess_ai", unreal.AutoPossessAI.PLACED_IN_WORLD_OR_SPAWNED)
mv.set_editor_property("max_walk_speed", SPEED)
mv.set_editor_property("orient_rotation_to_movement", True)
mc.set_editor_property("anim_class", None)
mc.set_editor_property("animation_mode", unreal.AnimationMode.ANIMATION_SINGLE_NODE)
data = mc.get_editor_property("animation_data")
data.set_editor_property("anim_to_play", walk)
data.set_editor_property("saved_looping", True)
data.set_editor_property("saved_playing", True)
data.set_editor_property("saved_play_rate", RATE)
mc.set_editor_property("animation_data", data)

ok = BEL.compile_blueprint(char_bp)
saved = unreal.EditorAssetLibrary.save_loaded_asset(char_bp, False)
log("compile=%s saved=%s" % (ok, saved))

# Verify chain + critical data pins
chain=[]
offset_delta_ok=False
for node in unreal.ObjectIterator(unreal.K2Node_Event):
    if "BP_GiantPursuer" not in node.get_path_name(): continue
    if "Tick" not in title_of(node): continue
    then = BEL.find_then_pin(node)
    if not then: continue
    for cp in then.list_connected_pins():
        o = cp.get_owning_node()
        chain.append(title_of(o))
        # check delta location linked
        dpin = find_in(o, "DeltaLocation", "Delta")
        if dpin and list(dpin.list_connected_pins()):
            offset_delta_ok = True
            R["verify"]["delta_links"]=[title_of(x.get_owning_node())+"."+pname(x) for x in dpin.list_connected_pins()]
        t2 = BEL.find_then_pin(o)
        if t2:
            for cp2 in t2.list_connected_pins():
                chain.append(title_of(cp2.get_owning_node()))
R["verify"]["chain"]=chain
R["verify"]["offset_delta_ok"]=offset_delta_ok
log("chain=%s delta_ok=%s" % (chain, offset_delta_ok))

# Place
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Voyager/Demo/Levels/LevelCover")
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
for a in list(eas.get_all_level_actors()):
    if "GiantPursuer" in a.get_actor_label():
        eas.destroy_actor(a)
ps=unreal.Vector(255,-2140,134)
for a in eas.get_all_level_actors():
    if a.get_class().get_name()=="PlayerStart":
        ps=a.get_actor_location(); break
final=unreal.Vector(ps.x+450, ps.y+350, ps.z+87)
actor=eas.spawn_actor_from_class(char_bp.generated_class(), final)
if actor:
    actor.set_actor_label("BP_GiantPursuer")
    actor.set_actor_scale3d(unreal.Vector(1,1,1))
    # Direct offset smoke (editor): should move immediately
    start=actor.get_actor_location()
    actor.add_actor_world_offset(unreal.Vector(50,0,0), True, False)
    end=actor.get_actor_location()
    R["verify"]["offset_smoke_dist"]=abs(end.x-start.x)+abs(end.y-start.y)
    log("offset smoke dist=%s (start=%s end=%s)" % (R["verify"]["offset_smoke_dist"], start, end))
    # put back near player for gameplay
    actor.set_actor_location(final, False, True)
else:
    R["errors"].append("spawn failed")

# bounds check still good
for a in eas.get_all_level_actors():
    if a.get_class().get_name()=="NavMeshBoundsVolume":
        b=a.get_editor_property("brush_builder")
        R["verify"]["bounds_x"]=b.get_editor_property("x") if b else None

try:
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
except Exception as e:
    R["errors"].append(str(e))
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)

has_offset = any("Offset" in x or "World" in x for x in chain)
has_move = any("SimpleMove" in x.replace(" ","") or "Simple Move" in x for x in chain)
smoke = R["verify"].get("offset_smoke_dist",0) > 1.0
R["pass"]=bool(saved and has_offset and offset_delta_ok and smoke and actor)
log("PASS=%s has_offset=%s delta=%s smoke=%s move=%s" % (R["pass"], has_offset, offset_delta_ok, smoke, has_move))
json.dump(R, open(OUT,"w",encoding="utf-8"), indent=2)
log("WROTE "+OUT)