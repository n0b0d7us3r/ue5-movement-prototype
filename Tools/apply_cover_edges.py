# -*- coding: utf-8 -*-
"""Fix pursuer feet, orange cover-only blocks, remove bridge rails, invisible fall walls."""
import unreal, json, traceback

OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\apply_cover_edges_result.json"
R = {"steps": [], "errors": [], "spawned": []}

def log(m):
    print(m); unreal.log(m); R["steps"].append(m)

BEL = unreal.BlueprintEditorLibrary
CUBE = "/Engine/BasicShapes/Cube"
ROOF_Z = 800.0
A_CX, A_CY = 0.0, -2200.0
B_CX, B_CY = 2800.0, -2200.0
BRIDGE_W = 360.0
MAT_DIR = "/Game/Voyager/Materials"
MAT_PATH = MAT_DIR + "/M_CoverOrange"

eas = None

def scale_for(sx, sy, sz):
    return unreal.Vector(sx / 100.0, sy / 100.0, sz / 100.0)

def smc_of(actor):
    smc = None
    try:
        smc = actor.static_mesh_component
    except Exception:
        smc = None
    if smc is None:
        smc = actor.get_component_by_class(unreal.StaticMeshComponent)
    return smc

def spawn_cube(label, loc, scale, folder):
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
    smc = smc_of(actor)
    smc.set_static_mesh(mesh)
    actor.set_actor_scale3d(scale)
    try:
        smc.set_collision_enabled(unreal.CollisionEnabled.QUERY_AND_PHYSICS)
    except Exception as e:
        R["errors"].append("collision enable %s: %s" % (label, e))
    R["spawned"].append(label)
    return actor

def set_world_dynamic_block(smc, invisible=False):
    profile = "InvisibleWallDynamic" if invisible else "BlockAllDynamic"
    smc.set_collision_profile_name(profile)
    smc.set_collision_enabled(unreal.CollisionEnabled.QUERY_AND_PHYSICS)
    try:
        smc.set_collision_object_type(unreal.CollisionChannel.ECC_WORLD_DYNAMIC)
    except Exception:
        pass

def set_cover_static(smc):
    smc.set_collision_profile_name("BlockAll")
    smc.set_collision_enabled(unreal.CollisionEnabled.QUERY_AND_PHYSICS)
    try:
        smc.set_collision_object_type(unreal.CollisionChannel.ECC_WORLD_STATIC)
    except Exception:
        pass

def ensure_orange_material():
    if not unreal.EditorAssetLibrary.does_directory_exist(MAT_DIR):
        unreal.EditorAssetLibrary.make_directory(MAT_DIR)
        log("Created " + MAT_DIR)
    if unreal.EditorAssetLibrary.does_asset_exist(MAT_PATH):
        mat = unreal.load_asset(MAT_PATH)
        log("Loaded existing orange material")
        return mat
    factory = unreal.MaterialFactoryNew()
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    mat = tools.create_asset("M_CoverOrange", MAT_DIR, unreal.Material, factory)
    if not mat:
        R["errors"].append("orange material create failed")
        return None
    try:
        mel = unreal.MaterialEditingLibrary
        color = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -350, 0)
        color.set_editor_property("constant", unreal.LinearColor(1.0, 0.28, 0.02, 1.0))
        mel.connect_material_property(color, "", unreal.MaterialProperty.MP_BASE_COLOR)
        rough = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -350, 180)
        rough.set_editor_property("r", 0.55)
        mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
        try:
            mel.recompile_material(mat)
            log("Created and compiled M_CoverOrange")
        except Exception as ce:
            log("Material graph written; compile deferred: %s" % ce)
    except Exception as e:
        R["errors"].append("material graph: %s" % e)
        log(traceback.format_exc())
    unreal.EditorAssetLibrary.save_loaded_asset(mat, False)
    return mat

