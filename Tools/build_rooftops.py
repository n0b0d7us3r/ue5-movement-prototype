# -*- coding: utf-8 -*-
"""Replace LevelCover arena with two rooftops linked by a walkable bridge."""
import unreal, json, traceback

OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\build_rooftops_result.json"
R = {"steps": [], "errors": [], "spawned": [], "verify": {}}

def log(m):
    print(m); unreal.log(m); R["steps"].append(m)

KEEP_CLASSES = {
    "DirectionalLight", "SkyLight", "SkyAtmosphere", "ExponentialHeightFog",
    "VolumetricCloud", "PostProcessVolume", "SphereReflectionCapture",
    "NavMeshBoundsVolume", "RecastNavMesh", "PlayerStart", "BP_GiantPursuer_C",
    "InstancedFoliageActor", "WorldSettings", "DefaultPhysicsVolume",
    "GameplayDebuggerPlayerManager", "AbstractNavData",
}

# Geometry
CUBE = "/Engine/BasicShapes/Cube"
ROOF_Z = 800.0          # walkable roof top
BUILD_H = 800.0         # building height
BUILD_XY = 1800.0       # roof footprint
A_CX, A_CY = 0.0, -2200.0
B_CX, B_CY = 2800.0, -2200.0
BRIDGE_W = 360.0
BRIDGE_T = 40.0
PARAPET_H = 90.0
PARAPET_T = 30.0

eas = None

def spawn_cube(label, loc, scale, folder="Rooftops"):
    mesh = unreal.load_asset(CUBE)
    actor = eas.spawn_actor_from_class(unreal.StaticMeshActor, loc)
    if not actor:
        R["errors"].append("spawn failed " + label)
        return None
    actor.set_actor_label(label)
    try:
        actor.set_folder_path(folder)
    except Exception:
        pass
    smc = actor.static_mesh_component
    if smc is None:
        smc = actor.get_component_by_class(unreal.StaticMeshComponent)
    smc.set_static_mesh(mesh)
    actor.set_actor_scale3d(scale)
    try:
        smc.set_collision_enabled(unreal.CollisionEnabled.QUERY_AND_PHYSICS)
        # WorldDynamic: cover traces look for WorldStatic, so these blocks are not cover.
        smc.set_collision_profile_name("BlockAllDynamic")
        smc.set_collision_object_type(unreal.CollisionChannel.ECC_WORLD_DYNAMIC)
    except Exception as e:
        R["errors"].append("collision %s: %s" % (label, e))
    try:
        smc.set_editor_property("can_ever_affect_navigation", True)
    except Exception:
        pass
    mat = unreal.load_asset("/Game/Voyager/Demo/Levels/LevelAssets/Env/Infil1_City_Decos/Materials/M_Metal_tiled")
    if not mat:
        mat = unreal.load_asset("/Game/Voyager/Materials/M_Metal_tiled")
    # search once later if needed
    R["spawned"].append({
        "label": label,
        "loc": [loc.x, loc.y, loc.z],
        "scale": [scale.x, scale.y, scale.z],
    })
    return actor

def scale_for(sx, sy, sz):
    # Engine Cube is 100 uu
    return unreal.Vector(sx / 100.0, sy / 100.0, sz / 100.0)

unreal.EditorLoadingAndSavingUtils.load_map("/Game/Voyager/Demo/Levels/LevelCover")
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

# Remove old arena geometry / gameplay props; keep sky, nav, spawns
removed = 0
for a in list(eas.get_all_level_actors()):
    cn = a.get_class().get_name()
    lbl = a.get_actor_label()
    if cn in KEEP_CLASSES or lbl.startswith(("Roof", "Bridge", "Bldg", "Cover", "Invis_")):
        continue
    # keep nothing else from the old street arena
    try:
        eas.destroy_actor(a)
        removed += 1
    except Exception as e:
        R["errors"].append("destroy %s: %s" % (lbl, e))
log("Removed old actors: %d" % removed)

