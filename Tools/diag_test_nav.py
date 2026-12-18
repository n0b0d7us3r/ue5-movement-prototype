# -*- coding: utf-8 -*-
import unreal, json
OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\diag_test_nav.json"
R = {"test": [], "work": [], "errors": []}
# We're in Work project - can't easily load Test. Copy Test level temporarily? 
# Instead read Test map via loading it (different project content path won't be in this uproject)
# Check if Test content is available as file copy of bounds from umap - use Work's copy from earlier restore.

# Load Test level by mounting? Simpler: copy LevelCover from Test again and ONLY inspect bounds before any edit.
import shutil, os
src = r"D:\PROJECT\VoyagerCoverTest\Content\Voyager\Demo\Levels\LevelCover.umap"
# Don't overwrite yet - use EditorAssetLibrary load from Work's current

unreal.EditorLoadingAndSavingUtils.load_map("/Game/Voyager/Demo/Levels/LevelCover")
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
for a in eas.get_all_level_actors():
    cn = a.get_class().get_name()
    if cn in ("NavMeshBoundsVolume", "RecastNavMesh"):
        R["work"].append({
            "class": cn, "label": a.get_actor_label(),
            "loc": [a.get_actor_location().x, a.get_actor_location().y, a.get_actor_location().z],
            "scale": [a.get_actor_scale3d().x, a.get_actor_scale3d().y, a.get_actor_scale3d().z],
        })

# Inspect CubeBuilder default sizes on current
for a in eas.get_all_level_actors():
    if a.get_class().get_name() == "NavMeshBoundsVolume":
        b = a.get_editor_property("brush_builder")
        info = {"builder": str(b)}
        if b:
            for p in ("x", "y", "z", "min", "max"):
                try: info[p] = b.get_editor_property(p)
                except Exception: pass
        R["builder"] = info

# Try NavigationSystemV1 methods list
world = unreal.EditorLevelLibrary.get_editor_world()
navsys = unreal.NavigationSystemV1.get_navigation_system(world)
R["navsys_methods"] = [m for m in dir(navsys) if not m.startswith("_") and any(k in m.lower() for k in ("build","rebuild","dirty","nav","gen","update"))]
R["navsys_static"] = [m for m in dir(unreal.NavigationSystemV1) if not m.startswith("_") and any(k in m.lower() for k in ("build","rebuild","dirty","main","create"))]

# Try get_main_nav_data
try:
    nd = unreal.NavigationSystemV1.get_main_nav_data(world)
    R["main_nav"] = str(nd)
    if nd:
        R["main_nav_methods"] = [m for m in dir(nd) if not m.startswith("_") and any(k in m.lower() for k in ("build","rebuild","dirty","tile"))][:40]
except Exception as e:
    R["main_nav_err"] = str(e)

json.dump(R, open(OUT,"w",encoding="utf-8"), indent=2)
print("WROTE", OUT)