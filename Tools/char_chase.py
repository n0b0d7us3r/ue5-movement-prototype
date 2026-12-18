# -*- coding: utf-8 -*-
"""Chase logic on Character via SimpleMoveToActor; use engine AIController."""
import unreal, json, traceback

OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\char_chase_result.json"
R = {"steps": [], "errors": []}
def log(m):
    print(m); unreal.log(m); R["steps"].append(m)

BEL = unreal.BlueprintEditorLibrary

def loc(x,y):
    return unreal.Vector2D(float(x), float(y))

def pname(p):
    return str(p.get_pin_name()) if p else None

def dump(node, label):
    info = [(pname(p), str(p.get_pin_direction())) for p in BEL.list_all_pins(node)]
    log("%s: %s" % (label, info))
    return info

def connect(a, b, label):
    ok = a.try_create_connection(b)
    log("connect %s -> %s" % (label, ok))
    return ok

char_bp = unreal.load_asset("/Game/Voyager/Blueprints/Characters/BP_GiantPursuer")
ai_bp = unreal.load_asset("/Game/Voyager/Blueprints/Characters/BP_GiantPursuerAI")
graph = BEL.find_event_graph(char_bp)

# Use engine AIController to avoid broken custom AI graph
char_cdo = unreal.get_default_object(char_bp.generated_class())
char_cdo.set_editor_property("ai_controller_class", unreal.AIController.static_class())
char_cdo.set_editor_property("auto_possess_ai", unreal.AutoPossessAI.PLACED_IN_WORLD_OR_SPAWNED)

# Mesh / scale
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
            log("AnimBP_Soldier set")
        except Exception as e:
            R["errors"].append("anim: %s" % e)
cap = char_cdo.get_editor_property("capsule_component")
if cap:
    cap.set_editor_property("capsule_half_height", 132.0)
    cap.set_editor_property("capsule_radius", 51.0)
mv = char_cdo.get_editor_property("character_movement")
if mv:
    mv.set_editor_property("max_walk_speed", 520.0)

# --- Character EventGraph chase ---
# Only add Tick if not already implemented with our chase; check list_events
already = False
for e in BEL.list_events(char_bp):
    try:
        if str(e.name) == "ReceiveTick" and bool(e.is_implemented):
            already = True
    except Exception:
        # BlueprintFunctionInfo uses .name property via struct
        try:
            if "ReceiveTick" in str(e) and "is_implemented: True" in str(e):
                already = True
        except Exception:
            pass
log("ReceiveTick already implemented=%s" % already)

tick = BEL.add_event_override(char_bp, "ReceiveTick", unreal.IntPoint(0, 0))
log("tick node=%s" % tick)
dump(tick, "tick")

# Get Controller
ctrl_n = BEL.create_node_from_reference(graph, "self.GetController", loc(300, -80))
if not ctrl_n:
    ctrl_n = BEL.create_node_from_reference(graph, "Get Controller", loc(300, -80))
dump(ctrl_n, "get_controller")

gpp = BEL.create_node_from_reference(graph, "GameplayStatics.GetPlayerPawn", loc(300, 160))
dump(gpp, "gpp")

move = BEL.create_node_from_reference(graph, "AIBlueprintHelperLibrary.SimpleMoveToActor", loc(700, 0))
dump(move, "move")

connect(BEL.find_then_pin(tick), BEL.find_execute_pin(move), "tick->move")

# Controller pin
ctrl_pin = BEL.find_input_pin(move, "Controller")
ctrl_out = BEL.find_result_pin(ctrl_n) if ctrl_n else None
if ctrl_out and ctrl_pin:
    connect(ctrl_out, ctrl_pin, "controller->move")
else:
    R["errors"].append("controller wire missing ctrl_n=%s out=%s pin=%s" % (ctrl_n, ctrl_out, ctrl_pin))

# Goal
ret = BEL.find_result_pin(gpp)
goal = BEL.find_input_pin(move, "Goal")
if ret and goal:
    connect(ret, goal, "pawn->goal")
else:
    R["errors"].append("goal wire missing")

BEL.compile_blueprint(char_bp)
saved = unreal.EditorAssetLibrary.save_loaded_asset(char_bp, False)
log("Compile+save character=%s" % saved)

# Place/refresh in level
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Voyager/Demo/Levels/LevelCover")
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
for a in list(eas.get_all_level_actors()):
    if "GiantPursuer" in a.get_actor_label():
        eas.destroy_actor(a)
        log("Removed old actor")
ps = unreal.Vector(255.0, -2140.0, 134.0)
for a in eas.get_all_level_actors():
    if a.get_class().get_name() == "PlayerStart":
        ps = a.get_actor_location()
        break
spawn = unreal.Vector(ps.x + 700.0, ps.y + 500.0, ps.z + 120.0)
actor = eas.spawn_actor_from_class(char_bp.generated_class(), spawn)
if actor:
    actor.set_actor_label("BP_GiantPursuer")
    actor.set_actor_scale3d(unreal.Vector(1.0, 1.0, 1.0))
    log("Placed at %s" % spawn)
    R["placed"] = True
else:
    R["placed"] = False
    R["errors"].append("spawn failed")

try:
    unreal.EditorLevelLibrary.save_current_level()
except Exception as e:
    R["errors"].append(str(e))
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
log("Level saved")

# Verify character defaults
cdo = unreal.get_default_object(char_bp.generated_class())
mc = cdo.get_editor_property("mesh")
R["verify"] = {
    "ai_controller": str(cdo.get_editor_property("ai_controller_class")),
    "mesh": mc.get_editor_property("skeletal_mesh").get_path_name() if mc and mc.get_editor_property("skeletal_mesh") else None,
    "mesh_scale": str(mc.get_editor_property("relative_scale3d")) if mc else None,
    "capsule_hh": cdo.get_editor_property("capsule_component").get_editor_property("capsule_half_height") if cdo.get_editor_property("capsule_component") else None,
}
json.dump(R, open(OUT, "w", encoding="utf-8"), indent=2)
log("WROTE "+OUT)