# Buildings: body from z=0 to roof, roof slab sits on top
for tag, cx, cy in (("A", A_CX, A_CY), ("B", B_CX, B_CY)):
    body_z = BUILD_H / 2.0
    spawn_cube("Bldg%s_Body" % tag,
               unreal.Vector(cx, cy, body_z),
               scale_for(BUILD_XY, BUILD_XY, BUILD_H))
    # thin roof plate, top at ROOF_Z
    spawn_cube("Roof%s_Deck" % tag,
               unreal.Vector(cx, cy, ROOF_Z - 10.0),
               scale_for(BUILD_XY + 40.0, BUILD_XY + 40.0, 20.0))
    # parapets; leave gap toward the bridge
    half = (BUILD_XY + 40.0) / 2.0
    # outer Y walls
    spawn_cube("Roof%s_WallN" % tag,
               unreal.Vector(cx, cy + half, ROOF_Z + PARAPET_H / 2.0),
               scale_for(BUILD_XY + 40.0, PARAPET_T, PARAPET_H))
    spawn_cube("Roof%s_WallS" % tag,
               unreal.Vector(cx, cy - half, ROOF_Z + PARAPET_H / 2.0),
               scale_for(BUILD_XY + 40.0, PARAPET_T, PARAPET_H))
    # far X wall (away from bridge)
    if tag == "A":
        spawn_cube("RoofA_WallW",
                   unreal.Vector(cx - half, cy, ROOF_Z + PARAPET_H / 2.0),
                   scale_for(PARAPET_T, BUILD_XY + 40.0, PARAPET_H))
        # east wall with gap for bridge
        gap = BRIDGE_W + 40.0
        side = (BUILD_XY + 40.0 - gap) / 2.0
        spawn_cube("RoofA_WallE_N",
                   unreal.Vector(cx + half, cy + (gap / 2.0 + side / 2.0), ROOF_Z + PARAPET_H / 2.0),
                   scale_for(PARAPET_T, side, PARAPET_H))
        spawn_cube("RoofA_WallE_S",
                   unreal.Vector(cx + half, cy - (gap / 2.0 + side / 2.0), ROOF_Z + PARAPET_H / 2.0),
                   scale_for(PARAPET_T, side, PARAPET_H))
    else:
        spawn_cube("RoofB_WallE",
                   unreal.Vector(cx + half, cy, ROOF_Z + PARAPET_H / 2.0),
                   scale_for(PARAPET_T, BUILD_XY + 40.0, PARAPET_H))
        gap = BRIDGE_W + 40.0
        side = (BUILD_XY + 40.0 - gap) / 2.0
        spawn_cube("RoofB_WallW_N",
                   unreal.Vector(cx - half, cy + (gap / 2.0 + side / 2.0), ROOF_Z + PARAPET_H / 2.0),
                   scale_for(PARAPET_T, side, PARAPET_H))
        spawn_cube("RoofB_WallW_S",
                   unreal.Vector(cx - half, cy - (gap / 2.0 + side / 2.0), ROOF_Z + PARAPET_H / 2.0),
                   scale_for(PARAPET_T, side, PARAPET_H))

for a in list(eas.get_all_level_actors()):
    if a.get_actor_label() in ("Bridge_RailN", "Bridge_RailS"):
        eas.destroy_actor(a)
        log("Removed " + a.get_actor_label())

# Bridge between inner roof edges
a_edge = A_CX + (BUILD_XY + 40.0) / 2.0
b_edge = B_CX - (BUILD_XY + 40.0) / 2.0
bridge_len = (b_edge - a_edge) + 80.0  # overlap onto both roofs
bridge_cx = (a_edge + b_edge) / 2.0
spawn_cube("Bridge_Deck",
           unreal.Vector(bridge_cx, A_CY, ROOF_Z - BRIDGE_T / 2.0),
           scale_for(bridge_len, BRIDGE_W, BRIDGE_T))
# no visible bridge curbs; invisible walls keep the player from falling
invis_h = 220.0
for label, y in (("Invis_BridgeN", A_CY + BRIDGE_W / 2.0), ("Invis_BridgeS", A_CY - BRIDGE_W / 2.0)):
    wall = spawn_cube(label,
                      unreal.Vector(bridge_cx, y, ROOF_Z + invis_h / 2.0),
                      scale_for(bridge_len, PARAPET_T, invis_h),
                      folder="InvisibleWalls")
    if wall:
        smc = wall.static_mesh_component if hasattr(wall, "static_mesh_component") else wall.get_component_by_class(unreal.StaticMeshComponent)
        smc.set_collision_profile_name("InvisibleWallDynamic")
        smc.set_collision_object_type(unreal.CollisionChannel.ECC_WORLD_DYNAMIC)
        smc.set_visibility(False, True)
        smc.set_hidden_in_game(True)
        wall.set_actor_hidden_in_game(True)
log("Bridge from x=%.0f to x=%.0f len=%.0f" % (a_edge, b_edge, bridge_len))

# Apply metal material if found
mat = None
for p in (
    "/Game/Voyager/Demo/Meshes/M_Metal_tiled",
    "/Game/Voyager/Materials/M_Metal_tiled",
):
    mat = unreal.load_asset(p)
    if mat:
        break
