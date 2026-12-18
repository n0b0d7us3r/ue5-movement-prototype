# -*- coding: utf-8 -*-
"""Tighten the default camera toward Dead Space: closer arm, narrower FOV, character fills more of the frame."""
import unreal, json, math

OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\apply_ds_camera_result.json"
R = {"steps": [], "errors": [], "measure": {}}

def log(m):
    print(m); unreal.log(m); R["steps"].append(m)

BEL = unreal.BlueprintEditorLibrary
PARENT = "/Game/Voyager/Blueprints/Characters/BP_MainCharCoverParent"
CHILD = "/Game/Voyager/Blueprints/Characters/ChildActors/BP_MainCharCover_UE4M"
ARM = 168.0
FOV = 70.0
SPRINT_DROP = 30.0

def templates(path):
    bp = unreal.load_asset(path)
    sub = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    arm = cam = None
    for h in sub.k2_gather_subobject_data_for_blueprint(bp):
        data = sub.k2_find_subobject_data_from_handle(h)
        name = str(unreal.SubobjectDataBlueprintFunctionLibrary.get_display_name(data))
        obj = unreal.SubobjectDataBlueprintFunctionLibrary.get_object(data)
        if name == "SpringArmDefault_GEN_VARIABLE":
            arm = obj
        if name == "Camera_GEN_VARIABLE":
            cam = obj
    return bp, arm, cam

def set_camera(path, socket_z):
    bp, arm, cam = templates(path)
    arm.set_editor_property("target_arm_length", ARM)
    sock = arm.get_editor_property("socket_offset")
    arm.set_editor_property("socket_offset", unreal.Vector(float(sock.x), float(sock.y), float(socket_z)))
    cam.set_editor_property("field_of_view", FOV)
    BEL.compile_blueprint(bp)
    log("%s arm=%s fov=%s socket_z=%s" % (path, ARM, FOV, socket_z))
    return bp

def measure():
    unreal.EditorLoadingAndSavingUtils.load_map("/Game/Voyager/Demo/Levels/LevelCover")
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    cls = unreal.load_asset(CHILD).generated_class()
    actor = eas.spawn_actor_from_class(cls, unreal.Vector(0.0, -2200.0, 892.0))
    actor.set_actor_rotation(unreal.Rotator(pitch=0.0, yaw=0.0, roll=0.0), False)
    cam = arm = None
    for c in actor.get_components_by_class(unreal.CameraComponent):
        if c.get_name() == "Camera":
            cam = c
    for a in actor.get_components_by_class(unreal.SpringArmComponent):
        if a.get_name() == "SpringArmDefault":
            arm = a
    mesh = actor.get_editor_property("mesh")
    pelvis = mesh.get_socket_location("pelvis").z
    head = mesh.get_socket_location("head").z
    origin, extent = actor.get_actor_bounds(False)
    head_top = origin.z + extent.z
    loc = cam.get_world_location()
    rot = cam.get_world_rotation()
    ax = actor.get_actor_location()
    dist = math.sqrt((ax.x - loc.x) ** 2 + (ax.y - loc.y) ** 2)
    fov = float(cam.get_editor_property("field_of_view"))
    aspect = 16.0 / 9.0
    half_v = math.atan(math.tan(math.radians(fov * 0.5)) / aspect)
    bottom = loc.z + dist * math.tan(math.radians(rot.pitch) - half_v)
    top = loc.z + dist * math.tan(math.radians(rot.pitch) + half_v)
    span = top - bottom
    visible = max(0.0, min(top, head_top) - max(bottom, origin.z - extent.z))
    info = {
        "fov": fov,
        "arm": float(arm.get_editor_property("target_arm_length")),
        "socket_z": float(arm.get_editor_property("socket_offset").z),
        "cam_z": loc.z,
        "dist": dist,
        "bottom": bottom,
        "top": top,
        "span": span,
        "pelvis": pelvis,
        "head": head,
        "head_top": head_top,
        "visible_frac": visible / span if span else 0.0,
        "legs_hidden": bottom >= pelvis - 6.0,
        "head_in_frame": head_top <= top - 4.0 and head >= bottom,
    }
    eas.destroy_actor(actor)
    return info

