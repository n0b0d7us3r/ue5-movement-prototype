# -*- coding: utf-8 -*-
import unreal, json
OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\verify_patrol_final.json"
R = {"actors": [], "ami_chain": [], "pass": False}
BEL = unreal.BlueprintEditorLibrary
char_bp = unreal.load_asset("/Game/Voyager/Blueprints/Characters/BP_GiantPursuer")
cdo = unreal.get_default_object(char_bp.generated_class())
mv = cdo.get_editor_property("character_movement")
mc = cdo.get_editor_property("mesh")
R["cdo"] = {
    "speed": mv.get_editor_property("max_walk_speed"),
    "orient": mv.get_editor_property("orient_rotation_to_movement"),
    "ctrl_yaw": cdo.get_editor_property("use_controller_rotation_yaw"),
    "anim": str(mc.get_editor_property("anim_class")),
    "mesh_pitch": float(mc.get_editor_property("relative_rotation").pitch),
    "mesh_scale": str(mc.get_editor_property("relative_scale3d")),
}
# Verify AMI chain from tick
for node in unreal.ObjectIterator(unreal.K2Node_Event):
    path = node.get_path_name()
    if "BP_GiantPursuer" not in path or "EventGraph" not in path:
        continue
    title = str(BEL.get_node_title(node))
    if "Tick" not in title:
        continue
    then = BEL.find_then_pin(node)
    if not then:
        continue
    for cp in then.list_connected_pins():
        owner = cp.get_owning_node()
        ot = str(BEL.get_node_title(owner))
        R["ami_chain"].append(ot)
        # follow then
        t2 = BEL.find_then_pin(owner)
        if t2:
            for cp2 in t2.list_connected_pins():
                o2 = cp2.get_owning_node()
                R["ami_chain"].append(str(BEL.get_node_title(o2)))

unreal.EditorLoadingAndSavingUtils.load_map("/Game/Voyager/Demo/Levels/LevelCover")
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
for a in eas.get_all_level_actors():
    lbl = a.get_actor_label()
    if "GiantPursuer" in lbl or lbl.startswith("PursuerPatrol_"):
        R["actors"].append({"label": lbl, "loc": str(a.get_actor_location()), "class": a.get_class().get_name()})

has_p = any("GiantPursuer" in a["label"] for a in R["actors"])
has_wp = sum(1 for a in R["actors"] if a["label"].startswith("PursuerPatrol_")) == 4
has_chain = any("Movement" in x or "Rotation" in x for x in R["ami_chain"])
R["pass"] = has_p and has_wp and has_chain and abs(R["cdo"]["mesh_pitch"]) < 1.0 and R["cdo"]["speed"] >= 400
json.dump(R, open(OUT, "w", encoding="utf-8"), indent=2)
print("PASS", R["pass"], "actors", len(R["actors"]), "chain", R["ami_chain"])