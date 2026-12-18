# -*- coding: utf-8 -*-
import unreal, json, traceback

OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\wire_pursuer_result.json"
R = {"steps": [], "errors": [], "pins": {}}
def log(m):
    print(m); unreal.log(m); R["steps"].append(m)

BEL = unreal.BlueprintEditorLibrary
char_bp = unreal.load_asset("/Game/Voyager/Blueprints/Characters/BP_GiantPursuer")
ai_bp = unreal.load_asset("/Game/Voyager/Blueprints/Characters/BP_GiantPursuerAI")
ai_graph = BEL.find_event_graph(ai_bp)

def loc(x, y):
    return unreal.Vector2D(float(x), float(y))

def dump_pins(node, label):
    names = []
    try:
        for p in BEL.list_all_pins(node):
            try:
                names.append(str(p.pin_name))
            except Exception:
                names.append(str(p.get_editor_property("pin_name")))
    except Exception as e:
        names = ["ERR:"+str(e)]
    R["pins"][label] = names
    log("Pins %s: %s" % (label, names))
    return names

def get_pin(node, *candidates):
    pins = list(BEL.list_all_pins(node))
    lower_map = {}
    for p in pins:
        try:
            pn = str(p.pin_name)
        except Exception:
            pn = str(p.get_editor_property("pin_name"))
        lower_map[pn.lower()] = p
    for c in candidates:
        if c.lower() in lower_map:
            return lower_map[c.lower()]
        for k, p in lower_map.items():
            if c.lower() in k:
                return p
    return None

def link(a, b, label):
    if a is None or b is None:
        raise RuntimeError("null pin for %s" % label)
    a.make_link_to(b)
    log("Link OK: %s" % label)

# Ensure ReceiveTick entry exists
tick = None
try:
    tick = BEL.create_entry_point(ai_graph, "entry self.ReceiveTick", loc(0, 0))
    log("create_entry_point ReceiveTick -> %s" % tick)
except Exception as e:
    R["errors"].append("entry tick: %s" % e)
    # Already implemented - find existing via find_node_references create? use add_event_override
    try:
        tick = BEL.add_event_override(ai_bp, "ReceiveTick", unreal.IntPoint(0, 0))
        log("add_event_override ReceiveTick -> %s" % tick)
    except Exception as e2:
        R["errors"].append("override tick: %s" % e2)

# Create GetPlayerPawn + SimpleMoveToActor via string references
gpp = BEL.create_node_from_reference(ai_graph, "GameplayStatics.GetPlayerPawn", loc(350, 120))
log("GetPlayerPawn node=%s" % gpp)
move = BEL.create_node_from_reference(ai_graph, "AIBlueprintHelperLibrary.SimpleMoveToActor", loc(700, 0))
log("SimpleMoveToActor node=%s" % move)

if tick:
    dump_pins(tick, "tick")
if gpp:
    dump_pins(gpp, "gpp")
if move:
    dump_pins(move, "move")

# Wire
try:
    then = BEL.find_then_pin(tick) if tick else None
    if then is None and tick:
        then = get_pin(tick, "then", "execute")
    exec_in = BEL.find_execute_pin(move) if move else None
    if exec_in is None and move:
        exec_in = get_pin(move, "execute")
    link(then, exec_in, "Tick.then -> Move.execute")
except Exception as e:
    R["errors"].append("exec wire: %s" % e)

try:
    # Player Index default 0 is fine
    ret = get_pin(gpp, "ReturnValue")
    goal = get_pin(move, "Goal", "Actor", "NewActor", "Target")
    # SimpleMoveToActor signature: (Controller, Goal) - Controller might need self
    ctrl = get_pin(move, "Controller")
    # self pin of AI controller graph - use self from tick or create Self
    if ctrl:
        # Get a Self reference node or use AIController as Controller - SimpleMoveToActor wants Controller
        # From AIController BP, "self" is the controller
        self_node = BEL.create_node_from_reference(ai_graph, "self", loc(350, -80))
        log("self node=%s" % self_node)
        if self_node:
            dump_pins(self_node, "self")
            self_out = get_pin(self_node, "self") or BEL.find_output_pin_by_index(self_node, 0)
            link(self_out, ctrl, "self -> Move.Controller")
    link(ret, goal, "GetPlayerPawn -> Move.Goal")
