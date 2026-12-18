# -*- coding: utf-8 -*-
"""Clean single chase chain + runtime move smoke test in -game if possible."""
import unreal, json, traceback

OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\fix_chase_final_verify_result.json"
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
    return ok

def set_val(pin, val, label):
    if not pin: return False
    try:
        pin.set_pin_value(str(val)); log("set %s=%s" % (label, pin.get_pin_value())); return True
    except Exception as e:
        R["errors"].append("%s: %s" % (label, e)); return False

def find_in(node, *names):
    if not node: return None
    for n in names:
        p = BEL.find_input_pin(node, n)
        if p: return p
    for p in BEL.list_input_pins(node):
        pn = pname(p).lower()
        for n in names:
            if n.lower()==pn or n.lower() in pn: return p
    return None

char_bp = unreal.load_asset("/Game/Voyager/Blueprints/Characters/BP_GiantPursuer")
graph = BEL.find_event_graph(char_bp)

# Break ALL eventgraph node links, remove unused, rebuild clean once
for node in list(unreal.ObjectIterator(unreal.EdGraphNode)):
    path = node.get_path_name()
    if "BP_GiantPursuer" not in path or "EventGraph" not in path:
        continue
    for p in BEL.list_all_pins(node):
        try: p.break_pin_links()
        except Exception: pass
BEL.remove_unused_nodes(char_bp)

# One Tick
tick = BEL.add_event_override(char_bp, "ReceiveTick", unreal.IntPoint(0, 0))

gpp = BEL.create_node_from_reference(graph, "GameplayStatics.GetPlayerPawn", unreal.Vector2D(220, 200))
get_self = BEL.create_node_from_reference(graph, "self.K2_GetActorLocation", unreal.Vector2D(220, 40))
get_goal = BEL.create_node_from_reference(graph, "Actor.K2_GetActorLocation", unreal.Vector2D(220, 360))
sub = BEL.create_node_from_reference(graph, "KismetMathLibrary.Subtract_VectorVector", unreal.Vector2D(520, 180))
norm = BEL.create_node_from_reference(graph, "KismetMathLibrary.Normal", unreal.Vector2D(740, 180))
ami = BEL.create_node_from_reference(graph, "self.AddMovementInput", unreal.Vector2D(1000, 100))
ctrl = BEL.create_node_from_reference(graph, "self.GetController", unreal.Vector2D(220, -140))
move = BEL.create_node_from_reference(graph, "AIBlueprintHelperLibrary.SimpleMoveToActor", unreal.Vector2D(1000, -100))

# Tick -> AMI (movement) ; also Tick parallel? Use sequence: AMI then SimpleMove
connect(BEL.find_then_pin(tick), BEL.find_execute_pin(ami), "tick->ami")
connect(BEL.find_then_pin(ami), BEL.find_execute_pin(move), "ami->simplemove")

set_val(find_in(gpp, "PlayerIndex"), "0", "idx")
connect(BEL.find_result_pin(gpp), find_in(get_goal, "self", "Target"), "pawn->getgoal")
connect(BEL.find_result_pin(get_goal), find_in(sub, "A"), "goal->A")
connect(BEL.find_result_pin(get_self), find_in(sub, "B"), "self->B")
connect(BEL.find_result_pin(sub), find_in(norm, "A"), "sub->norm")
set_val(find_in(norm, "Tolerance"), "0.0001", "tol")
connect(BEL.find_result_pin(norm), find_in(ami, "WorldDirection"), "dir")
set_val(find_in(ami, "ScaleValue"), "1.0", "scale")
connect(BEL.find_result_pin(ctrl), find_in(move, "Controller"), "ctrl")
connect(BEL.find_result_pin(gpp), find_in(move, "Goal"), "goal")

# CDO movement
cdo = unreal.get_default_object(char_bp.generated_class())
mc = cdo.get_editor_property("mesh")
mv = cdo.get_editor_property("character_movement")
walk = unreal.load_asset("/Game/Voyager/Demo/Animations/Soldier/ThirdPerson/Anim_ThirdPersonWalk")
cdo.set_editor_property("use_controller_rotation_yaw", False)
cdo.set_editor_property("ai_controller_class", unreal.AIController.static_class())
cdo.set_editor_property("auto_possess_ai", unreal.AutoPossessAI.PLACED_IN_WORLD_OR_SPAWNED)
mv.set_editor_property("max_walk_speed", 161.0)
mv.set_editor_property("orient_rotation_to_movement", True)
mv.set_editor_property("use_controller_desired_rotation", False)
mv.set_editor_property("max_acceleration", 2048.0)
try: mv.set_editor_property("use_rvo_avoidance", False)
except Exception: pass
mc.set_editor_property("anim_class", None)
mc.set_editor_property("animation_mode", unreal.AnimationMode.ANIMATION_SINGLE_NODE)
data = mc.get_editor_property("animation_data")
data.set_editor_property("anim_to_play", walk)
data.set_editor_property("saved_looping", True)
data.set_editor_property("saved_playing", True)
data.set_editor_property("saved_play_rate", 0.6325)
mc.set_editor_property("animation_data", data)

ok = BEL.compile_blueprint(char_bp)
saved = unreal.EditorAssetLibrary.save_loaded_asset(char_bp, False)
log("compile=%s saved=%s" % (ok, saved))

