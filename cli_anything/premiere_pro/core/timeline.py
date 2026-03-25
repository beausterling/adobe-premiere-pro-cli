"""Timeline editing commands: add, remove, move, trim, split clips."""

from ..utils.premiere_backend import run, escape_for_extendscript as esc


def get_active_sequence():
    return run("""
        var seq = app.project.activeSequence;
        if (!seq) return __error("No active sequence");
        var videoTracks = [];
        for (var t = 0; t < seq.videoTracks.numTracks; t++) {
            var track = seq.videoTracks[t];
            var clips = [];
            for (var c = 0; c < track.clips.numItems; c++) {
                var clip = track.clips[c];
                clips.push({
                    nodeId: clip.nodeId, name: clip.name,
                    start: __ticksToSeconds(clip.start.ticks),
                    end: __ticksToSeconds(clip.end.ticks),
                    inPoint: __ticksToSeconds(clip.inPoint.ticks),
                    outPoint: __ticksToSeconds(clip.outPoint.ticks),
                    duration: __ticksToSeconds(clip.duration.ticks)
                });
            }
            videoTracks.push({ index: t, name: track.name, numClips: track.clips.numItems, clips: clips });
        }
        var audioTracks = [];
        for (var t = 0; t < seq.audioTracks.numTracks; t++) {
            var track = seq.audioTracks[t];
            var clips = [];
            for (var c = 0; c < track.clips.numItems; c++) {
                var clip = track.clips[c];
                clips.push({
                    nodeId: clip.nodeId, name: clip.name,
                    start: __ticksToSeconds(clip.start.ticks),
                    end: __ticksToSeconds(clip.end.ticks),
                    duration: __ticksToSeconds(clip.duration.ticks)
                });
            }
            audioTracks.push({ index: t, name: track.name, numClips: track.clips.numItems, clips: clips });
        }
        return __result({
            name: seq.name, id: seq.sequenceID,
            frameSizeHorizontal: seq.frameSizeHorizontal,
            frameSizeVertical: seq.frameSizeVertical,
            end: __ticksToSeconds(seq.end),
            videoTracks: videoTracks, audioTracks: audioTracks
        });
    """)


def list_sequences():
    return run("""
        var project = app.project;
        if (!project) return __error("No project is open");
        var sequences = [];
        for (var i = 0; i < project.sequences.numSequences; i++) {
            var seq = project.sequences[i];
            sequences.push({
                name: seq.name, id: seq.sequenceID,
                videoTracks: seq.videoTracks.numTracks,
                audioTracks: seq.audioTracks.numTracks,
                end: __ticksToSeconds(seq.end)
            });
        }
        return __result(sequences);
    """)


def set_active_sequence(sequence_id: str):
    return run(f"""
        var seq = __findSequence("{esc(sequence_id)}");
        if (!seq) return __error("Sequence not found: {esc(sequence_id)}");
        app.project.activeSequence = seq;
        return __result({{ active: true, name: seq.name, id: seq.sequenceID }});
    """)


def add_to_timeline(item_id: str, track_index: int = 0, start_seconds: float = 0, audio_track_index: int = 0):
    return run(f"""
        var seq = app.project.activeSequence;
        if (!seq) return __error("No active sequence");
        var item = __findProjectItem("{esc(item_id)}");
        if (!item) return __error("Project item not found: {esc(item_id)}");
        var startTicks = __secondsToTicks({start_seconds}).toString();
        seq.insertClip(item, startTicks, {track_index}, {audio_track_index});
        return __result({{ added: true, item: item.name, trackIndex: {track_index}, startSeconds: {start_seconds} }});
    """)


def remove_from_timeline(node_id: str, ripple: bool = False):
    r = "true" if ripple else "false"
    return run(f"""
        var result = __findClip("{esc(node_id)}");
        if (!result) return __error("Clip not found: {esc(node_id)}");
        var clip = result.clip;
        clip.remove({r}, {r});
        return __result({{ removed: true, clipName: clip.name }});
    """)


def move_clip(node_id: str, new_start_seconds: float):
    return run(f"""
        var result = __findClip("{esc(node_id)}");
        if (!result) return __error("Clip not found: {esc(node_id)}");
        var clip = result.clip;
        clip.start = __secondsToTicks({new_start_seconds}).toString();
        return __result({{ moved: true, clipName: clip.name, newStart: {new_start_seconds} }});
    """)


