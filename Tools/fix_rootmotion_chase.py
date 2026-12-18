# -*- coding: utf-8 -*-
import unreal, json
OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\fix_rootmotion_chase_result.json"
R = {"steps": [], "errors": [], "verify": {}}
def log(m):
    print(m); unreal.log(m); R["steps"].append(m)

BEL = unreal.BlueprintEditorLibrary
walk = unreal.load_asset("/Game/Voyager/Demo/Animations/Soldier/ThirdPerson/Anim_ThirdPersonWalk")
idle = unreal.load_asset("/Game/Voyager/Demo/Animations/Soldier/ThirdPerson/Anim_ThirdPersonIdle")

def dump_anim(a, key):
    info = {"path": a.get_path_name() if a else None}
    if not a: 
        R[key]=info; return
    for p in ("enable_root_motion", "force_root_lock", "root_motion_root_lock",
              "additive_anim_type", "rate_scale", "looping"):
        try: info[p] = a.get_editor_property(p)
        except Exception as e: info[p] = "ERR:"+str(e)
    # list matching props
    info["rm_props"] = [x for x in dir(a) if "root" in x.lower() or "motion" in x.lower()]
    R[key]=info
    log("%s %s" % (key, info))

dump_anim(walk, "walk")
dump_anim(idle, "idle")

# Disable root motion on walk (and idle)
for anim, name in ((walk, "walk"), (idle, "idle")):
    if not anim: continue
    for prop, val in (("enable_root_motion", False), ("force_root_lock", False)):
        try:
            anim.set_editor_property(prop, val)
            log("set %s.%s=%s now=%s" % (name, prop, val, anim.get_editor_property(prop)))
        except Exception as e:
            R["errors"].append("%s.%s: %s" % (name, prop, e))
    unreal.EditorAssetLibrary.save_loaded_asset(anim, False)

char_bp = unreal.load_asset("/Game/Voyager/Blueprints/Characters/BP_GiantPursuer")
cdo = unreal.get_default_object(char_bp.generated_class())
mc = cdo.get_editor_property("mesh")
mv = cdo.get_editor_property("character_movement")

# Mesh: ignore root motion from anims so CMC drives movement
for prop, val in (
    ("root_motion_mode", None),  # fill below
):
    pass
# Try enum values
try:
    # ERootMotionMode: NoRootMotionExtraction, IgnoreRootMotion, RootMotionFromEverything, RootMotionFromMontagesOnly
    for cand in ("IGNORE_ROOT_MOTION", "IgnoreRootMotion", "NO_ROOT_MOTION_EXTRACTION"):
        if hasattr(unreal.RootMotionMode, cand):
            mc.set_editor_property("root_motion_mode", getattr(unreal.RootMotionMode, cand))
            log("root_motion_mode=%s" % cand)
            break
    else:
        R["verify"]["RootMotionMode_members"] = [x for x in dir(unreal.RootMotionMode) if x.isupper() or not x.startswith("_")][:30]
except Exception as e:
    R["errors"].append("rm mode: %s" % e)

# Also ensure CMC not using anim root motion exclusively
try:
    mv.set_editor_property("b_allow_physics_rotation_during_anim_root_motion", True)
except Exception:
    pass

# Reconfirm chase graph still AMI-first
chain=[]
for node in unreal.ObjectIterator(unreal.K2Node_Event):
    if "BP_GiantPursuer" not in node.get_path_name(): continue
    if "Tick" not in str(BEL.get_node_title(node)): continue
    then = BEL.find_then_pin(node)
    if then:
        for cp in then.list_connected_pins():
            chain.append(str(BEL.get_node_title(cp.get_owning_node())))
R["verify"]["chain"]=chain

BEL.compile_blueprint(char_bp)
saved = unreal.EditorAssetLibrary.save_loaded_asset(char_bp, False)
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)

R["verify"]["walk_rm_after"] = walk.get_editor_property("enable_root_motion") if walk else None
try:
    R["verify"]["mesh_rm_mode"] = str(mc.get_editor_property("root_motion_mode"))
except Exception as e:
    R["verify"]["mesh_rm_mode"] = str(e)

R["pass"] = (R["verify"].get("walk_rm_after") is False) and any("Movement" in c for c in chain) and saved
log("PASS=%s" % R["pass"])
json.dump(R, open(OUT,"w",encoding="utf-8"), indent=2)
log("WROTE "+OUT)