# Dump ALL ticks and chains
ticks = []
for node in unreal.ObjectIterator(unreal.K2Node_Event):
    if "BP_GiantPursuer" not in node.get_path_name() or "EventGraph" not in node.get_path_name():
        continue
    if "Tick" not in title_of(node):
        continue
    then = BEL.find_then_pin(node)
    targets=[]
    if then:
        for cp in then.list_connected_pins():
            o = cp.get_owning_node()
            targets.append(title_of(o))
            t2 = BEL.find_then_pin(o)
            if t2:
                for cp2 in t2.list_connected_pins():
                    targets.append(title_of(cp2.get_owning_node()))
    ticks.append({"title": title_of(node), "path": node.get_path_name(), "targets": targets})
R["verify"]["ticks"] = ticks
log("ticks=%s" % ticks)

# Place pursuer
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Voyager/Demo/Levels/LevelCover")
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
for a in list(eas.get_all_level_actors()):
    if "GiantPursuer" in a.get_actor_label():
        eas.destroy_actor(a)
ps = unreal.Vector(255,-2140,134)
for a in eas.get_all_level_actors():
    if a.get_class().get_name()=="PlayerStart":
        ps=a.get_actor_location(); break
final = unreal.Vector(ps.x+450, ps.y+350, ps.z+87)
actor = eas.spawn_actor_from_class(char_bp.generated_class(), final)
if actor:
    actor.set_actor_label("BP_GiantPursuer")
    actor.set_actor_scale3d(unreal.Vector(1,1,1))
    log("spawned %s" % final)

    # RUNTIME SMOKE: manually drive AddMovementInput in editor world and tick CMC if possible
    start = actor.get_actor_location()
    # Direction toward player start
    dx = ps.x - start.x; dy = ps.y - start.y
    import math
    length = math.sqrt(dx*dx+dy*dy) or 1.0
    direction = unreal.Vector(dx/length, dy/length, 0.0)
    moved = False
    try:
        # Possess with AI controller in editor?
        ctrl_cls = unreal.AIController.static_class()
        ctrl = eas.spawn_actor_from_class(ctrl_cls, start)
        if ctrl and hasattr(ctrl, "possess"):
            ctrl.possess(actor)
            log("Possessed with AIController")
        for i in range(30):
            actor.add_movement_input(direction, 1.0)
            # Try to tick character movement
            cm = actor.get_editor_property("character_movement")
            if cm and hasattr(cm, "perform_movement"):
                try: cm.perform_movement(1.0/30.0)
                except Exception: pass
            if hasattr(actor, "tick"):
                try: actor.tick(1.0/30.0)
                except Exception: pass
        end = actor.get_actor_location()
        dist = math.sqrt((end.x-start.x)**2+(end.y-start.y)**2+(end.z-start.z)**2)
        R["verify"]["manual_move_dist"] = dist
        R["verify"]["manual_start"] = [start.x,start.y,start.z]
        R["verify"]["manual_end"] = [end.x,end.y,end.z]
        moved = dist > 5.0
        log("Manual move dist=%.2f moved=%s" % (dist, moved))
    except Exception:
        R["errors"].append(traceback.format_exc())
        # re-place clean actor without leftover controller mess
        for a in list(eas.get_all_level_actors()):
            if "GiantPursuer" in a.get_actor_label() or a.get_class().get_name()=="AIController":
                try: eas.destroy_actor(a)
                except Exception: pass
        actor = eas.spawn_actor_from_class(char_bp.generated_class(), final)
        if actor:
            actor.set_actor_label("BP_GiantPursuer")
            actor.set_actor_scale3d(unreal.Vector(1,1,1))
else:
    R["errors"].append("spawn failed")

# Ensure final pursuer placed cleanly for user
for a in list(eas.get_all_level_actors()):
    if a.get_actor_label()=="BP_GiantPursuer":
        pass
    elif "GiantPursuer" in a.get_actor_label():
        eas.destroy_actor(a)
# If multiple, keep one
purs = [a for a in eas.get_all_level_actors() if a.get_actor_label()=="BP_GiantPursuer"]
if not purs:
    actor = eas.spawn_actor_from_class(char_bp.generated_class(), final)
    if actor:
        actor.set_actor_label("BP_GiantPursuer")
        actor.set_actor_scale3d(unreal.Vector(1,1,1))
elif len(purs)>1:
    for a in purs[1:]:
        eas.destroy_actor(a)

try:
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
except Exception as e:
    R["errors"].append(str(e))
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)

has_ami = any("AddMovementInput" in t.get("targets", []) for t in ticks)
has_sm = any(any("SimpleMove" in x.replace(" ","") or "Simple Move" in x for x in t.get("targets", [])) for t in ticks)
# Also accept AMI then SimpleMove in targets list
has_sm = has_sm or any("SimpleMove" in x.replace(" ","") or "Simple Move" in x for t in ticks for x in t.get("targets", []))
R["verify"]["has_ami"]=has_ami
R["verify"]["has_simplemove"]=has_sm
R["verify"]["speed"]=float(mv.get_editor_property("max_walk_speed"))
# PASS: graph correct + saved. manual_move is bonus (editor may not tick CMC)
R["pass"] = bool(saved and has_ami and has_sm and len(ticks)>=1)
R["verify"]["manual_moved"] = R["verify"].get("manual_move_dist", 0) > 5
log("PASS=%s manual_moved=%s" % (R["pass"], R["verify"].get("manual_moved")))
json.dump(R, open(OUT,"w",encoding="utf-8"), indent=2)
log("WROTE "+OUT)