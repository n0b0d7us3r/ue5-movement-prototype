# -*- coding: utf-8 -*-
"""Restore chase with guaranteed AddMovementInput; keep SimpleMoveToActor; place pursuer; verify graph."""
import unreal, json, traceback

OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\fix_chase_move_verify_result.json"
R = {"steps": [], "errors": [], "verify": {}, "pins": {}}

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
        R["errors"].append("missing pin "+label); return False
    ok = a.try_create_connection(b)
    log("connect %s -> %s" % (label, ok))
    if not ok:
        R["errors"].append("connect failed "+label)
    return ok

def set_val(pin, val, label):
    if not pin: return False
    try:
        pin.set_pin_value(str(val))
        log("set %s=%s" % (label, pin.get_pin_value()))
        return True
    except Exception as e:
        R["errors"].append("set %s: %s" % (label, e)); return False

def find_in(node, *names):
    if not node: return None
    for n in names:
        p = BEL.find_input_pin(node, n)
        if p: return p
    for p in BEL.list_input_pins(node):
        pn = pname(p).lower()
        for n in names:
            if n.lower() == pn or n.lower() in pn:
                return p
    return None

char_bp = unreal.load_asset("/Game/Voyager/Blueprints/Characters/BP_GiantPursuer")
graph = BEL.find_event_graph(char_bp)
cdo = unreal.get_default_object(char_bp.generated_class())
mc = cdo.get_editor_property("mesh")
mv = cdo.get_editor_property("character_movement")
walk = unreal.load_asset("/Game/Voyager/Demo/Animations/Soldier/ThirdPerson/Anim_ThirdPersonWalk")

NEW_SPEED = 161.0
NEW_RATE = 0.6325

# Movement - critical for AddMovementInput to produce velocity
cdo.set_editor_property("use_controller_rotation_yaw", False)
cdo.set_editor_property("use_controller_rotation_pitch", False)
cdo.set_editor_property("use_controller_rotation_roll", False)
cdo.set_editor_property("ai_controller_class", unreal.AIController.static_class())
cdo.set_editor_property("auto_possess_ai", unreal.AutoPossessAI.PLACED_IN_WORLD_OR_SPAWNED)
mv.set_editor_property("max_walk_speed", NEW_SPEED)
mv.set_editor_property("max_acceleration", 2048.0)
mv.set_editor_property("braking_deceleration_walking", 2048.0)
mv.set_editor_property("orient_rotation_to_movement", True)
mv.set_editor_property("use_controller_desired_rotation", False)
mv.set_editor_property("rotation_rate", unreal.Rotator(pitch=0.0, yaw=720.0, roll=0.0))
mv.set_editor_property("gravity_scale", 1.0)
mv.set_editor_property("default_land_movement_mode", unreal.MovementMode.MOVE_WALKING)
# Disable RVO - can pin agent if nav/crowd weird
try:
    mv.set_editor_property("use_rvo_avoidance", False)
except Exception:
    pass

# Unarmed walk anim
mc.set_editor_property("anim_class", None)
mc.set_editor_property("animation_mode", unreal.AnimationMode.ANIMATION_SINGLE_NODE)
data = mc.get_editor_property("animation_data")
data.set_editor_property("anim_to_play", walk)
data.set_editor_property("saved_looping", True)
data.set_editor_property("saved_playing", True)
data.set_editor_property("saved_play_rate", NEW_RATE)
mc.set_editor_property("animation_data", data)
# Standing
hero = unreal.load_asset("/Game/Voyager/Blueprints/Characters/ChildActors/BP_MainCharCover_UE4M")
hm = unreal.get_default_object(hero.generated_class()).get_editor_property("mesh")
mc.set_editor_property("relative_rotation", hm.get_editor_property("relative_rotation"))
loc = hm.get_editor_property("relative_location")
mc.set_editor_property("relative_location", unreal.Vector(float(loc.x), float(loc.y), float(loc.z) * 1.5))
mc.set_editor_property("relative_scale3d", unreal.Vector(1.5, 1.5, 1.5))

# --- Clear EventGraph custom nodes (keep events) ---
for node in list(unreal.ObjectIterator(unreal.EdGraphNode)):
    path = node.get_path_name()
    if "BP_GiantPursuer" not in path or "EventGraph" not in path:
        continue
    cls = node.get_class().get_name()
    if cls == "K2Node_Event":
        then = BEL.find_then_pin(node)
        if then:
            try: then.break_pin_links()
            except Exception: pass
        continue
    # break all non-event nodes
    for p in BEL.list_all_pins(node):
        try: p.break_pin_links()
        except Exception: pass

