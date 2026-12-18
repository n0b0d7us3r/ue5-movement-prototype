# -*- coding: utf-8 -*-
"""Remove broken PlayAnimation/SetPlayRate and orphan AI nodes; keep unarmed walk CDO."""
import unreal, json

OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\cleanup_anim_nodes_result.json"
R = {"steps": [], "errors": [], "removed_titles": [], "verify": {}}
def log(m):
    print(m); unreal.log(m); R["steps"].append(m)

BEL = unreal.BlueprintEditorLibrary
char_bp = unreal.load_asset("/Game/Voyager/Blueprints/Characters/BP_GiantPursuer")
walk = unreal.load_asset("/Game/Voyager/Demo/Animations/Soldier/ThirdPerson/Anim_ThirdPersonWalk")

KILL = (
    "playanimation", "setplayrate", "simplemovetoactor", "getplayerpawn", "getcontroller",
)

def title_of(node):
    try:
        return str(BEL.get_node_title(node))
    except Exception:
        return node.get_class().get_name()

# Break all pins on kill-list nodes + orphan BeginPlay that only led to PlayAnimation
for node in list(unreal.ObjectIterator(unreal.EdGraphNode)):
    path = node.get_path_name()
    if "BP_GiantPursuer" not in path or "EventGraph" not in path:
        continue
    title = title_of(node)
    compact = title.lower().replace(" ", "").replace("\u0441\u043e\u0431\u044b\u0442\u0438\u0435", "")
    # Russian "Событие" prefix may be in title — also match class-based
    cls = node.get_class().get_name()
    should_kill = any(k in compact for k in KILL) or any(k in title.lower().replace(" ", "") for k in KILL)
    # Also kill PlayAnimation by class path name
    if "PlayAnimation" in path or "SetPlayRate" in path or "SimpleMoveToActor" in path or "GetPlayerPawn" in path:
        should_kill = True
    if "CallFunction_7" in path or "CallFunction_1" in path or "CallFunction_2" in path:
        # previous play/rate/old AI — safer match by title
        pass
    if should_kill:
        for p in BEL.list_all_pins(node):
            try:
                p.break_pin_links()
            except Exception as e:
                R["errors"].append(str(e))
        R["removed_titles"].append(title)
        log("Broke all pins: %s" % title)

# Break orphan BeginPlay nodes that have no useful then targets (or only empty)
begins = []
for node in unreal.ObjectIterator(unreal.K2Node_Event):
    path = node.get_path_name()
    if "BP_GiantPursuer" not in path or "EventGraph" not in path:
        continue
    title = title_of(node)
    if "BeginPlay" not in title and "Begin Play" not in title and "beginplay" not in title.lower().replace(" ", ""):
        # Russian locale uses "Событие BeginPlay"
        if "BeginPlay" not in path and "BeginPlay" not in title:
            if "Begin" not in title:
                continue
    begins.append(node)

for node in begins:
    then = BEL.find_then_pin(node)
    targets = []
    if then:
        try:
            targets = [title_of(cp.get_owning_node()) for cp in then.list_connected_pins()]
        except Exception:
            targets = []
    log("BeginPlay targets=%s" % targets)
    # If BeginPlay only points to nothing useful, leave it; if points to broken, already broke play
    if then and not targets:
        pass

n = BEL.remove_unused_nodes(char_bp)
log("remove_unused_nodes -> %s" % n)

# Re-assert CDO anim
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
# Keep mesh standing + 1.5 scale
hero = unreal.load_asset("/Game/Voyager/Blueprints/Characters/ChildActors/BP_MainCharCover_UE4M")
hm = unreal.get_default_object(hero.generated_class()).get_editor_property("mesh")
mc.set_editor_property("relative_rotation", hm.get_editor_property("relative_rotation"))

ok = BEL.compile_blueprint(char_bp)
log("compile=%s" % ok)
saved = unreal.EditorAssetLibrary.save_loaded_asset(char_bp, False)
log("saved=%s" % saved)

# List remaining event graph nodes
left = []
for node in unreal.ObjectIterator(unreal.EdGraphNode):
    path = node.get_path_name()
    if "BP_GiantPursuer" in path and "EventGraph" in path:
        left.append(title_of(node))
R["remaining"] = left
log("remaining=%s" % left)

data = mc.get_editor_property("animation_data")
R["verify"] = {
    "mode": str(mc.get_editor_property("animation_mode")),
    "anim_class": str(mc.get_editor_property("anim_class")),
    "anim": data.get_editor_property("anim_to_play").get_path_name() if data.get_editor_property("anim_to_play") else None,
    "rate": float(data.get_editor_property("saved_play_rate")),
    "speed": float(mv.get_editor_property("max_walk_speed")),
}
has_play = any("PlayAnimation" in x or "Play Animation" in x for x in left)
has_walk_chain = any("AddMovementInput" in x or "Movement Input" in x for x in left)
R["pass"] = (
    not has_play
    and has_walk_chain
    and R["verify"]["anim"] and "ThirdPersonWalk" in R["verify"]["anim"]
    and "SINGLE_NODE" in R["verify"]["mode"]
    and R["verify"]["rate"] <= 0.7
    and R["verify"]["speed"] <= 180
    and saved
)
log("PASS=%s" % R["pass"])
json.dump(R, open(OUT, "w", encoding="utf-8"), indent=2)
log("WROTE "+OUT)