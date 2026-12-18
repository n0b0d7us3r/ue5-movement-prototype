# -*- coding: utf-8 -*-
import unreal, json
OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\probe_thirdperson_anim.json"
R = {"anims": [], "errors": [], "factories": []}
def info(path):
    a = unreal.load_asset(path)
    if not a:
        return {"path": path, "missing": True}
    d = {"path": path, "class": a.get_class().get_name()}
    try:
        sk = a.get_editor_property("skeleton")
        d["skeleton"] = sk.get_path_name() if sk else None
    except Exception as e:
        d["skeleton_err"] = str(e)
    try:
        # AnimSequence
        d["rate"] = a.get_editor_property("rate_scale") if hasattr(a, "get_editor_property") else None
    except Exception:
        pass
    try:
        d["length"] = float(a.get_editor_property("sequence_length")) if a.get_class().get_name()=="AnimSequence" else None
    except Exception as e:
        d["length_err"] = str(e)
    # BlendSpace
    try:
        d["blend_sample_data"] = str(a.get_editor_property("sample_data"))[:200]
    except Exception:
        pass
    return d

paths = [
    "/Game/Voyager/Demo/Animations/Soldier/ThirdPerson/Anim_ThirdPersonIdle",
    "/Game/Voyager/Demo/Animations/Soldier/ThirdPerson/Anim_ThirdPersonWalk",
    "/Game/Voyager/Demo/Animations/Soldier/ThirdPerson/Anim_ThirdPersonRun",
    "/Game/Voyager/Demo/Animations/Soldier/ThirdPerson/BS_ThirdPerson_IdleRun",
    "/Game/Voyager/Demo/Meshes/UE4_Mannequin/SK_MannequinCover",
    "/Game/Voyager/Demo/Meshes/UE4_Mannequin/SK_MannequinCover_Skeleton",
    "/Game/Voyager/Demo/Animations/Soldier/AnimBP_Soldier",
    "/Game/Voyager/Demo/ThirdPersonExample/Characters/Mannequins/Animations/ABP_Manny",
    "/Game/Voyager/Demo/ThirdPersonExample/Characters/Mannequins/Meshes/SKM_Manny",
]
for p in paths:
    R["anims"].append(info(p))

# Check AnimBlueprintFactory availability
for name in dir(unreal):
    if "Anim" in name and "Factory" in name:
        R["factories"].append(name)

# AssetTools create anim bp?
R["has_AnimBlueprintFactory"] = hasattr(unreal, "AnimBlueprintFactory")
R["has_AnimBlueprint"] = hasattr(unreal, "AnimBlueprint")

json.dump(R, open(OUT,"w",encoding="utf-8"), indent=2)
print("WROTE", OUT, "factories", R["factories"][:20])