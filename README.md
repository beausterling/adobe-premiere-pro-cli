# Adobe Premiere Pro CLI for macOS

Control Adobe Premiere Pro from the terminal. Edit timelines, apply effects, export — all from the command line.

```bash
ppro proj info          # What project is open?
ppro tl info            # What's on the timeline?
ppro tl split 15.0      # Razor cut at 15 seconds
ppro fx color <clip> --exposure 0.5 --contrast 10
ppro out render ~/Desktop/export.mp4
```

Built on the [premiere-pro-mcp](https://github.com/leancoderkavy/premiere-pro-mcp) CEP bridge (MIT license). This project repackages it as a standalone Python CLI — no MCP server, no Node.js required.

## Requirements

- **macOS** (CEP extensions are macOS/Windows; this installer is macOS-only)
- **Adobe Premiere Pro** 2020–2025+
- **Python 3.9+**

## Install

```bash
git clone https://github.com/beausterling/adobe-premiere-pro-cli.git
cd adobe-premiere-pro-cli
./install.sh
```

The installer:
1. Copies the CEP bridge panel into Premiere's extensions folder
2. Enables unsigned CEP extensions (required for custom panels)
3. Installs the `ppro` CLI tool via pip

Then restart Premiere Pro and open **Window > Extensions > MCP Bridge > Start Bridge**.

## How It Works

```
Terminal (ppro)
    │
    ├── Writes cmd_<id>.jsx  →  /tmp/premiere-mcp-bridge/
    │
    │   CEP Bridge Panel (inside Premiere Pro)
    │   ├── Polls the folder every 200ms
    │   ├── Executes .jsx via ExtendScript engine
    │   └── Writes res_<id>.json back
    │
    └── Reads res_<id>.json  ←  parses result
```

Zero CPU when idle. No server process. Just files.

## Commands

### Interactive REPL

```bash
ppro                    # Drop into REPL
ppro> info              # Project info
ppro> timeline          # Active sequence
ppro> play              # Start playback
ppro> jsx app.version   # Raw ExtendScript
ppro> quit
```

### Project (`ppro proj`)

```bash
ppro proj info                        # Project name, path, sequences
ppro proj save                        # Save
ppro proj open /path/to/project.prproj
ppro proj items                       # List project panel items
ppro proj items --bin "Footage/Raw"   # List items in a specific bin
ppro proj import file1.mp4 file2.mov  # Import media files
ppro proj import-folder ~/footage/    # Import entire folder
ppro proj create-bin "Rough Cuts"     # Create a bin
ppro proj undo --count 3              # Undo
```

### Timeline (`ppro tl`)

```bash
ppro tl info                          # Active sequence with all clips
ppro tl sequences                     # List all sequences
ppro tl activate "My Sequence"        # Switch active sequence
ppro tl add "clip_name" --track 0 --at 5.0  # Insert clip
ppro tl remove <node_id> --ripple     # Ripple delete
ppro tl move <node_id> 10.5           # Move clip to 10.5s
ppro tl trim <node_id> --in 1.0 --out 30.0  # Trim in/out points
ppro tl split 15.0 --track 0          # Razor at 15 seconds
ppro tl speed <node_id> 200           # 2x speed
ppro tl speed <node_id> 100 --reverse # Reverse playback
ppro tl clip <node_id>                # Detailed clip properties
ppro tl create-sequence "Edit v2"     # New sequence
ppro tl reframe 1080 1920             # Auto-reframe for 9:16
```

### Effects (`ppro fx`)

```bash
ppro fx list                          # All available video effects
ppro fx list-audio                    # All available audio effects
ppro fx apply <node_id> "Gaussian Blur"
ppro fx apply-audio <node_id> "DeNoise"
ppro fx remove <node_id> "Gaussian Blur"
ppro fx color <node_id> --exposure 0.5 --contrast 10 --saturation 120
ppro fx stabilize <node_id> --smoothness 75  # Warp Stabilizer
```

### Export (`ppro out`)

```bash
ppro out render ~/Desktop/export.mp4          # Render active sequence
ppro out render ~/export.mp4 --preset /path/to/preset.epr
ppro out render ~/export.mp4 --work-area      # Work area only
ppro out frame ~/Desktop/thumb.png --at 5.0   # Single frame
ppro out xml ~/Desktop/timeline.xml           # FCP XML export
ppro out aaf ~/Desktop/audio.aaf              # AAF for Pro Tools
ppro out queue ~/Desktop/export.mp4           # Add to AME queue
```

### Audio (`ppro snd`)

```bash
ppro snd level <node_id> -3.0         # Set audio level (-3dB)
ppro snd mute 0                       # Mute audio track 0
ppro snd unmute 0                     # Unmute
ppro snd marker 5.0 --name "Note" --color 1  # Add marker (1=Red)
ppro snd markers                      # List all markers
ppro snd play                         # Start playback
ppro snd stop                         # Stop playback
```

### Utility

```bash
ppro ping                             # Test bridge connection
ppro cleanup                          # Remove stale bridge files
ppro jsx "return __result(app.version)"  # Run raw ExtendScript
```

### JSON Output

Add `--json` before any command for machine-readable output:

```bash
ppro --json proj info
ppro --json tl info | jq '.data.videoTracks[0].clips'
```

## Configuration

| Environment Variable | Default | Purpose |
|---|---|---|
| `PREMIERE_TEMP_DIR` | `/tmp/premiere-mcp-bridge` | IPC directory (must match CEP panel) |
| `PREMIERE_TIMEOUT_MS` | `30000` | Command timeout in milliseconds |

## Troubleshooting

**`ppro ping` times out**
- Is Premiere Pro running?
- Is the bridge panel open? (Window > Extensions > MCP Bridge)
- Did you click "Start Bridge" in the panel?
- Does the temp directory in the panel match `/tmp/premiere-mcp-bridge`?

**Bridge panel doesn't appear in Extensions menu**
- Restart Premiere Pro completely (not just close/reopen project)
- Verify CEP debug mode: `defaults read com.adobe.CSXS.12 PlayerDebugMode` should return `1`
- Check the panel is installed: `ls ~/Library/Application\ Support/Adobe/CEP/extensions/PremiereCLIBridge/`

**Commands work but return unexpected results**
- QE DOM tools (split, effects, speed) require an active sequence with clips
- Clip node IDs change when clips are reordered — re-query with `ppro tl info`
- Some operations need a moment to complete; increase timeout with `PREMIERE_TIMEOUT_MS=60000`

## Uninstall

```bash
./uninstall.sh
```

## Credits

- CEP bridge based on [premiere-pro-mcp](https://github.com/leancoderkavy/premiere-pro-mcp) by [leancoderkavy](https://github.com/leancoderkavy) (MIT License)
- ExtendScript API reference: [ppro-scripting.docsforadobe.dev](https://ppro-scripting.docsforadobe.dev/)

## License

MIT