if not mat:
    # scan a couple known folders via asset registry
    try:
        assets = unreal.EditorAssetLibrary.list_assets("/Game/Voyager", True, False)
        for a in assets:
            if a.endswith("M_Metal_tiled.M_Metal_tiled") or a.endswith("/M_Metal_tiled"):
                mat = unreal.load_asset(a)
                if mat:
                    log("Material " + a)
                    break
    except Exception as e:
        R["errors"].append("mat scan: %s" % e)
if mat:
    for a in eas.get_all_level_actors():
        lbl = a.get_actor_label()
        if lbl.startswith(("Bldg", "Roof", "Bridge")):
            smc = a.static_mesh_component if hasattr(a, "static_mesh_component") else a.get_component_by_class(unreal.StaticMeshComponent)
            if smc:
                try:
                    smc.set_material(0, mat)
                except Exception:
                    pass
    log("Applied metal material")
else:
    log("No metal material; default cube material")

# Spawns: player on roof A, giant on roof B
spawn_z = ROOF_Z + 92.0
ps = None
pursuer = None
for a in eas.get_all_level_actors():
    if a.get_class().get_name() == "PlayerStart":
        ps = a
    if a.get_actor_label() == "BP_GiantPursuer" or "GiantPursuer" in a.get_class().get_name():
        pursuer = a

if ps:
    ps.set_actor_location(unreal.Vector(A_CX, A_CY, spawn_z), False, True)
    ps.set_actor_rotation(unreal.Rotator(pitch=0.0, yaw=0.0, roll=0.0), False)
    log("PlayerStart -> roof A %s" % ps.get_actor_location())
else:
    R["errors"].append("PlayerStart missing")

char_bp = unreal.load_asset("/Game/Voyager/Blueprints/Characters/BP_GiantPursuer")
if pursuer:
    eas.destroy_actor(pursuer)
    log("Removed old pursuer")
enemy_loc = unreal.Vector(B_CX, B_CY, spawn_z)
enemy = eas.spawn_actor_from_class(char_bp.generated_class(), enemy_loc)
if enemy:
    enemy.set_actor_label("BP_GiantPursuer")
    enemy.set_actor_scale3d(unreal.Vector(1.0, 1.0, 1.0))
    enemy.set_actor_rotation(unreal.Rotator(pitch=0.0, yaw=180.0, roll=0.0), False)
    log("Pursuer -> roof B %s" % enemy.get_actor_location())
else:
    R["errors"].append("pursuer spawn failed")

# Raise / keep nav bounds covering roofs
for a in eas.get_all_level_actors():
    if a.get_class().get_name() == "NavMeshBoundsVolume":
        # leave restored large bounds; just log
        R["verify"]["nav_bounds"] = str(a.get_actor_scale3d())
        log("Nav bounds scale %s loc %s" % (a.get_actor_scale3d(), a.get_actor_location()))

try:
    unreal.SystemLibrary.execute_console_command(
        unreal.EditorLevelLibrary.get_editor_world(), "RebuildNavigation")
    log("RebuildNavigation issued")
except Exception as e:
    R["errors"].append("rebuild nav: %s" % e)

try:
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    log("Level saved")
except Exception as e:
    R["errors"].append("save: %s" % e)
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)

# Verify
labels = []
for a in eas.get_all_level_actors():
    labels.append(a.get_actor_label())
need = ["BldgA_Body", "BldgB_Body", "RoofA_Deck", "RoofB_Deck", "Bridge_Deck", "Invis_BridgeN", "Invis_BridgeS"]
missing = [n for n in need if n not in labels]
R["verify"]["missing"] = missing
R["verify"]["roof_count"] = sum(1 for n in labels if n.startswith("Roof") or n.startswith("Bldg") or n.startswith("Bridge"))

ps_loc = None
en_loc = None
for a in eas.get_all_level_actors():
    if a.get_class().get_name() == "PlayerStart":
        l = a.get_actor_location(); ps_loc = [l.x, l.y, l.z]
    if a.get_actor_label() == "BP_GiantPursuer":
        l = a.get_actor_location(); en_loc = [l.x, l.y, l.z]
R["verify"]["player"] = ps_loc
R["verify"]["enemy"] = en_loc
player_on_a = ps_loc and abs(ps_loc[0] - A_CX) < 50 and abs(ps_loc[2] - spawn_z) < 30
enemy_on_b = en_loc and abs(en_loc[0] - B_CX) < 50 and abs(en_loc[2] - spawn_z) < 30
R["pass"] = (not missing) and player_on_a and enemy_on_b and len(R["errors"]) == 0
log("PASS=%s missing=%s player=%s enemy=%s" % (R["pass"], missing, ps_loc, en_loc))
json.dump(R, open(OUT, "w", encoding="utf-8"), indent=2)
log("WROTE " + OUT)