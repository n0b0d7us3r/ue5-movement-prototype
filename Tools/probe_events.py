# -*- coding: utf-8 -*-
import unreal, json, traceback

OUT = r"D:\PROJECT\VoyagerCoverWork\Tools\fix_pursuer_result.json"
R = {"steps": [], "errors": [], "events": [], "pins": {}}
def log(m):
    print(m); unreal.log(m); R["steps"].append(m)

BEL = unreal.BlueprintEditorLibrary

char_bp = unreal.load_asset("/Game/Voyager/Blueprints/Characters/BP_GiantPursuer")
ai_bp = unreal.load_asset("/Game/Voyager/Blueprints/Characters/BP_GiantPursuerAI")
if not char_bp or not ai_bp:
    raise RuntimeError("Missing BPs")

# List events available
try:
    ev = list(BEL.list_events(ai_bp))
    R["events"] = [str(x) for x in ev]
    log("list_events count=%s" % len(ev))
except Exception as e:
    R["errors"].append("list_events: %s" % e)

ai_graph = BEL.find_event_graph(ai_bp)

# Try create_entry_point / add_event_override for Tick
for name in ["ReceiveTick", "EventTick", "Tick", "ReceiveBeginPlay", "BeginPlay"]:
    try:
        # add_event_override(blueprint, event_name?) - check signature via doc
        pass
    except Exception:
        pass

# Docs
R["create_entry_point_doc"] = getattr(BEL.create_entry_point, "__doc__", "")
R["add_event_override_doc"] = getattr(BEL.add_event_override, "__doc__", "")
R["list_events_doc"] = getattr(BEL.list_events, "__doc__", "")
R["create_node_doc"] = getattr(BEL.create_node_from_reference, "__doc__", "")

# Probe list_events structure
try:
    ev = list(BEL.list_events(ai_bp))
    samples = []
    for e in ev[:30]:
        s = {"str": str(e)[:200]}
        for prop in ("event_name", "name", "display_name", "function_name", "menu_name", "reference"):
            try:
                s[prop] = str(e.get_editor_property(prop))[:120]
            except Exception:
                try:
                    s[prop] = str(getattr(e, prop))[:120]
                except Exception:
                    pass
        samples.append(s)
    R["event_samples"] = samples
except Exception:
    R["errors"].append(traceback.format_exc())

# Try find_node_references with ReceiveTick
for q in ["ReceiveTick", "Receive Begin Play", "ReceiveBeginPlay", "Event Receive Tick", "Tick(float", "K2Node_Event"]:
    try:
        ms = list(BEL.find_node_references(ai_graph, q))
        R.setdefault("q", {})[q] = len(ms)
        if ms:
            R.setdefault("q_samples", {})[q] = [str(m)[:180] for m in ms[:3]]
    except Exception as e:
        R.setdefault("q", {})[q] = str(e)

# Try create_entry_point
try:
    # Guess API: create_entry_point(graph, name) or (blueprint, name)
    for args in [
        (ai_graph, "ReceiveTick"),
        (ai_bp, "ReceiveTick"),
        (ai_graph, "Tick"),
    ]:
        try:
            n = BEL.create_entry_point(*args)
            log("create_entry_point%s -> %s" % (args, n))
            R["entry"] = str(n)
            break
        except Exception as e:
            R.setdefault("entry_tries", []).append("%s -> %s" % (args, e))
except Exception:
    R["errors"].append(traceback.format_exc())

# add_event_override
try:
    for args in [
        (ai_bp, "ReceiveTick"),
        (ai_bp, unreal.Name("ReceiveTick")),
    ]:
        try:
            n = BEL.add_event_override(*args)
            log("add_event_override%s -> %s" % (args, n))
            break
        except Exception as e:
            R.setdefault("override_tries", []).append("%s -> %s" % (args, e))
except Exception:
    R["errors"].append(traceback.format_exc())

json.dump(R, open(OUT,"w",encoding="utf-8"), indent=2)
unreal.log("WROTE "+OUT)