# --- 1) Fix pursuer mesh Z: mannequin origin is at the feet ---
hero_bp = unreal.load_asset("/Game/Voyager/Blueprints/Characters/ChildActors/BP_MainCharCover_UE4M")
char_bp = unreal.load_asset("/Game/Voyager/Blueprints/Characters/BP_GiantPursuer")
hero_cdo = unreal.get_default_object(hero_bp.generated_class())
char_cdo = unreal.get_default_object(char_bp.generated_class())
hero_mesh = hero_cdo.get_editor_property("mesh")
mc = char_cdo.get_editor_property("mesh")
cap = char_cdo.get_editor_property("capsule_component")
hero_loc = hero_mesh.get_editor_property("relative_location")
hero_rot = hero_mesh.get_editor_property("relative_rotation")
hh = float(hero_cdo.get_editor_property("capsule_component").get_editor_property("capsule_half_height"))
rr = float(hero_cdo.get_editor_property("capsule_component").get_editor_property("capsule_radius"))
cap.set_editor_property("capsule_half_height", hh)
cap.set_editor_property("capsule_radius", rr)
mc.set_editor_property("relative_location", unreal.Vector(float(hero_loc.x), float(hero_loc.y), float(hero_loc.z)))
mc.set_editor_property("relative_rotation", hero_rot)
mc.set_editor_property("relative_scale3d", unreal.Vector(1.5, 1.5, 1.5))
log("Pursuer mesh Z restored to hero feet offset %s; capsule hh=%s r=%s" % (hero_loc.z, hh, rr))
BEL.compile_blueprint(char_bp)
unreal.EditorAssetLibrary.save_loaded_asset(char_bp, False)
log("Saved BP_GiantPursuer")

# --- 2) Level ---
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Voyager/Demo/Levels/LevelCover")
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

orange = ensure_orange_material()

# Remove previous cover/invis/rails if re-running
for a in list(eas.get_all_level_actors()):
    lbl = a.get_actor_label()
    if lbl.startswith(("Cover", "Invis_")) or lbl in ("Bridge_RailN", "Bridge_RailS"):
        eas.destroy_actor(a)
        log("Removed " + lbl)

metal = None
for p in (
    "/Game/Voyager/Demo/Levels/LevelAssets/Environment/Materials/M_Metal_tiled",
    "/Game/Voyager/Demo/Meshes/M_Metal_tiled",
):
    metal = unreal.load_asset(p)
    if metal:
        break

# Non-cover geometry: WorldDynamic so cover traces (WorldStatic) miss them
for a in eas.get_all_level_actors():
    lbl = a.get_actor_label()
    if not lbl.startswith(("Bldg", "Roof", "Bridge")):
        continue
    smc = smc_of(a)
    if not smc:
        continue
    set_world_dynamic_block(smc, invisible=False)
    if metal:
        try:
            smc.set_material(0, metal)
        except Exception:
            pass
    try:
        smc.set_editor_property("can_ever_affect_navigation", True)
    except Exception:
        pass
    log("Non-cover WorldDynamic: " + lbl)

# Orange cover blocks (WorldStatic) — the only coverable blocks
COVER_H = 130.0
COVER_D = 50.0
COVER_W = 220.0
covers = [
    ("CoverA_1", unreal.Vector(-380.0, -1760.0, ROOF_Z + COVER_H / 2.0)),
    ("CoverA_2", unreal.Vector(360.0, -2620.0, ROOF_Z + COVER_H / 2.0)),
    ("CoverA_3", unreal.Vector(-520.0, -2580.0, ROOF_Z + COVER_H / 2.0)),
    ("CoverB_1", unreal.Vector(2420.0, -1760.0, ROOF_Z + COVER_H / 2.0)),
    ("CoverB_2", unreal.Vector(3180.0, -2620.0, ROOF_Z + COVER_H / 2.0)),
    ("CoverB_3", unreal.Vector(3220.0, -1780.0, ROOF_Z + COVER_H / 2.0)),
]
for label, loc in covers:
    actor = spawn_cube(label, loc, scale_for(COVER_W, COVER_D, COVER_H), "Cover")
    if not actor:
        continue
    smc = smc_of(actor)
    set_cover_static(smc)
    if orange:
        smc.set_material(0, orange)
    try:
        smc.set_editor_property("can_ever_affect_navigation", True)
    except Exception:
        pass
    log("Cover block " + label)

