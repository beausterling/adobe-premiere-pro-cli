"""
cli-anything-premiere-pro — CLI harness for Adobe Premiere Pro.

Communicates with Premiere Pro via file-based IPC through a CEP bridge panel.
Requires the MCP Bridge CEP plugin to be installed and running in Premiere.

Usage:
    cli-anything-premiere-pro                  # REPL mode
    cli-anything-premiere-pro project info     # One-shot command
    cli-anything-premiere-pro --json timeline  # Machine-readable output
"""

import json
import sys

import click

from .core import project, timeline, effects, export, audio
from .utils.premiere_backend import cleanup_temp_dir, run

# ── Helpers ──────────────────────────────────────────────────────────────────

_json_mode = False


def _output(result: dict):
    """Format and print a bridge result."""
    if _json_mode:
        click.echo(json.dumps(result, indent=2))
    elif result.get("success"):
        data = result.get("data", result)
        if isinstance(data, list):
            for item in data:
                if isinstance(item, dict):
                    line = " | ".join(f"{k}: {v}" for k, v in item.items())
                    click.echo(line)
                else:
                    click.echo(item)
        elif isinstance(data, dict):
            for k, v in data.items():
                if isinstance(v, list):
                    click.echo(f"{k}:")
                    for sub in v:
                        if isinstance(sub, dict):
                            click.echo(f"  {' | '.join(f'{sk}: {sv}' for sk, sv in sub.items())}")
                        else:
                            click.echo(f"  {sub}")
                else:
                    click.echo(f"{k}: {v}")
        else:
            click.echo(data)
    else:
        click.secho(f"Error: {result.get('error', 'Unknown error')}", fg="red", err=True)
        sys.exit(1)


# ── Root Group ───────────────────────────────────────────────────────────────

@click.group(invoke_without_command=True)
@click.option("--json", "json_output", is_flag=True, help="Machine-readable JSON output")
@click.pass_context
def cli(ctx, json_output):
    """Adobe Premiere Pro CLI — control Premiere from the terminal."""
    global _json_mode
    _json_mode = json_output
    if ctx.invoked_subcommand is None:
        _repl()


# ── REPL ─────────────────────────────────────────────────────────────────────

def _repl():
    """Interactive REPL mode."""
    click.echo("Premiere Pro CLI — type 'help' for commands, 'quit' to exit")
    click.echo("Requires MCP Bridge running in Premiere (Window > Extensions > MCP Bridge)")
    click.echo()

    commands = {
        "info": ("Show project info", lambda: _output(project.get_project_info())),
        "save": ("Save project", lambda: _output(project.save_project())),
        "items": ("List project items", lambda: _output(project.list_project_items())),
        "sequences": ("List sequences", lambda: _output(timeline.list_sequences())),
        "timeline": ("Show active sequence", lambda: _output(timeline.get_active_sequence())),
        "markers": ("List markers", lambda: _output(audio.list_markers())),
        "effects": ("List available effects", lambda: _output(effects.list_effects())),
        "play": ("Start playback", lambda: _output(audio.play())),
        "stop": ("Stop playback", lambda: _output(audio.stop())),
        "undo": ("Undo last action", lambda: _output(project.undo())),
        "cleanup": ("Clean stale bridge files", lambda: (cleanup_temp_dir(), click.echo("Done"))),
        "ping": ("Test bridge connection", lambda: _output(run('return __result({ pong: true, version: app.version });'))),
    }

    while True:
        try:
            line = input("ppro> ").strip()
        except (EOFError, KeyboardInterrupt):
            click.echo()
            break

        if not line:
            continue
        if line in ("quit", "exit", "q"):
            break
        if line == "help":
            for cmd, (desc, _) in commands.items():
                click.echo(f"  {cmd:15s} {desc}")
            click.echo(f"  {'jsx <code>':15s} Run raw ExtendScript")
            click.echo(f"  {'quit':15s} Exit REPL")
            continue
        if line.startswith("jsx "):
            code = line[4:]
            _output(run(code))
            continue

        if line in commands:
            commands[line][1]()
        else:
            click.secho(f"Unknown command: {line}. Type 'help' for commands.", fg="yellow")


# ── Project Commands ─────────────────────────────────────────────────────────

@cli.group()
def proj():
    """Project management: info, save, open, import."""
    pass

@proj.command("info")
def proj_info():
    """Show current project info."""
    _output(project.get_project_info())

@proj.command("save")
def proj_save():
    """Save the current project."""
    _output(project.save_project())

@proj.command("save-as")
@click.argument("path")
def proj_save_as(path):
    """Save project to a new path."""
    _output(project.save_project_as(path))

@proj.command("open")
@click.argument("path")
def proj_open(path):
    """Open a .prproj file."""
    _output(project.open_project(path))

