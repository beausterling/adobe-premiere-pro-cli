"""
File-based IPC bridge to Adobe Premiere Pro.

Protocol:
1. Write ExtendScript to <temp_dir>/cmd_<id>.jsx
2. CEP plugin inside Premiere picks it up, executes via CSInterface.evalScript()
3. CEP plugin writes result to <temp_dir>/res_<id>.json
4. We poll for the response file and parse it.

Requires the CEP bridge panel from premiere-pro-mcp to be installed and running
inside Premiere Pro (Window > Extensions > MCP Bridge).
"""

import json
import os
import re
import tempfile
import time
from pathlib import Path

TICKS_PER_SECOND = 254016000000

DEFAULT_TEMP_DIR = "/tmp/premiere-mcp-bridge"
DEFAULT_TIMEOUT = 30.0
POLL_INTERVAL = 0.1

_command_counter = 0

# ES3-compatible helpers prepended to every script
HELPERS = r"""
var TICKS_PER_SECOND = 254016000000;

function __ticksToSeconds(ticks) {
  return parseFloat(ticks) / TICKS_PER_SECOND;
}

function __secondsToTicks(seconds) {
  return Math.round(parseFloat(seconds) * TICKS_PER_SECOND);
}

function __ticksToTimecode(ticks, fps) {
  var totalSeconds = __ticksToSeconds(ticks);
  var hours = Math.floor(totalSeconds / 3600);
  var minutes = Math.floor((totalSeconds % 3600) / 60);
  var secs = Math.floor(totalSeconds % 60);
  var frames = Math.floor((totalSeconds % 1) * fps);
  return __pad(hours) + ":" + __pad(minutes) + ":" + __pad(secs) + ":" + __pad(frames);
}

function __pad(n) {
  return n < 10 ? "0" + n : "" + n;
}

function __findSequence(idOrName) {
  var project = app.project;
  for (var i = 0; i < project.sequences.numSequences; i++) {
    var seq = project.sequences[i];
    if (seq.sequenceID === idOrName || seq.name === idOrName) {
      return seq;
    }
  }
  return null;
}

function __findProjectItem(nodeIdOrName, rootItem) {
  if (!rootItem) rootItem = app.project.rootItem;
  for (var i = 0; i < rootItem.children.numItems; i++) {
    var item = rootItem.children[i];
    if (item.nodeId === nodeIdOrName || item.name === nodeIdOrName) {
      return item;
    }
    if (item.type === 2) {
      var found = __findProjectItem(nodeIdOrName, item);
      if (found) return found;
    }
  }
  return null;
}

function __findClip(nodeId) {
  var seq = app.project.activeSequence;
  if (!seq) return null;
  for (var t = 0; t < seq.videoTracks.numTracks; t++) {
    var track = seq.videoTracks[t];
    for (var c = 0; c < track.clips.numItems; c++) {
      var clip = track.clips[c];
      if (clip.nodeId === nodeId) {
        return { clip: clip, trackIndex: t, clipIndex: c, trackType: "video" };
      }
    }
  }
  for (var t = 0; t < seq.audioTracks.numTracks; t++) {
    var track = seq.audioTracks[t];
    for (var c = 0; c < track.clips.numItems; c++) {
      var clip = track.clips[c];
      if (clip.nodeId === nodeId) {
        return { clip: clip, trackIndex: t, clipIndex: c, trackType: "audio" };
      }
    }
  }
  return null;
}

function __getAllClips(seq) {
  if (!seq) seq = app.project.activeSequence;
  if (!seq) return [];
  var clips = [];
  for (var t = 0; t < seq.videoTracks.numTracks; t++) {
    var track = seq.videoTracks[t];
    for (var c = 0; c < track.clips.numItems; c++) {
      var clip = track.clips[c];
      clips.push({
        nodeId: clip.nodeId, name: clip.name, trackIndex: t, trackType: "video",
        inPoint: __ticksToSeconds(clip.inPoint.ticks),
        outPoint: __ticksToSeconds(clip.outPoint.ticks),
        start: __ticksToSeconds(clip.start.ticks),
        end: __ticksToSeconds(clip.end.ticks),
        duration: __ticksToSeconds(clip.duration.ticks),
        mediaType: clip.mediaType
      });
    }
  }
  for (var t = 0; t < seq.audioTracks.numTracks; t++) {
    var track = seq.audioTracks[t];
    for (var c = 0; c < track.clips.numItems; c++) {
      var clip = track.clips[c];
      clips.push({
        nodeId: clip.nodeId, name: clip.name, trackIndex: t, trackType: "audio",
        inPoint: __ticksToSeconds(clip.inPoint.ticks),
        outPoint: __ticksToSeconds(clip.outPoint.ticks),
        start: __ticksToSeconds(clip.start.ticks),
        end: __ticksToSeconds(clip.end.ticks),
        duration: __ticksToSeconds(clip.duration.ticks),
        mediaType: clip.mediaType
      });
    }
  }
  return clips;
}

function __jsonStringify(obj) {
  if (typeof JSON !== "undefined" && JSON.stringify) {
    return JSON.stringify(obj);
  }
  if (obj === null) return "null";
  if (obj === undefined) return "undefined";
  if (typeof obj === "string") return '"' + obj.replace(/\\/g, "\\\\").replace(/"/g, '\\"').replace(/\n/g, "\\n") + '"';
  if (typeof obj === "number" || typeof obj === "boolean") return String(obj);
  if (obj instanceof Array) {
    var arr = [];
    for (var i = 0; i < obj.length; i++) arr.push(__jsonStringify(obj[i]));
    return "[" + arr.join(",") + "]";
  }
  if (typeof obj === "object") {
    var parts = [];
    for (var k in obj) {
      if (obj.hasOwnProperty(k)) parts.push(__jsonStringify(k) + ":" + __jsonStringify(obj[k]));
    }
    return "{" + parts.join(",") + "}";
  }
  return String(obj);
}

function __writeResponse(jsonStr) {
  var f = new File("__RESPONSE_PATH__");
  f.encoding = "UTF-8";
  f.open("w");
  f.write(jsonStr);
  f.close();
}

function __result(data) {
  var s = __jsonStringify({ success: true, data: data });
  __writeResponse(s);
  return s;
}

function __error(msg) {
  var s = __jsonStringify({ success: false, error: String(msg) });
  __writeResponse(s);
  return s;
}
"""