# Invisible walls on bridge sides (rails removed)
bridge_cx = 1400.0
bridge_len = 1040.0
wall_h = 220.0
wall_t = 30.0
invis = [
    ("Invis_BridgeN", unreal.Vector(bridge_cx, A_CY + BRIDGE_W / 2.0, ROOF_Z + wall_h / 2.0),
     scale_for(bridge_len, wall_t, wall_h)),
    ("Invis_BridgeS", unreal.Vector(bridge_cx, A_CY - BRIDGE_W / 2.0, ROOF_Z + wall_h / 2.0),
     scale_for(bridge_len, wall_t, wall_h)),
]
for label, loc, scale in invis:
    actor = spawn_cube(label, loc, scale, "InvisibleWalls")
    if not actor:
        continue
    smc = smc_of(actor)
    set_world_dynamic_block(smc, invisible=True)
    try:
        smc.set_visibility(False, True)
        smc.set_hidden_in_game(True)
        actor.set_actor_hidden_in_game(True)
    except Exception as e:
        R["errors"].append("hide %s: %s" % (label, e))
    try:
        smc.set_editor_property("can_ever_affect_navigation", True)
    except Exception:
        pass
    log("Invisible wall " + label)

# Respawn pursuer so instance picks up corrected mesh Z; keep roof B spawn
spawn_z = ROOF_Z + hh + 7.0
pursuer = None
for a in list(eas.get_all_level_actors()):
    if a.get_actor_label() == "BP_GiantPursuer" or "GiantPursuer" in a.get_class().get_name():
        pursuer = a
        eas.destroy_actor(a)
        log("Removed old pursuer")
enemy = eas.spawn_actor_from_class(char_bp.generated_class(), unreal.Vector(B_CX, B_CY, spawn_z))
if enemy:
    enemy.set_actor_label("BP_GiantPursuer")
    enemy.set_actor_scale3d(unreal.Vector(1.0, 1.0, 1.0))
    enemy.set_actor_rotation(unreal.Rotator(pitch=0.0, yaw=180.0, roll=0.0), False)
    # force instance mesh transform in case of leftover override
    em = enemy.get_editor_property("mesh")
    if em:
        em.set_editor_property("relative_location", unreal.Vector(float(hero_loc.x), float(hero_loc.y), float(hero_loc.z)))
        em.set_editor_property("relative_rotation", hero_rot)
        em.set_editor_property("relative_scale3d", unreal.Vector(1.5, 1.5, 1.5))
    loc = enemy.get_actor_location()
    log("Pursuer respawned %s mesh_z=%s" % (loc, em.get_editor_property("relative_location").z if em else None))
else:
    R["errors"].append("pursuer spawn failed")

# Keep player start
for a in eas.get_all_level_actors():
    if a.get_class().get_name() == "PlayerStart":
        a.set_actor_location(unreal.Vector(A_CX, A_CY, ROOF_Z + 92.0), False, True)
        log("PlayerStart kept on roof A")

try:
    unreal.SystemLibrary.execute_console_command(
        unreal.EditorLevelLibrary.get_editor_world(), "RebuildNavigation")
    log("RebuildNavigation issued")
except Exception as e:
    R["errors"].append("rebuild nav: %s" % e)

saved = False
try:
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    saved = True
    log("Level saved")
except Exception as e:
    R["errors"].append("save: %s" % e)
try:
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    log("Dirty packages saved")
except Exception as e:
    R["errors"].append("save dirty: %s" % e)

R["saved"] = saved
json.dump(R, open(OUT, "w", encoding="utf-8"), indent=2)
log("WROTE " + OUT)