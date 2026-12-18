# -*- coding: utf-8 -*-
"""Place standing BP_GiantPursuer on restored LevelCover; do not touch Recast."""
import unreal
import json

OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\place_pursuer_result.json"
R = {"steps": [], "errors": [], "verify": {}}

def log(m):
    print(m); unreal.log(m); R["steps"].append(m)

BEL = unreal.BlueprintEditorLibrary
char_bp = unreal.load_asset("/Game/Voyager/Blueprints/Characters/BP_GiantPursuer")
hero_bp = unreal.load_asset("/Game/Voyager/Blueprints/Characters/ChildActors/BP_MainCharCover_UE4M")
hero_cdo = unreal.get_default_object(hero_bp.generated_class())
char_cdo = unreal.get_default_object(char_bp.generated_class())
mc = char_cdo.get_editor_property("mesh")
cap = char_cdo.get_editor_property("capsule_component")
rot = mc.get_editor_property("relative_rotation")
hh = float(cap.get_editor_property("capsule_half_height"))
R["verify"]["cdo_rot"] = {"pitch": float(rot.pitch), "yaw": float(rot.yaw), "roll": float(rot.roll)}
R["verify"]["cdo_scale"] = str(mc.get_editor_property("relative_scale3d"))
R["verify"]["cdo_cap"] = [hh, float(cap.get_editor_property("capsule_radius"))]
standing = abs(float(rot.pitch)) < 1.0
log("CDO standing=%s rot=%s" % (standing, R["verify"]["cdo_rot"]))

# If somehow still lying, re-copy hero rot with keywords
if not standing:
    hero_mesh = hero_cdo.get_editor_property("mesh")
    hero_rot = hero_mesh.get_editor_property("relative_rotation")
    mc.set_editor_property("relative_rotation", hero_rot)
    BEL.compile_blueprint(char_bp)
    unreal.EditorAssetLibrary.save_loaded_asset(char_bp, False)
    rot = mc.get_editor_property("relative_rotation")
    R["verify"]["cdo_rot"] = {"pitch": float(rot.pitch), "yaw": float(rot.yaw), "roll": float(rot.roll)}
    standing = abs(float(rot.pitch)) < 1.0
    log("Re-fixed rot standing=%s" % standing)

unreal.EditorLoadingAndSavingUtils.load_map("/Game/Voyager/Demo/Levels/LevelCover")
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

nav = []
for a in eas.get_all_level_actors():
    cn = a.get_class().get_name()
    if cn == "RecastNavMesh":
        nav.append({
            "label": a.get_actor_label(),
            "r": a.get_editor_property("agent_radius"),
            "h": a.get_editor_property("agent_height"),
        })
R["verify"]["nav"] = nav
log("Nav after restore: %s" % nav)

for a in list(eas.get_all_level_actors()):
    if "GiantPursuer" in a.get_actor_label():
        eas.destroy_actor(a)
        log("Removed old pursuer")

ps_loc = unreal.Vector(255.0, -2140.0, 134.0)
ps_yaw = 0.0
for a in eas.get_all_level_actors():
    if a.get_class().get_name() == "PlayerStart":
        ps_loc = a.get_actor_location()
        ps_yaw = float(a.get_actor_rotation().yaw)
        break

spawn = unreal.Vector(ps_loc.x + 500.0, ps_loc.y + 400.0, float(ps_loc.z) + hh + 2.0)
actor = eas.spawn_actor_from_class(char_bp.generated_class(), spawn)
if not actor:
    R["errors"].append("spawn failed")
else:
    actor.set_actor_label("BP_GiantPursuer")
    actor.set_actor_scale3d(unreal.Vector(1.0, 1.0, 1.0))
    try:
        actor.set_actor_rotation(unreal.Rotator(pitch=0.0, yaw=ps_yaw + 180.0, roll=0.0), False)
    except Exception as e:
        R["errors"].append("rot actor: %s" % e)
    log("Placed at %s" % actor.get_actor_location())
    R["verify"]["spawn"] = str(actor.get_actor_location())

unreal.EditorLevelLibrary.save_current_level()
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
log("Saved")

R["pass"] = standing and len(nav) > 0 and ("spawn" in R["verify"])
R["verify"]["standing_ok"] = standing
R["verify"]["nav_ok"] = len(nav) > 0
log("PASS=%s" % R["pass"])
json.dump(R, open(OUT, "w", encoding="utf-8"), indent=2)
log("WROTE " + OUT)