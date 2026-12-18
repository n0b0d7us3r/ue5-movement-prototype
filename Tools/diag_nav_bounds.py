# -*- coding: utf-8 -*-
import unreal, json, traceback
OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\diag_nav_bounds.json"
R = {"bounds": [], "nav": [], "tests": [], "errors": []}
def log(m):
    print(m); unreal.log(m); R.setdefault("steps", []).append(m)

unreal.EditorLoadingAndSavingUtils.load_map("/Game/Voyager/Demo/Levels/LevelCover")
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
world = unreal.EditorLevelLibrary.get_editor_world()

for a in eas.get_all_level_actors():
    cn = a.get_class().get_name()
    lbl = a.get_actor_label()
    if "Nav" in cn or "Nav" in lbl or "Recast" in cn or "Bounds" in cn:
        entry = {
            "label": lbl, "class": cn,
            "loc": {"x": a.get_actor_location().x, "y": a.get_actor_location().y, "z": a.get_actor_location().z},
            "scale": {"x": a.get_actor_scale3d().x, "y": a.get_actor_scale3d().y, "z": a.get_actor_scale3d().z},
            "rot": str(a.get_actor_rotation()),
        }
        # brush/box extent
        for prop in ("brush_builder", "brush", "sprite_scale"):
            try:
                entry[prop] = str(a.get_editor_property(prop))
            except Exception:
                pass
        # components
        try:
            root = a.get_editor_property("root_component")
            if root:
                entry["root_class"] = root.get_class().get_name()
                try:
                    entry["box_extent"] = str(root.get_editor_property("box_extent"))
                except Exception:
                    pass
                try:
                    entry["relative_scale"] = str(root.get_editor_property("relative_scale3d"))
                except Exception:
                    pass
        except Exception as e:
            entry["root_err"] = str(e)
        if cn == "RecastNavMesh":
            for p in ("agent_radius", "agent_height", "tile_size_uu", "cell_size", "cell_height"):
                try: entry[p] = a.get_editor_property(p)
                except Exception: pass
            R["nav"].append(entry)
        else:
            R["bounds"].append(entry)
        log("%s %s scale=%s loc=%s" % (cn, lbl, entry["scale"], entry["loc"]))

# Test project at various points
pts = [
    ("origin", unreal.Vector(0, 0, 100)),
    ("pursuer_xy_floor", unreal.Vector(755.8, -1740.8, 140)),
    ("pursuer_center", unreal.Vector(755.8, -1740.8, 221)),
    ("player_start", unreal.Vector(255.8, -2140.8, 134)),
    ("mid", unreal.Vector(500, -1900, 150)),
]
for name, p in pts:
    try:
        # project_point_to_navigation(world_context, point, nav_data, filter, query_extent)
        res = unreal.NavigationSystemV1.project_point_to_navigation(
            world, p, None, None, unreal.Vector(1000, 1000, 1000))
        R["tests"].append({"name": name, "in": str(p), "out": str(res), "ok": res is not None})
    except Exception as e:
        R["tests"].append({"name": name, "err": str(e)})
    try:
        path = unreal.NavigationSystemV1.find_path_to_location_synchronously(
            world, unreal.Vector(755.8, -1740.8, 140), unreal.Vector(255.8, -2140.8, 134))
        if name == "pursuer_xy_floor":
            R["path_floor"] = {
                "valid": path.is_valid() if path else None,
                "partial": path.is_partial() if path else None,
                "len": len(list(path.get_path_points())) if path and path.is_valid() and hasattr(path, "get_path_points") else None,
            }
    except Exception as e:
        if name == "pursuer_xy_floor":
            R["path_floor_err"] = str(e)

# Random point on nav
try:
    rnd = unreal.NavigationSystemV1.get_random_point_in_navigable_radius(world, unreal.Vector(0,0,100), 5000.0)
    R["random_nav_point"] = str(rnd)
except Exception as e:
    R["random_err"] = str(e)

json.dump(R, open(OUT,"w",encoding="utf-8"), indent=2)
log("WROTE "+OUT)