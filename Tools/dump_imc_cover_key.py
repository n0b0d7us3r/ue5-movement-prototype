# -*- coding: utf-8 -*-
import unreal
import json
import os
import traceback

OUT = r"D:\PROJECT\VoyagerCoverTest\Tools\imc_key_dump.json"
MARKER = r"D:\PROJECT\VoyagerCoverTest\Tools\dump_marker.txt"

def log(msg):
    print(msg)
    unreal.log(msg)

def key_str(key_obj):
    if key_obj is None:
        return "None"
    try:
        return str(key_obj.get_editor_property("key_name"))
    except Exception:
        pass
    try:
        return str(key_obj)
    except Exception:
        return repr(key_obj)

def get_mappings(imc):
    # Prefer DefaultKeyMappings.Mappings (UE 5.7+)
    try:
        dkm = imc.get_editor_property("default_key_mappings")
        if dkm is not None:
            maps = dkm.get_editor_property("mappings")
            if maps is not None and len(maps) > 0:
                return "default_key_mappings.mappings", maps
    except Exception as e:
        log("default_key_mappings err: %s" % e)
    try:
        maps = imc.get_editor_property("mappings")
        if maps is not None and len(maps) > 0:
            return "mappings(deprecated)", maps
    except Exception as e:
        log("mappings err: %s" % e)
    return None, []

def dump_imc(path):
    log("LOAD %s" % path)
    imc = unreal.load_asset(path)
    if not imc:
        return {"path": path, "error": "load_failed", "mappings": [], "source": None}
    label, mappings = get_mappings(imc)
    log("SOURCE %s count=%s" % (label, len(mappings) if mappings is not None else 0))
    rows = []
    for m in mappings:
        try:
            action = m.get_editor_property("action")
        except Exception:
            action = None
        name = action.get_name() if action else "None"
        keys = []
        try:
            kv = m.get_editor_property("key")
            keys.append(key_str(kv))
        except Exception:
            try:
                kv = m.get_editor_property("keys")
                if kv is not None:
                    for x in kv:
                        keys.append(key_str(x))
            except Exception:
                pass
        rows.append({"action": name, "keys": keys})
        log("MAP %s -> %s" % (name, keys))
    return {"path": path, "source": label, "mappings": rows}

def main():
    open(MARKER, "w", encoding="utf-8").write("started\n")
    log("DUMP START")
    result = {
        "IMC_Default": dump_imc("/Game/Voyager/Inputs/IMC_Default"),
        "IMC_Cover": dump_imc("/Game/Voyager/Inputs/IMC_Cover"),
    }
    cover = []
    for block_name, block in result.items():
        for row in block.get("mappings", []):
            an = row.get("action") or ""
            if ("Cover" in an) or an in ("IA_Aim", "IA_Fire", "IA_Crouch", "IA_Sprint", "IA_Jump", "IA_Reload", "IA_Interact"):
                cover.append({"imc": block_name, "action": an, "keys": row.get("keys")})
    result["cover_related"] = cover
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    log("WROTE %s" % OUT)
    for c in cover:
        log("COVER_RELATED %s %s -> %s" % (c["imc"], c["action"], c["keys"]))
    open(MARKER, "a", encoding="utf-8").write("done\n")

try:
    main()
except Exception:
    err = traceback.format_exc()
    print(err)
    unreal.log_error(err)
    open(MARKER, "w", encoding="utf-8").write(err)
    raise