# first pass with current socket, then lift/lower socket so frame bottom sits at pelvis
set_camera(PARENT, 116.0)
set_camera(CHILD, 116.0)
m1 = measure()
R["measure"]["pass1"] = m1
log("pass1 %s" % m1)

# bottom too high or low: shift socket by the pelvis error. socket Z maps ~1:1 to camera Z and bottom Z.
delta = m1["pelvis"] - m1["bottom"]
new_z = m1["socket_z"] + delta
# keep a little margin so bottom stays just below pelvis? User previously wanted legs hidden.
# bottom >= pelvis means legs hidden. Target bottom = pelvis + 2.
new_z = m1["socket_z"] + (m1["pelvis"] + 2.0 - m1["bottom"])
log("socket adjust %s -> %s" % (m1["socket_z"], new_z))
set_camera(PARENT, new_z)
set_camera(CHILD, new_z)
m2 = measure()
R["measure"]["pass2"] = m2
log("pass2 %s" % m2)

# if head clips, open FOV slightly or raise socket; if character still small, leave
if not m2["head_in_frame"]:
    R["errors"].append("head clipped")
if m2["visible_frac"] < 0.68:
    R["errors"].append("character still small: %s" % m2["visible_frac"])

# update sprint graph absolute socket targets
bp = unreal.load_asset(PARENT)
default_z = float(m2["socket_z"])
sprint_z = default_z - SPRINT_DROP
updated = 0
for node in unreal.ObjectIterator(unreal.EdGraphNode):
    path = node.get_path_name()
    if "BP_MainCharCoverParent:EventGraph" not in path:
        continue
    try:
        title = str(BEL.get_node_title(node))
    except Exception:
        continue
    if title != "SelectFloat":
        continue
    pins = {str(p.get_pin_name()): p for p in BEL.list_all_pins(node)}
    if "A" not in pins or "B" not in pins:
        continue
    try:
        a = float(pins["A"].get_pin_value())
        b = float(pins["B"].get_pin_value())
    except Exception:
        continue
    # socket select uses large Z values; pitch select uses 8 and 0
    if b > 20.0:
        pins["A"].set_pin_value(str(sprint_z))
        pins["B"].set_pin_value(str(default_z))
        updated += 1
        log("socket select A=%s B=%s" % (sprint_z, default_z))
log("updated selects %d" % updated)
if updated < 1:
    R["errors"].append("sprint socket select not updated")

BEL.compile_blueprint(bp)
unreal.EditorAssetLibrary.save_loaded_asset(bp, False)
child = unreal.load_asset(CHILD)
BEL.compile_blueprint(child)
unreal.EditorAssetLibrary.save_loaded_asset(child, False)

# reload templates and remeasure from saved assets
_, arm_p, cam_p = templates(PARENT)
_, arm_c, cam_c = templates(CHILD)
m3 = measure()
R["measure"]["saved"] = m3
R["saved"] = {
    "parent_arm": float(arm_p.get_editor_property("target_arm_length")),
    "parent_fov": float(cam_p.get_editor_property("field_of_view")),
    "parent_socket_z": float(arm_p.get_editor_property("socket_offset").z),
    "child_arm": float(arm_c.get_editor_property("target_arm_length")),
    "child_fov": float(cam_c.get_editor_property("field_of_view")),
    "child_socket_z": float(arm_c.get_editor_property("socket_offset").z),
}
R["pass"] = (
    m3["legs_hidden"] and m3["head_in_frame"] and m3["visible_frac"] >= 0.68
    and m3["fov"] <= 72.0 and m3["arm"] <= 180.0
    and abs(R["saved"]["parent_fov"] - FOV) < 0.1
    and len(R["errors"]) == 0
)
log("PASS=%s saved=%s" % (R["pass"], m3))
json.dump(R, open(OUT, "w", encoding="utf-8"), indent=2)