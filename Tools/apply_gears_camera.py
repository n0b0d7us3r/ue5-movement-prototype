# -*- coding: utf-8 -*-
"""Wire sprint camera feel onto BP_MainCharCoverParent tick."""
import unreal, json

OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\apply_gears_camera_result.json"
R = {"steps": [], "errors": [], "pins": {}}

def log(m):
    print(m); unreal.log(m); R["steps"].append(m)

BEL = unreal.BlueprintEditorLibrary
PARENT = "/Game/Voyager/Blueprints/Characters/BP_MainCharCoverParent"
CHILD = "/Game/Voyager/Blueprints/Characters/ChildActors/BP_MainCharCover_UE4M"
DEFAULT_Z = 116.0
SPRINT_Z = 86.0
SPRINT_PITCH = 8.0
INTERP = 7.0

def pin_name(p):
    for getter in ("get_pin_name",):
        try:
            return str(p.get_pin_name())
        except Exception:
            pass
    try:
        return str(p.pin_name)
    except Exception:
        return "?"

def pins(node):
    return list(BEL.list_all_pins(node))

def get_pin(node, *cands):
    mapped = {}
    for p in pins(node):
        mapped[pin_name(p).lower()] = p
    for c in cands:
        if c.lower() in mapped:
            return mapped[c.lower()]
    for c in cands:
        for k, p in mapped.items():
            if c.lower() in k:
                return p
    return None

def dump(node, label):
    names = [pin_name(p) for p in pins(node)]
    R["pins"][label] = names
    log("%s pins %s" % (label, names))

def link(a, b, label):
    if a is None or b is None:
        raise RuntimeError("null pin " + label)
    ok = a.try_create_connection(b)
    if not ok:
        raise RuntimeError("connect failed " + label)
    log("link " + label)

def add(graph, ref, x, y):
    node = BEL.create_node_from_reference(graph, ref, unreal.Vector2D(float(x), float(y)))
    if not node:
        raise RuntimeError("create failed " + ref)
    log("node %s -> %s" % (ref, BEL.get_node_title(node)))
    return node

def set_default(node, pin, value):
    p = get_pin(node, pin)
    if p is None:
        raise RuntimeError("no pin %s" % pin)
    p.set_pin_value(str(value))

bp = unreal.load_asset(PARENT)
graph = BEL.find_event_graph(bp)

# locate tick event
tick = None
for node in unreal.ObjectIterator(unreal.EdGraphNode):
    path = node.get_path_name()
    if path.endswith("BP_MainCharCoverParent:EventGraph.K2Node_Event_0"):
        tick = node
        break
if tick is None:
    raise RuntimeError("tick event not found")
dump(tick, "tick")
then_pin = get_pin(tick, "then")
existing = []
try:
    for lp in then_pin.list_connected_pins():
        existing.append(lp)
except Exception as e:
    R["errors"].append("tick links: %s" % e)
log("tick then links %d" % len(existing))

# idempotency: skip if already wired
already = False
for node in unreal.ObjectIterator(unreal.EdGraphNode):
    if "BP_MainCharCoverParent:EventGraph" in node.get_path_name():
        try:
            if str(BEL.get_node_comment(node)) == "GearsCameraFeel":
                already = True
        except Exception:
            pass
if already:
    log("Gears camera nodes already present")