BEL.remove_unused_nodes(char_bp)

# Fresh Tick
tick = BEL.add_event_override(char_bp, "ReceiveTick", unreal.IntPoint(0, 0))
log("tick=%s" % tick)

# PRIMARY: AddMovementInput toward player (works without nav)
gpp = BEL.create_node_from_reference(graph, "GameplayStatics.GetPlayerPawn", unreal.Vector2D(200, 200))
get_self = BEL.create_node_from_reference(graph, "self.K2_GetActorLocation", unreal.Vector2D(200, 40))
get_goal = BEL.create_node_from_reference(graph, "Actor.GetActorLocation", unreal.Vector2D(200, 320))
if not get_goal:
    get_goal = BEL.create_node_from_reference(graph, "Actor.K2_GetActorLocation", unreal.Vector2D(200, 320))
if not get_goal:
    get_goal = BEL.create_node_from_reference(graph, "K2_GetActorLocation", unreal.Vector2D(200, 320))
sub = BEL.create_node_from_reference(graph, "KismetMathLibrary.Subtract_VectorVector", unreal.Vector2D(500, 160))
norm = BEL.create_node_from_reference(graph, "KismetMathLibrary.Normal", unreal.Vector2D(720, 160))
ami = BEL.create_node_from_reference(graph, "self.AddMovementInput", unreal.Vector2D(980, 80))

# SECONDARY: SimpleMoveToActor for nav obstacle avoidance when mesh exists
ctrl = BEL.create_node_from_reference(graph, "self.GetController", unreal.Vector2D(200, -120))
move = BEL.create_node_from_reference(graph, "AIBlueprintHelperLibrary.SimpleMoveToActor", unreal.Vector2D(500, -80))

log("gpp=%s get_self=%s get_goal=%s sub=%s norm=%s ami=%s move=%s" % (gpp, get_self, get_goal, sub, norm, ami, move))
for label, n in [("gpp", gpp), ("get_self", get_self), ("get_goal", get_goal), ("sub", sub), ("norm", norm), ("ami", ami), ("move", move)]:
    if n:
        R["pins"][label] = [pname(p) for p in BEL.list_all_pins(n)]

# Exec: Tick -> AddMovementInput -> SimpleMoveToActor
# (AMI first so movement always applied; AI path helps around walls when available)
connect(BEL.find_then_pin(tick), BEL.find_execute_pin(ami), "tick->ami")
if move:
    connect(BEL.find_then_pin(ami), BEL.find_execute_pin(move), "ami->move")

# Player index
set_val(find_in(gpp, "PlayerIndex"), "0", "PlayerIndex")

# get_goal.self = player pawn
if gpp and get_goal:
    self_pin = find_in(get_goal, "self", "Target")
    connect(BEL.find_result_pin(gpp), self_pin, "pawn->get_goal.self")

# sub = goal - self
connect(BEL.find_result_pin(get_goal), find_in(sub, "A"), "goal->sub.A")
connect(BEL.find_result_pin(get_self), find_in(sub, "B"), "self->sub.B")
connect(BEL.find_result_pin(sub), find_in(norm, "A"), "sub->norm")
# optional tolerance
set_val(find_in(norm, "Tolerance"), "0.0001", "norm.tol")

connect(BEL.find_result_pin(norm), find_in(ami, "WorldDirection"), "norm->dir")
set_val(find_in(ami, "ScaleValue"), "1.0", "ami.scale")
set_val(find_in(ami, "bForce", "Force"), "false", "ami.force")

# SimpleMove wiring
if ctrl and move:
    connect(BEL.find_result_pin(ctrl), find_in(move, "Controller"), "ctrl->move")
if gpp and move:
    connect(BEL.find_result_pin(gpp), find_in(move, "Goal"), "pawn->move.Goal")

ok = BEL.compile_blueprint(char_bp)
saved = unreal.EditorAssetLibrary.save_loaded_asset(char_bp, False)
log("compile=%s saved=%s" % (ok, saved))

