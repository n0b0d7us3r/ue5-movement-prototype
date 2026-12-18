# -*- coding: utf-8 -*-
import unreal, json
OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\probe_levelcover_actors.json"
R = {"actors": [], "classes": {}}
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Voyager/Demo/Levels/LevelCover")
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
for a in eas.get_all_level_actors():
    cn = a.get_class().get_name()
    R["classes"][cn] = R["classes"].get(cn, 0) + 1
    loc = a.get_actor_location()
    sc = a.get_actor_scale3d()
    entry = {
        "label": a.get_actor_label(),
        "class": cn,
        "loc": [round(loc.x,1), round(loc.y,1), round(loc.z,1)],
        "scale": [round(sc.x,2), round(sc.y,2), round(sc.z,2)],
    }
    # static mesh?
    try:
        smc = a.get_component_by_class(unreal.StaticMeshComponent)
        if smc:
            mesh = smc.get_editor_property("static_mesh")
            entry["mesh"] = mesh.get_path_name() if mesh else None
    except Exception:
        pass
    R["actors"].append(entry)
R["count"] = len(R["actors"])
json.dump(R, open(OUT,"w",encoding="utf-8"), indent=2)
print("WROTE", OUT, "count", R["count"])