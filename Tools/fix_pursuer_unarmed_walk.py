# -*- coding: utf-8 -*-
"""Switch pursuer to unarmed ThirdPerson walk (arms down), slow playback + walk speed."""
import unreal
import json
import math

OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\fix_pursuer_unarmed_walk_result.json"
R = {"steps": [], "errors": [], "verify": {}}

def log(m):
    print(m); unreal.log(m); R["steps"].append(m)

BEL = unreal.BlueprintEditorLibrary
char_bp = unreal.load_asset("/Game/Voyager/Blueprints/Characters/BP_GiantPursuer")
char_cdo = unreal.get_default_object(char_bp.generated_class())
mc = char_cdo.get_editor_property("mesh")
mv = char_cdo.get_editor_property("character_movement")

walk = unreal.load_asset("/Game/Voyager/Demo/Animations/Soldier/ThirdPerson/Anim_ThirdPersonWalk")
idle = unreal.load_asset("/Game/Voyager/Demo/Animations/Soldier/ThirdPerson/Anim_ThirdPersonIdle")
if not walk:
    R["errors"].append("Anim_ThirdPersonWalk missing")
    json.dump(R, open(OUT, "w", encoding="utf-8"), indent=2)
    raise SystemExit(1)

# Slow walk: component play rate + matching movement speed
PLAY_RATE = 0.55
WALK_SPEED = 140.0  # slow stroll; matches slowed walk cycle
RADIUS = 650.0
YAW_RATE = math.degrees(WALK_SPEED / RADIUS)  # keep ~650 circle
log("PLAY_RATE=%s WALK_SPEED=%s YAW_RATE=%s" % (PLAY_RATE, WALK_SPEED, YAW_RATE))

# Clear rifle AnimBP, use single-node unarmed walk
mc.set_editor_property("anim_class", None)
mc.set_editor_property("animation_mode", unreal.AnimationMode.ANIMATION_SINGLE_NODE)
try:
    mc.set_animation_mode(unreal.AnimationMode.ANIMATION_SINGLE_NODE)
except Exception as e:
    R["errors"].append("set_animation_mode: %s" % e)

data = mc.get_editor_property("animation_data")
data.set_editor_property("anim_to_play", walk)
data.set_editor_property("saved_looping", True)
data.set_editor_property("saved_playing", True)
data.set_editor_property("saved_position", 0.0)
data.set_editor_property("saved_play_rate", PLAY_RATE)
mc.set_editor_property("animation_data", data)
# Extra safety: global rate scale on mesh
try:
    mc.set_editor_property("global_anim_rate_scale", 1.0)
except Exception:
    pass

log("animation_mode=%s data=%s" % (
    mc.get_editor_property("animation_mode"),
    mc.get_editor_property("animation_data")))

# Movement: slow walk
if mv:
    mv.set_editor_property("max_walk_speed", WALK_SPEED)
    mv.set_editor_property("max_acceleration", 800.0)
    mv.set_editor_property("braking_deceleration_walking", 800.0)
    mv.set_editor_property("orient_rotation_to_movement", False)
    mv.set_editor_property("use_controller_desired_rotation", False)
    log("max_walk_speed=%s" % mv.get_editor_property("max_walk_speed"))

char_cdo.set_editor_property("use_controller_rotation_yaw", False)

# Keep standing mesh transform / scale
hero_bp = unreal.load_asset("/Game/Voyager/Blueprints/Characters/ChildActors/BP_MainCharCover_UE4M")
hero_mesh = unreal.get_default_object(hero_bp.generated_class()).get_editor_property("mesh")
mc.set_editor_property("relative_rotation", hero_mesh.get_editor_property("relative_rotation"))
# mesh scale 1.5 already set previously — keep
scale = mc.get_editor_property("relative_scale3d")
if abs(float(scale.x) - 1.5) > 0.01:
    mc.set_editor_property("relative_scale3d", unreal.Vector(1.5, 1.5, 1.5))

