# -*- coding: utf-8 -*-
import unreal, json, traceback

OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\rebuild_ai_result.json"
R = {"steps": [], "errors": []}
def log(m):
    print(m); unreal.log(m); R["steps"].append(m)

BEL = unreal.BlueprintEditorLibrary
FOLDER = "/Game/Voyager/Blueprints/Characters"

# Delete and recreate AI BP cleanly
ai_path = FOLDER + "/BP_GiantPursuerAI"
if unreal.EditorAssetLibrary.does_asset_exist(ai_path):
    unreal.EditorAssetLibrary.delete_asset(ai_path)
    log("Deleted old AI BP")

ai_bp = BEL.create_blueprint_asset_with_parent(ai_path, unreal.AIController)
log("Created AI BP %s" % ai_bp)
ai_graph = BEL.find_event_graph(ai_bp)

def loc(x,y):
    return unreal.Vector2D(float(x), float(y))

def pname(p):
    return str(p.get_pin_name()) if p else None

def dump(node, label):
    info = [(pname(p), str(p.get_pin_direction())) for p in BEL.list_all_pins(node)]
    log("%s: %s" % (label, info))

def connect(a,b,label):
    r = a.try_create_connection(b)
    log("connect %s -> %s" % (label, r))
    if not r:
        r2 = b.try_create_connection(a)
        log("connect rev %s -> %s" % (label, r2))
        return r2
    return r

# Single ReceiveTick
tick = BEL.create_entry_point(ai_graph, "entry self.ReceiveTick", loc(0, 0))
log("tick=%s" % tick)
dump(tick, "tick")

gpp = BEL.create_node_from_reference(ai_graph, "GameplayStatics.GetPlayerPawn", loc(350, 180))
dump(gpp, "gpp")

# Prefer AIController.MoveToActor (self method)
move = BEL.create_node_from_reference(ai_graph, "self.MoveToActor", loc(750, 0))
if not move:
    # fallback SimpleMoveToActor + self for controller
    move = BEL.create_node_from_reference(ai_graph, "AIBlueprintHelperLibrary.SimpleMoveToActor", loc(750, 0))
    log("fallback SimpleMoveToActor")
dump(move, "move")
log("move ref title=%s" % BEL.get_node_title(move))

# Wire exec
connect(BEL.find_then_pin(tick), BEL.find_execute_pin(move), "tick->move")

# Wire goal: ReturnValue -> Goal / Actor / NewTarget
ret = BEL.find_result_pin(gpp)
goal = BEL.find_input_pin(move, "Goal") or BEL.find_input_pin(move, "Actor") or BEL.find_input_pin(move, "NewTarget")
if not goal:
    # dump and try by index - often first object input after execute
    for p in BEL.list_input_pins(move):
        log("move in pin %s type=%s" % (pname(p), p.get_pin_type_display_string()))
        if "object" in p.get_pin_type_display_string().lower() or "actor" in p.get_pin_type_display_string().lower():
            goal = p
            break
if ret and goal:
    connect(ret, goal, "pawn->goal")
else:
    R["errors"].append("missing goal pins ret=%s goal=%s" % (ret, goal))

# If SimpleMoveToActor path, wire Controller = self
ctrl = BEL.find_input_pin(move, "Controller")
if ctrl:
    # get self as AIController - create_node "self" failed before; use find_self on a member call
    # Create Get Reference to Self via create_node_from_reference "get self" 
    selfn = None
    for ref in ["self", "Get a reference to self", "get self"]:
        selfn = BEL.create_node_from_reference(ai_graph, ref, loc(350, -40))
        if selfn:
            log("self via %r -> %s" % (ref, selfn))
            break
    if selfn:
        dump(selfn, "self")
        sout = BEL.find_result_pin(selfn) or BEL.find_output_pin_by_index(selfn, 0)
        if sout:
            connect(sout, ctrl, "self->controller")
    else:
        R["errors"].append("could not create self node for Controller")

# Acceptance radius - set pin value if exists
acc = BEL.find_input_pin(move, "AcceptanceRadius")
if acc:
    try:
        acc.set_pin_value("100.0")
        log("AcceptanceRadius=100")
    except Exception as e:
        R["errors"].append("acc: %s" % e)

BEL.compile_blueprint(ai_bp)
# Check compile - if duplicate tick error gone
unreal.EditorAssetLibrary.save_loaded_asset(ai_bp, False)

# Reassign on character
char_bp = unreal.load_asset("/Game/Voyager/Blueprints/Characters/BP_GiantPursuer")
char_cdo = unreal.get_default_object(char_bp.generated_class())
char_cdo.set_editor_property("ai_controller_class", ai_bp.generated_class())
char_cdo.set_editor_property("auto_possess_ai", unreal.AutoPossessAI.PLACED_IN_WORLD_OR_SPAWNED)
# Ensure mesh/scale
mesh = unreal.load_asset("/Game/Voyager/Demo/Meshes/UE4_Mannequin/SK_MannequinCover")
mc = char_cdo.get_editor_property("mesh")
if mc and mesh:
    mc.set_editor_property("skeletal_mesh", mesh)
    mc.set_editor_property("relative_scale3d", unreal.Vector(1.5, 1.5, 1.5))
    mc.set_editor_property("relative_location", unreal.Vector(0.0, 0.0, -135.0))
    mc.set_editor_property("relative_rotation", unreal.Rotator(0.0, -90.0, 0.0))
    anim = unreal.load_asset("/Game/Voyager/Demo/Animations/Soldier/AnimBP_Soldier")
    if anim:
        try:
            mc.set_editor_property("anim_class", anim.generated_class())
        except Exception as e:
            R["errors"].append("anim: %s" % e)
cap = char_cdo.get_editor_property("capsule_component")
if cap:
    cap.set_editor_property("capsule_half_height", 132.0)
    cap.set_editor_property("capsule_radius", 51.0)
mv = char_cdo.get_editor_property("character_movement")
if mv:
    mv.set_editor_property("max_walk_speed", 520.0)
BEL.compile_blueprint(char_bp)
unreal.EditorAssetLibrary.save_loaded_asset(char_bp, False)
log("Character updated+saved")

# Ensure placed in level (replace to refresh AI class)
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Voyager/Demo/Levels/LevelCover")
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
for a in list(eas.get_all_level_actors()):
    if "GiantPursuer" in a.get_actor_label():
        eas.destroy_actor(a)
ps = unreal.Vector(255,-2140,134)
for a in eas.get_all_level_actors():
    if a.get_class().get_name()=="PlayerStart":
        ps = a.get_actor_location(); break
spawn = unreal.Vector(ps.x + 700.0, ps.y + 500.0, ps.z + 120.0)
actor = eas.spawn_actor_from_class(char_bp.generated_class(), spawn)
actor.set_actor_label("BP_GiantPursuer")
# Don't double-scale actor if mesh already 1.5 - actor scale 1.0
actor.set_actor_scale3d(unreal.Vector(1.0, 1.0, 1.0))
log("Placed BP_GiantPursuer at %s scale=%s" % (spawn, actor.get_actor_scale3d()))
try:
    unreal.EditorLevelLibrary.save_current_level()
except Exception as e:
    R["errors"].append(str(e))
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
log("Level saved")

json.dump(R, open(OUT,"w",encoding="utf-8"), indent=2)
log("WROTE "+OUT)