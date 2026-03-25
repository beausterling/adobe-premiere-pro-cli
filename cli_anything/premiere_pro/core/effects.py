"""Effects, color correction, and stabilization commands."""

from ..utils.premiere_backend import run, escape_for_extendscript as esc


def apply_effect(node_id: str, effect_name: str):
    return run(f"""
        app.enableQE();
        var qeSeq = qe.project.getActiveSequence();
        if (!qeSeq) return __error("No active sequence (QE)");
        var result = __findClip("{esc(node_id)}");
        if (!result) return __error("Clip not found");
        var qeTrack = result.trackType === "video"
            ? qeSeq.getVideoTrackAt(result.trackIndex)
            : qeSeq.getAudioTrackAt(result.trackIndex);
        if (!qeTrack) return __error("QE track not found");
        var qeClip = qeTrack.getItemAt(result.clipIndex);
        if (!qeClip) return __error("QE clip not found");
        var effects = qe.project.getVideoEffectList();
        var found = false;
        for (var i = 0; i < effects.numItems; i++) {{
            if (effects[i].name === "{esc(effect_name)}") {{
                qeClip.addVideoEffect(effects[i]);
                found = true;
                break;
            }}
        }}
        if (!found) return __error("Effect not found: {esc(effect_name)}");
        return __result({{ applied: true, effect: "{esc(effect_name)}", clipName: result.clip.name }});
    """)


def apply_audio_effect(node_id: str, effect_name: str):
    return run(f"""
        app.enableQE();
        var qeSeq = qe.project.getActiveSequence();
        if (!qeSeq) return __error("No active sequence (QE)");
        var result = __findClip("{esc(node_id)}");
        if (!result) return __error("Clip not found");
        var qeTrack = qeSeq.getAudioTrackAt(result.trackIndex);
        if (!qeTrack) return __error("QE audio track not found");
        var qeClip = qeTrack.getItemAt(result.clipIndex);
        if (!qeClip) return __error("QE clip not found");
        var effects = qe.project.getAudioEffectList();
        var found = false;
        for (var i = 0; i < effects.numItems; i++) {{
            if (effects[i].name === "{esc(effect_name)}") {{
                qeClip.addAudioEffect(effects[i]);
                found = true;
                break;
            }}
        }}
        if (!found) return __error("Audio effect not found: {esc(effect_name)}");
        return __result({{ applied: true, effect: "{esc(effect_name)}" }});
    """)


def remove_effect(node_id: str, effect_name: str):
    return run(f"""
        var result = __findClip("{esc(node_id)}");
        if (!result) return __error("Clip not found");
        var clip = result.clip;
        var found = false;
        for (var i = clip.components.numItems - 1; i >= 0; i--) {{
            if (clip.components[i].displayName === "{esc(effect_name)}") {{
                clip.components[i].remove();
                found = true;
                break;
            }}
        }}
        if (!found) return __error("Effect not found: {esc(effect_name)}");
        return __result({{ removed: true, effect: "{esc(effect_name)}" }});
    """)


def list_effects():
    return run("""
        app.enableQE();
        var effects = qe.project.getVideoEffectList();
        var list = [];
        for (var i = 0; i < effects.numItems; i++) {
            list.push({ name: effects[i].name, index: i });
        }
        return __result(list);
    """)


def list_audio_effects():
    return run("""
        app.enableQE();
        var effects = qe.project.getAudioEffectList();
        var list = [];
        for (var i = 0; i < effects.numItems; i++) {
            list.push({ name: effects[i].name, index: i });
        }
        return __result(list);
    """)


def color_correct(node_id: str, exposure: float = None, contrast: float = None,
                   highlights: float = None, shadows: float = None,
                   saturation: float = None, temperature: float = None):
    setters = []
    for name, val in [("Exposure", exposure), ("Contrast", contrast),
                       ("Highlights", highlights), ("Shadows", shadows),
                       ("Saturation", saturation), ("Temperature", temperature)]:
        if val is not None:
            setters.append(f'if (name === "{name}") {{ prop.setValue({val}, true); changes.{name.lower()} = {val}; }}')
    setter_code = "\n                ".join(setters) if setters else ""

    return run(f"""
        app.enableQE();
        var qeSeq = qe.project.getActiveSequence();
        if (!qeSeq) return __error("No active sequence (QE)");
        var result = __findClip("{esc(node_id)}");
        if (!result) return __error("Clip not found");
        var clip = result.clip;
        var hasLumetri = false;
        for (var i = 0; i < clip.components.numItems; i++) {{
            if (clip.components[i].displayName === "Lumetri Color") {{ hasLumetri = true; break; }}
        }}
        if (!hasLumetri) {{
            var qeTrack = qeSeq.getVideoTrackAt(result.trackIndex);
            var qeClip = qeTrack.getItemAt(result.clipIndex);
            var effects = qe.project.getVideoEffectList();
            for (var i = 0; i < effects.numItems; i++) {{
                if (effects[i].name === "Lumetri Color") {{ qeClip.addVideoEffect(effects[i]); break; }}
            }}
        }}
        var changes = {{}};
        for (var i = 0; i < clip.components.numItems; i++) {{
            var comp = clip.components[i];
            if (comp.displayName === "Lumetri Color") {{
                for (var p = 0; p < comp.properties.numItems; p++) {{
                    var prop = comp.properties[p];
                    var name = prop.displayName;
                    {setter_code}
                }}
                break;
            }}
        }}
        return __result({{ colorCorrected: true, clipName: clip.name, changes: changes }});
    """)


def stabilize(node_id: str, smoothness: float = None):
    smooth_code = ""
    if smoothness is not None:
        smooth_code = f"""
        for (var i = 0; i < clip.components.numItems; i++) {{
            var comp = clip.components[i];
            if (comp.displayName === "Warp Stabilizer") {{
                for (var p = 0; p < comp.properties.numItems; p++) {{
                    if (comp.properties[p].displayName === "Smoothness") {{
                        comp.properties[p].setValue({smoothness}, true);
                    }}
                }}
                break;
            }}
        }}
        """

    return run(f"""
        app.enableQE();
        var qeSeq = qe.project.getActiveSequence();
        if (!qeSeq) return __error("No active sequence (QE)");
        var result = __findClip("{esc(node_id)}");
        if (!result) return __error("Clip not found");
        var qeTrack = qeSeq.getVideoTrackAt(result.trackIndex);
        if (!qeTrack) return __error("Warp Stabilizer requires a video clip");
        var qeClip = qeTrack.getItemAt(result.clipIndex);
        var effects = qe.project.getVideoEffectList();
        var found = false;
        for (var i = 0; i < effects.numItems; i++) {{
            if (effects[i].name === "Warp Stabilizer") {{ qeClip.addVideoEffect(effects[i]); found = true; break; }}
        }}
        if (!found) return __error("Warp Stabilizer not found");
        var clip = result.clip;
        {smooth_code}
        return __result({{ stabilized: true, clipName: clip.name }});
    """)