# Update yaw rate pin on Multiply node in EventGraph (circle patrol)
graph = BEL.find_event_graph(char_bp)
updated_yaw = False
for node in unreal.ObjectIterator(unreal.EdGraphNode):
    path = node.get_path_name()
    if "BP_GiantPursuer" not in path or "EventGraph" not in path:
        continue
    if node.get_class().get_name() not in ("K2Node_PromotableOperator", "K2Node_CallFunction"):
        continue
    # Multiply with B=37.0 from earlier
    try:
        pins = list(BEL.list_all_pins(node))
    except Exception:
        continue
    names = [str(p.get_pin_name()) for p in pins]
    if "A" in names and "B" in names and "ReturnValue" in names:
        b = BEL.find_input_pin(node, "B")
        if b:
            try:
                cur = b.get_pin_value()
            except Exception:
                cur = "?"
            # Only update the yaw-rate multiply (previously 37)
            if str(cur) in ("37.0", "37", "55.0", "55") or not updated_yaw:
                # Check if this mul feeds MakeRotator.Yaw — look at connected
                ret = BEL.find_result_pin(node)
                feeds_yaw = False
                if ret:
                    for cp in ret.list_connected_pins():
                        if "Yaw" in str(cp.get_pin_name()):
                            feeds_yaw = True
                if feeds_yaw or str(cur) in ("37.0", "37"):
                    b.set_pin_value(str(round(YAW_RATE, 3)))
                    log("Updated yaw_rate pin %s -> %s" % (cur, round(YAW_RATE, 3)))
                    updated_yaw = True

if not updated_yaw:
    R["errors"].append("yaw_rate pin not updated (may still use old rate)")

# BeginPlay: ensure play_animation(walk) at runtime for Single Node
# Check if BeginPlay already does something; add play call
begin = None
for e in BEL.list_events(char_bp):
    if "ReceiveBeginPlay" in str(e) or (hasattr(e, "name") and str(e.name) == "ReceiveBeginPlay"):
        pass
begin = BEL.add_event_override(char_bp, "ReceiveBeginPlay", unreal.IntPoint(-400, 0))
log("BeginPlay node=%s" % begin)

# Get Mesh -> Play Animation
get_mesh = BEL.create_node_from_reference(graph, "self.GetMesh", unreal.Vector2D(-100, 0))
if not get_mesh:
    get_mesh = BEL.create_node_from_reference(graph, "GetMesh", unreal.Vector2D(-100, 0))
play = BEL.create_node_from_reference(graph, "SkeletalMeshComponent.PlayAnimation", unreal.Vector2D(200, 0))
if not play:
    play = BEL.create_node_from_reference(graph, "PlayAnimation", unreal.Vector2D(200, 0))
if not play:
    play = BEL.create_node_from_reference(graph, "Play Animation", unreal.Vector2D(200, 0))
log("get_mesh=%s play=%s" % (get_mesh, play))

def pname(p):
    try:
        return str(p.get_pin_name())
    except Exception:
        return "?"