def trim_clip(node_id: str, new_in_seconds: float = None, new_out_seconds: float = None):
    in_code = f'clip.inPoint = __secondsToTicks({new_in_seconds}).toString();' if new_in_seconds is not None else ""
    out_code = f'clip.outPoint = __secondsToTicks({new_out_seconds}).toString();' if new_out_seconds is not None else ""
    return run(f"""
        var result = __findClip("{esc(node_id)}");
        if (!result) return __error("Clip not found: {esc(node_id)}");
        var clip = result.clip;
        {in_code}
        {out_code}
        return __result({{
            trimmed: true, clipName: clip.name,
            inPoint: __ticksToSeconds(clip.inPoint.ticks),
            outPoint: __ticksToSeconds(clip.outPoint.ticks)
        }});
    """)


def split_clip(time_seconds: float, track_index: int = 0, track_type: str = "video"):
    track_getter = f"seq.getVideoTrackAt({track_index})" if track_type == "video" else f"seq.getAudioTrackAt({track_index})"
    return run(f"""
        app.enableQE();
        var seq = qe.project.getActiveSequence();
        if (!seq) return __error("No active sequence (QE)");
        var track = {track_getter};
        if (!track) return __error("Track not found");
        var timeTicks = __secondsToTicks({time_seconds}).toString();
        track.razor(timeTicks);
        return __result({{ split: true, atSeconds: {time_seconds}, trackIndex: {track_index}, trackType: "{track_type}" }});
    """)


def speed_change(node_id: str, speed_percent: float, reverse: bool = False):
    speed_val = f'"-{speed_percent}"' if reverse else f'"{speed_percent}"'
    return run(f"""
        app.enableQE();
        var result = __findClip("{esc(node_id)}");
        if (!result) return __error("Clip not found");
        result.clip.setSpeed({speed_val});
        return __result({{ speedChanged: true, clipName: result.clip.name, speed: {speed_percent}, reverse: {"true" if reverse else "false"} }});
    """)


def get_clip_properties(node_id: str):
    return run(f"""
        var result = __findClip("{esc(node_id)}");
        if (!result) return __error("Clip not found: {esc(node_id)}");
        var clip = result.clip;
        var props = {{
            nodeId: clip.nodeId, name: clip.name,
            trackIndex: result.trackIndex, trackType: result.trackType,
            start: __ticksToSeconds(clip.start.ticks),
            end: __ticksToSeconds(clip.end.ticks),
            inPoint: __ticksToSeconds(clip.inPoint.ticks),
            outPoint: __ticksToSeconds(clip.outPoint.ticks),
            duration: __ticksToSeconds(clip.duration.ticks),
            mediaType: clip.mediaType
        }};
        try {{
            if (clip.components) {{
                var effects = [];
                for (var i = 0; i < clip.components.numItems; i++) {{
                    effects.push({{ displayName: clip.components[i].displayName, matchName: clip.components[i].matchName }});
                }}
                props.effects = effects;
            }}
        }} catch(e) {{}}
        return __result(props);
    """)


def create_sequence(name: str, preset_path: str = None):
    if preset_path:
        create_code = f'app.project.createNewSequenceFromPreset("{esc(name)}", "{esc(preset_path)}");'
    else:
        create_code = f'app.project.createNewSequence("{esc(name)}");'
    return run(f"""
        {create_code}
        var seq = app.project.activeSequence;
        if (!seq) return __error("Failed to create sequence");
        return __result({{ created: true, name: seq.name, id: seq.sequenceID }});
    """)


def auto_reframe(target_width: int, target_height: int, sequence_id: str = None):
    seq_lookup = (
        f'var seq = __findSequence("{esc(sequence_id)}"); if (!seq) return __error("Sequence not found");'
        if sequence_id
        else 'var seq = app.project.activeSequence; if (!seq) return __error("No active sequence");'
    )
    return run(f"""
        {seq_lookup}
        seq.autoReframeSequence({target_width}, {target_height}, false);
        return __result({{ reframed: true, name: seq.name, targetSize: "{target_width}x{target_height}" }});
    """)
