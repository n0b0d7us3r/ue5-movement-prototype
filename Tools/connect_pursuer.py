# -*- coding: utf-8 -*-
import unreal, json, traceback

OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\connect_pursuer_result.json"
R = {"steps": [], "errors": []}
def log(m):
    print(m); unreal.log(m); R["steps"].append(m)

BEL = unreal.BlueprintEditorLibrary
ai_bp = unreal.load_asset("/Game/Voyager/Blueprints/Characters/BP_GiantPursuerAI")
char_bp = unreal.load_asset("/Game/Voyager/Blueprints/Characters/BP_GiantPursuer")
ai_graph = BEL.find_event_graph(ai_bp)

def loc(x,y):
    return unreal.Vector2D(float(x), float(y))

def pin_name(p):
    try:
        return str(p.get_pin_name())
    except Exception:
        return "?"

def dump(node, label):
    pins = list(BEL.list_all_pins(node))
    info = [(pin_name(p), str(p.get_pin_direction())) for p in pins]
    log("%s pins=%s" % (label, info))
    return pins

def connect(a, b, label):
    # try_create_connection returns bool or result object
    try:
        res = a.try_create_connection(b)
        log("connect %s -> %s" % (label, res))
        return res
    except Exception as e:
        # maybe reverse
        try:
            res = b.try_create_connection(a)
            log("connect(rev) %s -> %s" % (label, res))
            return res
        except Exception as e2:
            raise RuntimeError("%s failed: %s | %s" % (label, e, e2))

# Clean duplicate nodes: rebuild graph wiring carefully
# Get tick
tick = BEL.add_event_override(ai_bp, "ReceiveTick", unreal.IntPoint(0, 0))
log("tick=%s" % tick)

# Find existing CallFunction nodes or recreate
# Remove unused first? safer to create fresh uniquely positioned nodes
gpp = BEL.create_node_from_reference(ai_graph, "GameplayStatics.GetPlayerPawn", loc(400, 200))
move = BEL.create_node_from_reference(ai_graph, "AIBlueprintHelperLibrary.SimpleMoveToActor", loc(800, 0))
# Self for controller - AIController is self
# SimpleMoveToActor(Controller, Goal) - Controller pin can take AIController self
self_pin_on_move = BEL.find_self_pin(move)  # might be target self for library
dump(tick, "tick")
dump(gpp, "gpp")
dump(move, "move")

then = BEL.find_then_pin(tick)
exec_in = BEL.find_execute_pin(move)
ret = BEL.find_result_pin(gpp)
# Find Goal / Controller by name
goal = BEL.find_input_pin(move, "Goal")
ctrl = BEL.find_input_pin(move, "Controller")
log("then=%s exec=%s ret=%s goal=%s ctrl=%s" % (
    pin_name(then) if then else None,
    pin_name(exec_in) if exec_in else None,
    pin_name(ret) if ret else None,
    pin_name(goal) if goal else None,
    pin_name(ctrl) if ctrl else None,
))

try:
    connect(then, exec_in, "Tick.then->Move.execute")
except Exception as e:
    R["errors"].append(str(e))

# Controller: use self from move's Target? For static library, Controller is input.
# Create GetSelf / self reference
self_node = BEL.create_node_from_reference(ai_graph, "self", loc(400, -50))
if self_node:
    dump(self_node, "self")
    self_out = BEL.find_result_pin(self_node) or BEL.find_output_pin_by_index(self_node, 0)
    if ctrl and self_out:
        try:
            connect(self_out, ctrl, "self->Controller")
        except Exception as e:
            R["errors"].append("ctrl: %s" % e)
    elif ctrl:
        # Try find_self_pin on move as auto
        pass

if ret and goal:
    try:
        connect(ret, goal, "Pawn->Goal")
    except Exception as e:
        R["errors"].append("goal: %s" % e)

# Enable tick on AIController
ai_cdo = unreal.get_default_object(ai_bp.generated_class())
try:
    # AIControllers tick by default when possessed often
    ai_cdo.set_editor_property("b_wants_player_state", False)
except Exception:
    pass

BEL.compile_blueprint(ai_bp)
BEL.compile_blueprint(char_bp)
# verify compile status
unreal.EditorAssetLibrary.save_loaded_asset(ai_bp, False)
unreal.EditorAssetLibrary.save_loaded_asset(char_bp, False)
log("Saved")

# Confirm actor still in level
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Voyager/Demo/Levels/LevelCover")
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
found = []
for a in eas.get_all_level_actors():
    if "GiantPursuer" in a.get_actor_label() or "GiantPursuer" in a.get_class().get_name():
        found.append({"label": a.get_actor_label(), "class": a.get_class().get_name(), "loc": str(a.get_actor_location()), "scale": str(a.get_actor_scale3d())})
R["level_actors"] = found
log("Found in level: %s" % found)

# If missing, respawn
if not found:
    ps = unreal.Vector(255,-2140,134)
    for a in eas.get_all_level_actors():
        if a.get_class().get_name()=="PlayerStart":
            ps=a.get_actor_location(); break
    spawn=unreal.Vector(ps.x+700, ps.y+500, ps.z+100)
    actor=eas.spawn_actor_from_class(char_bp.generated_class(), spawn)
    actor.set_actor_label("BP_GiantPursuer")
    unreal.EditorLevelLibrary.save_current_level()
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    log("Respawned at %s" % spawn)
else:
    # ensure level still saved after BP changes
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)

json.dump(R, open(OUT,"w",encoding="utf-8"), indent=2)
log("WROTE "+OUT)