if begin and play:
    then_b = BEL.find_then_pin(begin)
    exec_p = BEL.find_execute_pin(play)
    if then_b and exec_p:
        # If BeginPlay already linked, still connect (may create second path)
        ok = then_b.try_create_connection(exec_p)
        log("BeginPlay->PlayAnimation %s" % ok)
    # self mesh target
    if get_mesh:
        mesh_out = BEL.find_result_pin(get_mesh)
        self_pin = BEL.find_input_pin(play, "self")
        if mesh_out and self_pin:
            log("mesh->play.self %s" % mesh_out.try_create_connection(self_pin))
    # New Anim to Play
    anim_pin = BEL.find_input_pin(play, "NewAnimToPlay")
    if not anim_pin:
        for p in BEL.list_input_pins(play):
            if "Anim" in pname(p):
                anim_pin = p
                break
    if anim_pin:
        try:
            # set object path as pin value
            anim_pin.set_pin_value(walk.get_path_name())
            log("PlayAnimation anim pin=%s" % anim_pin.get_pin_value())
        except Exception as e:
            R["errors"].append("anim pin: %s" % e)
            # try connect from soft ref make literal — skip
    loop_pin = BEL.find_input_pin(play, "bLooping") or BEL.find_input_pin(play, "Looping")
    if loop_pin:
        try:
            loop_pin.set_pin_value("true")
        except Exception as e:
            R["errors"].append("loop: %s" % e)
    # set play rate after play via SetPlayRate
    set_rate = BEL.create_node_from_reference(graph, "SkeletalMeshComponent.SetPlayRate", unreal.Vector2D(500, 0))
    if not set_rate:
        set_rate = BEL.create_node_from_reference(graph, "SetPlayRate", unreal.Vector2D(500, 0))
    if set_rate and play:
        log("set_rate pins=%s" % [pname(p) for p in BEL.list_all_pins(set_rate)])
        then_play = BEL.find_then_pin(play)
        exec_rate = BEL.find_execute_pin(set_rate)
        if then_play and exec_rate:
            log("Play->SetPlayRate %s" % then_play.try_create_connection(exec_rate))
        if get_mesh:
            mesh_out = BEL.find_result_pin(get_mesh)
            self_pin = BEL.find_input_pin(set_rate, "self")
            if mesh_out and self_pin:
                mesh_out.try_create_connection(self_pin)
        rate_pin = BEL.find_input_pin(set_rate, "Rate")
        if rate_pin:
            rate_pin.set_pin_value(str(PLAY_RATE))
            log("SetPlayRate=%s" % rate_pin.get_pin_value())

BEL.compile_blueprint(char_bp)
saved = unreal.EditorAssetLibrary.save_loaded_asset(char_bp, False)
log("Saved BP=%s" % saved)

# Refresh placed actor in level (re-spawn so CDO defaults apply)
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Voyager/Demo/Levels/LevelCover")
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
center = None
for a in list(eas.get_all_level_actors()):
    if a.get_actor_label() == "BP_GiantPursuer":
        center = a.get_actor_location()
        eas.destroy_actor(a)
        log("Removed old pursuer")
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
    log("Respawned at %s" % center)
else:
    R["errors"].append("respawn failed")

try:
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    les.save_current_level()
except Exception as e:
    R["errors"].append("save level: %s" % e)
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)

# Verify
char_cdo = unreal.get_default_object(char_bp.generated_class())
mc = char_cdo.get_editor_property("mesh")
mv = char_cdo.get_editor_property("character_movement")
data = mc.get_editor_property("animation_data")
anim_to_play = data.get_editor_property("anim_to_play")
R["verify"] = {
    "animation_mode": str(mc.get_editor_property("animation_mode")),
    "anim_class": str(mc.get_editor_property("anim_class")),
    "anim_to_play": anim_to_play.get_path_name() if anim_to_play else None,
    "play_rate": data.get_editor_property("saved_play_rate"),
    "looping": data.get_editor_property("saved_looping"),
    "playing": data.get_editor_property("saved_playing"),
    "max_walk_speed": mv.get_editor_property("max_walk_speed"),
    "yaw_rate": YAW_RATE,
}
unarmed = R["verify"]["anim_to_play"] and "ThirdPersonWalk" in R["verify"]["anim_to_play"]
single = "SINGLE_NODE" in R["verify"]["animation_mode"]
slow = float(R["verify"]["max_walk_speed"]) <= 180 and float(R["verify"]["play_rate"]) <= 0.7
R["pass"] = bool(unarmed and single and slow and saved)
log("PASS=%s verify=%s" % (R["pass"], R["verify"]))
json.dump(R, open(OUT, "w", encoding="utf-8"), indent=2)
log("WROTE " + OUT)