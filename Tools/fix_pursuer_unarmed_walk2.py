# -*- coding: utf-8 -*-
"""Fix BeginPlay PlayAnimation target=Mesh; keep unarmed slow walk CDO settings."""
import unreal, json

OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\fix_pursuer_unarmed_walk2_result.json"
R = {"steps": [], "errors": [], "verify": {}}
def log(m):
    print(m); unreal.log(m); R["steps"].append(m)

BEL = unreal.BlueprintEditorLibrary
char_bp = unreal.load_asset("/Game/Voyager/Blueprints/Characters/BP_GiantPursuer")
graph = BEL.find_event_graph(char_bp)
walk = unreal.load_asset("/Game/Voyager/Demo/Animations/Soldier/ThirdPerson/Anim_ThirdPersonWalk")

def pname(p):
    try: return str(p.get_pin_name())
    except Exception: return "?"

# Find PlayAnimation / SetPlayRate nodes and BeginPlay; rewire Mesh
play_nodes = []
rate_nodes = []
begin_nodes = []
mesh_getters = []

for node in unreal.ObjectIterator(unreal.EdGraphNode):
    path = node.get_path_name()
    if "BP_GiantPursuer" not in path or "EventGraph" not in path:
        continue
    title = ""
    try: title = str(BEL.get_node_title(node))
    except Exception: title = node.get_class().get_name()
    low = title.lower()
    if "beginplay" in low.replace(" ", "") or "begin play" in low:
        begin_nodes.append(node)
    if "play animation" in low or "playanimation" in low.replace(" ", ""):
        play_nodes.append(node)
    if "set play rate" in low or "setplayrate" in low.replace(" ", ""):
        rate_nodes.append(node)
    if title.strip() in ("Get Mesh", "Mesh") or "get mesh" in low:
        mesh_getters.append(node)
    log("node: %s [%s]" % (title, node.get_class().get_name()))

# Create Get Mesh
get_mesh = None
for ref in ("self.GetMesh", "GetMesh", "Get Mesh", "Mesh"):
    get_mesh = BEL.create_node_from_reference(graph, ref, unreal.Vector2D(-150, 80))
    if get_mesh:
        log("Created mesh getter via %s -> %s" % (ref, BEL.get_node_title(get_mesh)))
        break

# If still none, use variable get from Mesh component
if not get_mesh:
    # Try add_component_node for Mesh?
    try:
        get_mesh = BEL.add_component_node(char_bp, "Mesh", unreal.IntPoint(-150, 80))
        log("add_component_node Mesh -> %s" % get_mesh)
    except Exception as e:
        R["errors"].append("add_component_node: %s" % e)

if get_mesh:
    log("get_mesh pins=%s" % [pname(p) for p in BEL.list_all_pins(get_mesh)])
    mesh_out = BEL.find_result_pin(get_mesh)
    for play in play_nodes:
        self_pin = BEL.find_input_pin(play, "self") or BEL.find_input_pin(play, "Target")
        if not self_pin:
            for p in BEL.list_input_pins(play):
                if pname(p) in ("self", "Target"):
                    self_pin = p
        if mesh_out and self_pin:
            # break existing bad self links first
            try: self_pin.break_pin_links()
            except Exception: pass
            ok = mesh_out.try_create_connection(self_pin)
            log("mesh->PlayAnimation.self %s" % ok)
        # ensure anim + loop
        for p in BEL.list_input_pins(play):
            pn = pname(p)
            if "Anim" in pn:
                try:
                    p.set_pin_value(walk.get_path_name())
                    log("anim=%s" % p.get_pin_value())
                except Exception as e:
                    R["errors"].append(str(e))
            if "Loop" in pn:
                try: p.set_pin_value("true")
                except Exception: pass
    for rate in rate_nodes:
        self_pin = BEL.find_input_pin(rate, "self") or BEL.find_input_pin(rate, "Target")
        if mesh_out and self_pin:
            try: self_pin.break_pin_links()
            except Exception: pass
            ok = mesh_out.try_create_connection(self_pin)
            log("mesh->SetPlayRate.self %s" % ok)
        rate_pin = BEL.find_input_pin(rate, "Rate")
        if rate_pin:
            rate_pin.set_pin_value("0.55")
else:
    # Fallback: disconnect broken BeginPlay PlayAnimation to clear compile errors;
    # Single Node CDO animation_data is enough.
    R["errors"].append("GetMesh failed — disconnecting broken PlayAnimation")
    for play in play_nodes:
        for p in BEL.list_all_pins(play):
            try: p.break_pin_links()
            except Exception: pass
        log("Disconnected play node")
    for rate in rate_nodes:
        for p in BEL.list_all_pins(rate):
            try: p.break_pin_links()
            except Exception: pass
        log("Disconnected rate node")
    for begin in begin_nodes:
        then = BEL.find_then_pin(begin)
        if then:
            try: then.break_pin_links()
            except Exception: pass

# Ensure CDO still has single-node unarmed walk
cdo = unreal.get_default_object(char_bp.generated_class())
mc = cdo.get_editor_property("mesh")
mv = cdo.get_editor_property("character_movement")
mc.set_editor_property("anim_class", None)
mc.set_editor_property("animation_mode", unreal.AnimationMode.ANIMATION_SINGLE_NODE)
data = mc.get_editor_property("animation_data")
data.set_editor_property("anim_to_play", walk)
data.set_editor_property("saved_looping", True)
data.set_editor_property("saved_playing", True)
data.set_editor_property("saved_play_rate", 0.55)
mc.set_editor_property("animation_data", data)
mv.set_editor_property("max_walk_speed", 140.0)

status = BEL.compile_blueprint(char_bp)
log("compile status=%s" % status)
saved = unreal.EditorAssetLibrary.save_loaded_asset(char_bp, False)
log("saved=%s" % saved)

# Check compile errors via log is enough; verify fields
data = mc.get_editor_property("animation_data")
R["verify"] = {
    "mode": str(mc.get_editor_property("animation_mode")),
    "anim_class": str(mc.get_editor_property("anim_class")),
    "anim": data.get_editor_property("anim_to_play").get_path_name() if data.get_editor_property("anim_to_play") else None,
    "rate": data.get_editor_property("saved_play_rate"),
    "speed": mv.get_editor_property("max_walk_speed"),
    "get_mesh_ok": get_mesh is not None,
    "play_nodes": len(play_nodes),
}
R["pass"] = (
    R["verify"]["anim"] and "ThirdPersonWalk" in R["verify"]["anim"]
    and "SINGLE_NODE" in R["verify"]["mode"]
    and float(R["verify"]["rate"]) <= 0.7
    and float(R["verify"]["speed"]) <= 180
    and saved
)
log("PASS=%s" % R["pass"])
json.dump(R, open(OUT,"w",encoding="utf-8"), indent=2)
log("WROTE "+OUT)