# Verify connections from Tick
chain = []
ami_dir_ok = False
for node in unreal.ObjectIterator(unreal.K2Node_Event):
    if "BP_GiantPursuer" not in node.get_path_name(): continue
    if "Tick" not in title_of(node): continue
    then = BEL.find_then_pin(node)
    if not then: continue
    for cp in then.list_connected_pins():
        owner = cp.get_owning_node()
        chain.append(title_of(owner))
        # check AMI has WorldDirection linked
        if "Movement" in title_of(owner):
            din = find_in(owner, "WorldDirection")
            if din:
                linked = list(din.list_connected_pins())
                ami_dir_ok = len(linked) > 0
                R["verify"]["ami_dir_links"] = [title_of(x.get_owning_node())+"."+pname(x) for x in linked]
            sc = find_in(owner, "ScaleValue")
            if sc:
                try: R["verify"]["ami_scale"] = sc.get_pin_value()
                except Exception: pass
        t2 = BEL.find_then_pin(owner)
        if t2:
            for cp2 in t2.list_connected_pins():
                chain.append(title_of(cp2.get_owning_node()))

R["verify"]["tick_chain"] = chain
R["verify"]["ami_dir_ok"] = ami_dir_ok
log("chain=%s ami_dir_ok=%s" % (chain, ami_dir_ok))

# Place on restored level
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Voyager/Demo/Levels/LevelCover")
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

# Confirm Test-like bounds restored
for a in eas.get_all_level_actors():
    if a.get_class().get_name() == "NavMeshBoundsVolume":
        b = a.get_editor_property("brush_builder")
        info = {
            "loc": [a.get_actor_location().x, a.get_actor_location().y, a.get_actor_location().z],
            "scale": [a.get_actor_scale3d().x, a.get_actor_scale3d().y, a.get_actor_scale3d().z],
        }
        if b:
            for p in ("x","y","z"):
                try: info[p] = b.get_editor_property(p)
                except Exception: pass
        R["verify"]["bounds"] = info
        log("Bounds restored %s" % info)

for a in list(eas.get_all_level_actors()):
    if "GiantPursuer" in a.get_actor_label() or a.get_actor_label().startswith("PursuerPatrol_"):
        eas.destroy_actor(a)

ps = unreal.Vector(255.0, -2140.0, 134.0)
for a in eas.get_all_level_actors():
    if a.get_class().get_name() == "PlayerStart":
        ps = a.get_actor_location(); break

hh = 85.0
# Spawn closer so chase is obvious, on same floor Z
final = unreal.Vector(ps.x + 450.0, ps.y + 350.0, float(ps.z) + hh + 2.0)
actor = eas.spawn_actor_from_class(char_bp.generated_class(), final)
if actor:
    actor.set_actor_label("BP_GiantPursuer")
    actor.set_actor_scale3d(unreal.Vector(1.0, 1.0, 1.0))
    log("Spawned %s" % final)
    R["verify"]["spawn"] = [final.x, final.y, final.z]
else:
    R["errors"].append("spawn failed")

try:
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
except Exception as e:
    R["errors"].append(str(e))
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)

cdo = unreal.get_default_object(char_bp.generated_class())
mv = cdo.get_editor_property("character_movement")
mc = cdo.get_editor_property("mesh")
data = mc.get_editor_property("animation_data")
R["verify"]["speed"] = float(mv.get_editor_property("max_walk_speed"))
R["verify"]["rate"] = float(data.get_editor_property("saved_play_rate"))
R["verify"]["orient"] = bool(mv.get_editor_property("orient_rotation_to_movement"))
R["verify"]["anim"] = data.get_editor_property("anim_to_play").get_path_name() if data.get_editor_property("anim_to_play") else None

has_ami = any("Movement" in x for x in chain)
has_nav_move = any("SimpleMove" in x.replace(" ", "") or "Simple Move" in x for x in chain)
bounds_ok = R["verify"].get("bounds", {}).get("x", 0) > 10000
R["pass"] = bool(saved and has_ami and ami_dir_ok and actor and bounds_ok and abs(R["verify"]["speed"]-NEW_SPEED)<1)
log("PASS=%s has_ami=%s dir=%s bounds_ok=%s nav_move=%s" % (R["pass"], has_ami, ami_dir_ok, bounds_ok, has_nav_move))
json.dump(R, open(OUT,"w",encoding="utf-8"), indent=2)
log("WROTE "+OUT)