def escape_for_extendscript(value: str) -> str:
    """Escape a string for safe embedding in ExtendScript."""
    return (
        value.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("'", "\\'")
        .replace("\n", "\\n")
        .replace("\r", "\\r")
        .replace("\t", "\\t")
    )


def build_script(code: str) -> str:
    """Wrap user code in an IIFE with helpers prepended.
    Stores result in $.global.__mcp_result for CEP read-back."""
    return f"""{HELPERS}
$.global.__mcp_result = (function() {{
  try {{
    {code}
  }} catch(e) {{
    return __error(e.toString());
  }}
}})();
$.global.__mcp_result;"""


def _validate_script(script: str):
    """Block dangerous patterns."""
    if len(script.encode("utf-8")) > 500 * 1024:
        raise ValueError("Script exceeds 500KB size limit")
    dangerous = [
        r"\beval\s*\(",
        r"\bnew\s+Function\s*\(",
        r"\bSystem\s*\.\s*callSystem\s*\(",
    ]
    for pattern in dangerous:
        if re.search(pattern, script):
            raise ValueError(f"Script contains blocked pattern: {pattern}")


def send_command(script: str, temp_dir: str = None, timeout: float = None) -> dict:
    """
    Send an ExtendScript command to Premiere Pro via the file bridge.

    Returns dict with 'success' (bool), 'data' or 'error'.
    """
    global _command_counter

    temp_dir = temp_dir or os.environ.get("PREMIERE_TEMP_DIR", DEFAULT_TEMP_DIR)
    timeout = timeout or float(os.environ.get("PREMIERE_TIMEOUT_MS", DEFAULT_TIMEOUT * 1000)) / 1000

    os.makedirs(temp_dir, mode=0o700, exist_ok=True)

    _validate_script(script)

    _command_counter += 1
    cmd_id = f"{int(time.time() * 1000)}_{_command_counter}"
    cmd_file = os.path.join(temp_dir, f"cmd_{cmd_id}.jsx")
    res_file = os.path.join(temp_dir, f"res_{cmd_id}.json")

    Path(cmd_file).write_text(script, encoding="utf-8")

    # Poll for response
    start = time.time()
    while time.time() - start < timeout:
        if os.path.exists(res_file):
            try:
                raw = Path(res_file).read_text(encoding="utf-8")
                result = json.loads(raw)
            except (json.JSONDecodeError, OSError) as e:
                result = {"success": False, "error": f"Failed to parse response: {e}"}
            # Cleanup
            for f in (cmd_file, res_file):
                try:
                    os.unlink(f)
                except OSError:
                    pass
            return result
        time.sleep(POLL_INTERVAL)

    # Timeout — clean up command file
    try:
        os.unlink(cmd_file)
    except OSError:
        pass

    return {
        "success": False,
        "error": f"Command timed out after {timeout}s. Is the CEP bridge running in Premiere Pro?",
    }


def cleanup_temp_dir(temp_dir: str = None):
    """Remove stale command/response files."""
    temp_dir = temp_dir or os.environ.get("PREMIERE_TEMP_DIR", DEFAULT_TEMP_DIR)
    if not os.path.isdir(temp_dir):
        return
    for f in os.listdir(temp_dir):
        if f.startswith("cmd_") or f.startswith("res_"):
            try:
                os.unlink(os.path.join(temp_dir, f))
            except OSError:
                pass


def run(code: str, **kwargs) -> dict:
    """Convenience: build + send a script."""
    return send_command(build_script(code), **kwargs)