@proj.command("create")
@click.argument("path")
def proj_create(path):
    """Create a new project."""
    _output(project.create_project(path))

@proj.command("close")
@click.option("--no-save", is_flag=True, help="Close without saving")
def proj_close(no_save):
    """Close the current project."""
    _output(project.close_project(save_first=not no_save))

@proj.command("items")
@click.option("--bin", "bin_path", default=None, help="Bin path to list (e.g. 'Footage/Raw')")
def proj_items(bin_path):
    """List project panel items."""
    _output(project.list_project_items(bin_path))

@proj.command("import")
@click.argument("paths", nargs=-1, required=True)
@click.option("--bin", "target_bin", default=None, help="Target bin for import")
def proj_import(paths, target_bin):
    """Import media files into the project."""
    _output(project.import_media(list(paths), target_bin))

@proj.command("import-folder")
@click.argument("folder")
def proj_import_folder(folder):
    """Import all files from a folder."""
    _output(project.import_folder(folder))

@proj.command("create-bin")
@click.argument("name")
@click.option("--parent", default=None, help="Parent bin name")
def proj_create_bin(name, parent):
    """Create a new bin (folder)."""
    _output(project.create_bin(name, parent))

@proj.command("undo")
@click.option("--count", default=1, help="Number of undos")
def proj_undo(count):
    """Undo last action(s)."""
    _output(project.undo(count))


# ── Timeline Commands ────────────────────────────────────────────────────────

@cli.group()
def tl():
    """Timeline editing: sequences, clips, splits."""
    pass

@tl.command("info")
def tl_info():
    """Show active sequence details."""
    _output(timeline.get_active_sequence())

@tl.command("sequences")
def tl_sequences():
    """List all sequences."""
    _output(timeline.list_sequences())

@tl.command("activate")
@click.argument("name")
def tl_activate(name):
    """Set active sequence by name/ID."""
    _output(timeline.set_active_sequence(name))

@tl.command("add")
@click.argument("item_id")
@click.option("--track", default=0, help="Video track index (0-based)")
@click.option("--at", "start_seconds", default=0.0, help="Start time in seconds")
def tl_add(item_id, track, start_seconds):
    """Add a clip to the timeline."""
    _output(timeline.add_to_timeline(item_id, track, start_seconds))

@tl.command("remove")
@click.argument("node_id")
@click.option("--ripple", is_flag=True, help="Ripple delete (close gap)")
def tl_remove(node_id, ripple):
    """Remove a clip from the timeline."""
    _output(timeline.remove_from_timeline(node_id, ripple))

@tl.command("move")
@click.argument("node_id")
@click.argument("new_start", type=float)
def tl_move(node_id, new_start):
    """Move a clip to a new position (seconds)."""
    _output(timeline.move_clip(node_id, new_start))

@tl.command("trim")
@click.argument("node_id")
@click.option("--in", "in_point", type=float, default=None, help="New in-point (seconds)")
@click.option("--out", "out_point", type=float, default=None, help="New out-point (seconds)")
def tl_trim(node_id, in_point, out_point):
    """Trim a clip's in/out points."""
    _output(timeline.trim_clip(node_id, in_point, out_point))

@tl.command("split")
@click.argument("time", type=float)
@click.option("--track", default=0, help="Track index")
@click.option("--type", "track_type", default="video", type=click.Choice(["video", "audio"]))
def tl_split(time, track, track_type):
    """Split (razor) at a time position."""
    _output(timeline.split_clip(time, track, track_type))

@tl.command("speed")
@click.argument("node_id")
@click.argument("percent", type=float)
@click.option("--reverse", is_flag=True)
def tl_speed(node_id, percent, reverse):
    """Change clip playback speed (100 = normal)."""
    _output(timeline.speed_change(node_id, percent, reverse))

@tl.command("clip")
@click.argument("node_id")
def tl_clip(node_id):
    """Get detailed clip properties."""
    _output(timeline.get_clip_properties(node_id))

@tl.command("create-sequence")
@click.argument("name")
@click.option("--preset", default=None, help="Path to .sqpreset file")
def tl_create_seq(name, preset):
    """Create a new sequence."""
    _output(timeline.create_sequence(name, preset))

@tl.command("reframe")
@click.argument("width", type=int)
@click.argument("height", type=int)
def tl_reframe(width, height):
    """Auto-reframe sequence for a new aspect ratio."""
    _output(timeline.auto_reframe(width, height))


# ── Effects Commands ─────────────────────────────────────────────────────────

@cli.group()
def fx():
    """Effects, color correction, stabilization."""
    pass

@fx.command("apply")
@click.argument("node_id")
@click.argument("effect_name")
def fx_apply(node_id, effect_name):
    """Apply a video effect to a clip."""
    _output(effects.apply_effect(node_id, effect_name))

