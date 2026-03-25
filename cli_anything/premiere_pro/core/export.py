"""Export commands: render, frame capture, XML/AAF export."""

from ..utils.premiere_backend import run, escape_for_extendscript as esc, send_command, build_script


def export_sequence(output_path: str, preset_path: str = None, work_area_only: bool = False):
    preset_code = (
        f'var presetPath = "{esc(preset_path)}";'
        if preset_path
        else """var presetPath = "";
        var presetFile = new File("/Applications/Adobe Media Encoder 2025/MediaIO/systempresets/4028/HDTV 1080p 29.97 High Quality.epr");
        if (presetFile.exists) presetPath = presetFile.fsName;"""
    )
    encode_type = "app.encoder.ENCODE_WORKAREA" if work_area_only else "app.encoder.ENCODE_ENTIRE"
    script = build_script(f"""
        var seq = app.project.activeSequence;
        if (!seq) return __error("No active sequence");
        var outputPath = "{esc(output_path)}";
        {preset_code}
        seq.exportAsMediaDirect(outputPath, presetPath, {encode_type});
        return __result({{ exported: true, outputPath: outputPath }});
    """)
    return send_command(script, timeout=120.0)


def export_frame(output_path: str, time_seconds: float = None):
    time_code = f'seq.setPlayerPosition(__secondsToTicks({time_seconds}).toString());' if time_seconds is not None else ""
    return run(f"""
        var seq = app.project.activeSequence;
        if (!seq) return __error("No active sequence");
        {time_code}
        seq.exportFramePNG(seq.getPlayerPosition().ticks, "{esc(output_path)}");
        return __result({{ exported: true, outputPath: "{esc(output_path)}" }});
    """)


def export_fcp_xml(output_path: str):
    return run(f"""
        var seq = app.project.activeSequence;
        if (!seq) return __error("No active sequence");
        seq.exportAsFinalCutProXML("{esc(output_path)}");
        return __result({{ exported: true, outputPath: "{esc(output_path)}", format: "FCP XML" }});
    """)


def export_aaf(output_path: str, sample_rate: int = 48000, bits: int = 16):
    return run(f"""
        var seq = app.project.activeSequence;
        if (!seq) return __error("No active sequence");
        seq.exportAsAAF("{esc(output_path)}", 1, 0, {sample_rate}, {bits});
        return __result({{ exported: true, outputPath: "{esc(output_path)}", format: "AAF" }});
    """)


def add_to_render_queue(output_path: str, preset_path: str = None):
    preset_code = (
        f'var presetPath = "{esc(preset_path)}";'
        if preset_path
        else "var presetPath = encoder.ENCODE_MATCH_SEQUENCE;"
    )
    return run(f"""
        var seq = app.project.activeSequence;
        if (!seq) return __error("No active sequence");
        var encoder = app.encoder;
        if (!encoder) return __error("Adobe Media Encoder not available");
        encoder.launchEncoder();
        var outputPath = "{esc(output_path)}";
        {preset_code}
        encoder.encodeSequence(seq, outputPath, presetPath, 0, 1);
        return __result({{ queued: true, outputPath: outputPath }});
    """)
