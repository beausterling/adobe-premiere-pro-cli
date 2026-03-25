"""Audio commands: levels, mute, markers, playback."""

from ..utils.premiere_backend import run, escape_for_extendscript as esc


def adjust_levels(node_id: str, level_db: float):
    return run(f"""
        var result = __findClip("{esc(node_id)}");
        if (!result) return __error("Clip not found");
        var clip = result.clip;
        for (var i = 0; i < clip.components.numItems; i++) {{
            var comp = clip.components[i];
            if (comp.displayName === "Volume" || comp.matchName === "audioVolume") {{
                for (var p = 0; p < comp.properties.numItems; p++) {{
                    if (comp.properties[p].displayName === "Level") {{
                        comp.properties[p].setValue({level_db}, true);
                        return __result({{ adjusted: true, clipName: clip.name, levelDb: {level_db} }});
                    }}
                }}
            }}
        }}
        return __error("Could not find Volume/Level property on clip");
    """)


def mute_track(track_index: int, muted: bool = True):
    m = "1" if muted else "0"
    return run(f"""
        var seq = app.project.activeSequence;
        if (!seq) return __error("No active sequence");
        if ({track_index} >= seq.audioTracks.numTracks) return __error("Track index out of range");
        var track = seq.audioTracks[{track_index}];
        track.setMute({m});
        return __result({{ trackIndex: {track_index}, muted: {"true" if muted else "false"}, trackName: track.name }});
    """)


def add_marker(time_seconds: float, name: str = None, comments: str = None,
               color: int = None, duration_seconds: float = None):
    extras = []
    if name:
        extras.append(f'marker.name = "{esc(name)}";')
    if comments:
        extras.append(f'marker.comments = "{esc(comments)}";')
    if color is not None:
        extras.append(f"marker.setColorByIndex({color});")
    if duration_seconds:
        extras.append(f"marker.end = __secondsToTicks({time_seconds + duration_seconds}).toString();")
    extras_code = "\n        ".join(extras)
    return run(f"""
        var seq = app.project.activeSequence;
        if (!seq) return __error("No active sequence");
        var timeTicks = __secondsToTicks({time_seconds}).toString();
        var marker = seq.markers.createMarker(parseFloat(timeTicks));
        {extras_code}
        return __result({{ added: true, timeSeconds: {time_seconds}, name: marker.name }});
    """)


def list_markers():
    return run("""
        var seq = app.project.activeSequence;
        if (!seq) return __error("No active sequence");
        var list = [];
        var marker = seq.markers.getFirstMarker();
        while (marker) {
            list.push({
                name: marker.name, comments: marker.comments,
                startSeconds: __ticksToSeconds(marker.start.ticks),
                endSeconds: __ticksToSeconds(marker.end.ticks),
                type: marker.type
            });
            marker = seq.markers.getNextMarker(marker);
        }
        return __result(list);
    """)


def play():
    return run("""
        app.enableQE();
        qe.startPlayback();
        return __result({ playing: true });
    """)


def stop():
    return run("""
        app.enableQE();
        qe.stopPlayback();
        return __result({ stopped: true });
    """)