@fx.command("apply-audio")
@click.argument("node_id")
@click.argument("effect_name")
def fx_apply_audio(node_id, effect_name):
    """Apply an audio effect to a clip."""
    _output(effects.apply_audio_effect(node_id, effect_name))

@fx.command("remove")
@click.argument("node_id")
@click.argument("effect_name")
def fx_remove(node_id, effect_name):
    """Remove an effect from a clip."""
    _output(effects.remove_effect(node_id, effect_name))

@fx.command("list")
def fx_list():
    """List all available video effects."""
    _output(effects.list_effects())

@fx.command("list-audio")
def fx_list_audio():
    """List all available audio effects."""
    _output(effects.list_audio_effects())

@fx.command("color")
@click.argument("node_id")
@click.option("--exposure", type=float)
@click.option("--contrast", type=float)
@click.option("--highlights", type=float)
@click.option("--shadows", type=float)
@click.option("--saturation", type=float)
@click.option("--temperature", type=float)
def fx_color(node_id, **kwargs):
    """Apply Lumetri color correction."""
    opts = {k: v for k, v in kwargs.items() if v is not None}
    _output(effects.color_correct(node_id, **opts))

@fx.command("stabilize")
@click.argument("node_id")
@click.option("--smoothness", type=float, default=None, help="Smoothness (0-100)")
def fx_stabilize(node_id, smoothness):
    """Apply Warp Stabilizer to a clip."""
    _output(effects.stabilize(node_id, smoothness))


# ── Export Commands ──────────────────────────────────────────────────────────

@cli.group()
def out():
    """Export and render."""
    pass

@out.command("render")
@click.argument("output_path")
@click.option("--preset", default=None, help="AME preset path (.epr)")
@click.option("--work-area", is_flag=True, help="Export work area only")
def out_render(output_path, preset, work_area):
    """Export/render the active sequence."""
    _output(export.export_sequence(output_path, preset, work_area))

@out.command("frame")
@click.argument("output_path")
@click.option("--at", "time_seconds", type=float, default=None, help="Time in seconds")
def out_frame(output_path, time_seconds):
    """Export a single frame as PNG."""
    _output(export.export_frame(output_path, time_seconds))

@out.command("xml")
@click.argument("output_path")
def out_xml(output_path):
    """Export as FCP XML."""
    _output(export.export_fcp_xml(output_path))

@out.command("aaf")
@click.argument("output_path")
def out_aaf(output_path):
    """Export as AAF (for Pro Tools)."""
    _output(export.export_aaf(output_path))

@out.command("queue")
@click.argument("output_path")
@click.option("--preset", default=None)
def out_queue(output_path, preset):
    """Add to AME render queue."""
    _output(export.add_to_render_queue(output_path, preset))


# ── Audio Commands ───────────────────────────────────────────────────────────

@cli.group()
def snd():
    """Audio: levels, mute, markers, playback."""
    pass

@snd.command("level")
@click.argument("node_id")
@click.argument("db", type=float)
def snd_level(node_id, db):
    """Set audio level in dB (0 = unity)."""
    _output(audio.adjust_levels(node_id, db))

@snd.command("mute")
@click.argument("track_index", type=int)
def snd_mute(track_index):
    """Mute an audio track."""
    _output(audio.mute_track(track_index, True))

@snd.command("unmute")
@click.argument("track_index", type=int)
def snd_unmute(track_index):
    """Unmute an audio track."""
    _output(audio.mute_track(track_index, False))

@snd.command("marker")
@click.argument("time", type=float)
@click.option("--name", default=None)
@click.option("--comment", default=None)
@click.option("--color", type=int, default=None, help="0=Green 1=Red 2=Purple 3=Orange 4=Yellow 5=White 6=Blue 7=Cyan")
def snd_marker(time, name, comment, color):
    """Add a marker at a time position."""
    _output(audio.add_marker(time, name, comment, color))

@snd.command("markers")
def snd_markers():
    """List all sequence markers."""
    _output(audio.list_markers())

@snd.command("play")
def snd_play():
    """Start timeline playback."""
    _output(audio.play())

@snd.command("stop")
def snd_stop():
    """Stop timeline playback."""
    _output(audio.stop())


# ── Utility Commands ─────────────────────────────────────────────────────────

@cli.command()
def ping():
    """Test the bridge connection to Premiere Pro."""
    _output(run('return __result({ pong: true, version: app.version });'))

@cli.command()
def cleanup():
    """Remove stale bridge files from temp dir."""
    cleanup_temp_dir()
    click.echo("Cleaned up stale bridge files.")

@cli.command()
@click.argument("code")
def jsx(code):
    """Run raw ExtendScript code in Premiere Pro."""
    _output(run(code))


if __name__ == "__main__":
    cli()