else:
    seq = None
    for ref in ("|ExecutionSequence", "K2Node_ExecutionSequence", "Sequence"):
        try:
            seq = BEL.create_node_from_reference(graph, ref, unreal.Vector2D(400.0, -200.0))
        except Exception:
            seq = None
        if seq:
            log("sequence via %s title %s" % (ref, BEL.get_node_title(seq)))
            break
    if seq is None:
        # find reference
        ms = list(BEL.find_node_references(graph, "Sequence"))
        R["seq_refs"] = [str(m)[str(m).find("reference:"):str(m).find("reference:")+60] for m in ms[:8]]
        raise RuntimeError("sequence node missing")
    dump(seq, "seq")
    try:
        BEL.set_node_comment(seq, "GearsCameraFeel")
    except Exception:
        pass

    # disconnect existing tick targets, reconnect through sequence
    old_targets = list(existing)
    if then_pin:
        try:
            then_pin.break_all_pin_links()
        except Exception:
            try:
                then_pin.break_link_to(old_targets[0])
            except Exception as e:
                R["errors"].append("break tick: %s" % e)
    link(then_pin, get_pin(seq, "execute", "exec"), "tick->seq")
    # then_0 keeps previous camera/character tick logic
    if old_targets:
        link(get_pin(seq, "then_0", "Then 0", "then0"), old_targets[0], "seq0->old")
    feel_exec = get_pin(seq, "then_1", "Then 1", "then1")

    n_sprint = add(graph, "self.IsSprinting", 700, 80)
    n_arm = add(graph, "self.SpringArmDefault", 700, 0)
    n_cam = add(graph, "self.Camera", 700, 40)
    n_sel_z = add(graph, "KismetMathLibrary.SelectFloat", 980, 80)
    n_sel_p = add(graph, "KismetMathLibrary.SelectFloat", 980, 200)
    n_get_sock = add(graph, "SpringArmComponent.SocketOffset", 980, -40)
    n_break_v = add(graph, "KismetMathLibrary.BreakVector", 1240, -40)
    n_interp_z = add(graph, "KismetMathLibrary.FInterpTo", 1480, 20)
    n_make_v = add(graph, "KismetMathLibrary.MakeVector", 1720, -40)
    n_set_sock = add(graph, "set SpringArmComponent.SocketOffset", 1980, -80)
    n_get_rel = add(graph, "SceneComponent.RelativeRotation", 980, 320)
    n_break_r = add(graph, "KismetMathLibrary.BreakRotator", 1240, 320)
    n_interp_p = add(graph, "KismetMathLibrary.FInterpTo", 1480, 360)
    n_make_r = add(graph, "KismetMathLibrary.MakeRotator", 1720, 320)
    n_set_rot = add(graph, "SceneComponent.K2_SetRelativeRotation", 1980, 280)

    for label, node in (("sprint", n_sprint), ("arm", n_arm), ("cam", n_cam), ("setsock", n_set_sock), ("setrot", n_set_rot)):
        dump(node, label)

    link(feel_exec, get_pin(n_set_sock, "execute"), "feel->setsock")
    link(get_pin(n_set_sock, "then"), get_pin(n_set_rot, "execute"), "setsock->setrot")

    sprint_out = get_pin(n_sprint, "IsSprinting", "ReturnValue")
    link(sprint_out, get_pin(n_sel_z, "bPickA"), "sprint->selz")
    link(sprint_out, get_pin(n_sel_p, "bPickA"), "sprint->selp")
    set_default(n_sel_z, "A", SPRINT_Z)
    set_default(n_sel_z, "B", DEFAULT_Z)
    set_default(n_sel_p, "A", SPRINT_PITCH)
    set_default(n_sel_p, "B", 0.0)

    arm_out = get_pin(n_arm, "SpringArmDefault", "ReturnValue")
    cam_out = get_pin(n_cam, "Camera", "ReturnValue")
    link(arm_out, get_pin(n_get_sock, "self"), "arm->getsock")
    link(get_pin(n_get_sock, "SocketOffset"), get_pin(n_break_v, "InVec"), "sock->break")
    link(get_pin(n_break_v, "Z"), get_pin(n_interp_z, "Current"), "z->current")
    link(get_pin(n_sel_z, "ReturnValue"), get_pin(n_interp_z, "Target"), "target z")
    link(get_pin(tick, "DeltaSeconds", "Delta Seconds"), get_pin(n_interp_z, "DeltaTime"), "dt z")
    set_default(n_interp_z, "InterpSpeed", INTERP)
    link(get_pin(n_break_v, "X"), get_pin(n_make_v, "X"), "keep x")
    link(get_pin(n_break_v, "Y"), get_pin(n_make_v, "Y"), "keep y")
    link(get_pin(n_interp_z, "ReturnValue"), get_pin(n_make_v, "Z"), "new z")
    link(arm_out, get_pin(n_set_sock, "self"), "arm->setsock")
    link(get_pin(n_make_v, "ReturnValue"), get_pin(n_set_sock, "SocketOffset"), "make->sock")

    link(cam_out, get_pin(n_get_rel, "self"), "cam->rel")
    link(get_pin(n_get_rel, "RelativeRotation"), get_pin(n_break_r, "InRot"), "rel->break")
    link(get_pin(n_break_r, "Pitch"), get_pin(n_interp_p, "Current"), "pitch current")
    link(get_pin(n_sel_p, "ReturnValue"), get_pin(n_interp_p, "Target"), "pitch target")
    link(get_pin(tick, "DeltaSeconds", "Delta Seconds"), get_pin(n_interp_p, "DeltaTime"), "dt p")
    set_default(n_interp_p, "InterpSpeed", INTERP)
    link(get_pin(n_break_r, "Roll"), get_pin(n_make_r, "Roll"), "keep roll")
    link(get_pin(n_interp_p, "ReturnValue"), get_pin(n_make_r, "Pitch"), "new pitch")
    link(get_pin(n_break_r, "Yaw"), get_pin(n_make_r, "Yaw"), "keep yaw")
    link(cam_out, get_pin(n_set_rot, "self"), "cam->setrot")
    link(get_pin(n_make_r, "ReturnValue"), get_pin(n_set_rot, "NewRotation"), "make->rot")

    # mark one node so reruns can detect
    try:
        BEL.set_node_comment(n_set_sock, "GearsCameraFeel")
    except Exception as e:
        R["errors"].append("comment: %s" % e)

BEL.compile_blueprint(bp)
status = None
try:
    status = str(bp.get_editor_property("status"))
except Exception as e:
    status = str(e)
R["compile_status"] = status
log("compile %s" % status)
unreal.EditorAssetLibrary.save_loaded_asset(bp, False)

child = unreal.load_asset(CHILD)
BEL.compile_blueprint(child)
unreal.EditorAssetLibrary.save_loaded_asset(child, False)
log("child saved")

# confirm socket still 116
sub = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
def socket_z(path):
    b = unreal.load_asset(path)
    for h in sub.k2_gather_subobject_data_for_blueprint(b):
        data = sub.k2_find_subobject_data_from_handle(h)
        name = str(unreal.SubobjectDataBlueprintFunctionLibrary.get_display_name(data))
        obj = unreal.SubobjectDataBlueprintFunctionLibrary.get_object(data)
        if name == "SpringArmDefault_GEN_VARIABLE" and obj:
            return float(obj.get_editor_property("socket_offset").z)
    return None
R["parent_socket_z"] = socket_z(PARENT)
R["child_socket_z"] = socket_z(CHILD)
R["pass"] = R["parent_socket_z"] == DEFAULT_Z and R["child_socket_z"] == DEFAULT_Z and len(R["errors"]) == 0
log("PASS=%s" % R["pass"])
json.dump(R, open(OUT, "w", encoding="utf-8"), indent=2)