except Exception as e:
    R["errors"].append("data wire: %s\n%s" % (e, traceback.format_exc()))

# Enable ticking on AIController CDO
try:
    ai_cdo = unreal.get_default_object(ai_bp.generated_class())
    # PrimaryActorTick.bCanEverTick / StartWithTickEnabled
    try:
        tick_struct = ai_cdo.get_editor_property("primary_actor_tick")
        # may be struct - set fields
        try:
            tick_struct.set_editor_property("b_start_with_tick_enabled", True)
            tick_struct.set_editor_property("b_can_ever_tick", True)
            ai_cdo.set_editor_property("primary_actor_tick", tick_struct)
        except Exception:
            pass
    except Exception as e:
        R["errors"].append("tick enable: %s" % e)
except Exception as e:
    R["errors"].append("ai cdo: %s" % e)

# Character setup refresh
try:
    char_cdo = unreal.get_default_object(char_bp.generated_class())
    char_cdo.set_editor_property("ai_controller_class", ai_bp.generated_class())
    char_cdo.set_editor_property("auto_possess_ai", unreal.AutoPossessAI.PLACED_IN_WORLD_OR_SPAWNED)
    mesh = unreal.load_asset("/Game/Voyager/Demo/Meshes/UE4_Mannequin/SK_MannequinCover")
    mc = char_cdo.get_editor_property("mesh")
    if mc and mesh:
        mc.set_editor_property("skeletal_mesh", mesh)
        mc.set_editor_property("relative_scale3d", unreal.Vector(1.5, 1.5, 1.5))
        mc.set_editor_property("relative_location", unreal.Vector(0, 0, -90 * 1.5))
        mc.set_editor_property("relative_rotation", unreal.Rotator(0, -90, 0))
        anim = unreal.load_asset("/Game/Voyager/Demo/Animations/Soldier/AnimBP_Soldier")
        if anim:
            try:
                mc.set_editor_property("anim_class", anim.generated_class())
            except Exception:
                pass
    cap = char_cdo.get_editor_property("capsule_component")
    if cap:
        cap.set_editor_property("capsule_half_height", 88.0 * 1.5)
        cap.set_editor_property("capsule_radius", 34.0 * 1.5)
    movecomp = char_cdo.get_editor_property("character_movement")
    if movecomp:
        movecomp.set_editor_property("max_walk_speed", 500.0)
except Exception as e:
    R["errors"].append("char setup: %s" % e)

BEL.compile_blueprint(ai_bp)
BEL.compile_blueprint(char_bp)
unreal.EditorAssetLibrary.save_loaded_asset(ai_bp, False)
unreal.EditorAssetLibrary.save_loaded_asset(char_bp, False)
log("Compiled+saved BPs")

# Place in level
try:
    unreal.EditorLoadingAndSavingUtils.load_map("/Game/Voyager/Demo/Levels/LevelCover")
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    for a in list(eas.get_all_level_actors()):
        lbl = a.get_actor_label()
        if "GiantPursuer" in lbl:
            eas.destroy_actor(a)
            log("Removed %s" % lbl)
    ps = unreal.Vector(255.0, -2140.0, 134.0)
    for a in eas.get_all_level_actors():
        if a.get_class().get_name() == "PlayerStart":
            ps = a.get_actor_location()
            break
    spawn_loc = unreal.Vector(ps.x + 700.0, ps.y + 500.0, ps.z + 100.0)
    cls = char_bp.generated_class()
    actor = eas.spawn_actor_from_class(cls, spawn_loc)
    if not actor:
        # try object
        actor = eas.spawn_actor_from_object(char_bp, spawn_loc)
    if actor:
        actor.set_actor_label("BP_GiantPursuer")
        log("Spawned %s at %s class=%s" % (actor.get_actor_label(), spawn_loc, actor.get_class().get_name()))
        R["spawned"] = True
        R["spawn_loc"] = str(spawn_loc)
    else:
        R["spawned"] = False
        R["errors"].append("spawn failed")
    try:
        unreal.EditorLevelLibrary.save_current_level()
    except Exception as e:
        R["errors"].append("save_current_level: %s" % e)
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    log("Level saved")
except Exception:
    R["errors"].append(traceback.format_exc())

json.dump(R, open(OUT, "w", encoding="utf-8"), indent=2)
log("WROTE "+OUT)