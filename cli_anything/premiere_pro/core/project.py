"""Project-level commands: info, save, open, import, bins."""

from ..utils.premiere_backend import run, escape_for_extendscript as esc


def get_project_info():
    return run("""
        var project = app.project;
        if (!project) return __error("No project is open");
        var info = {
            name: project.name,
            path: project.path,
            numSequences: project.sequences.numSequences,
            numItems: project.rootItem.children.numItems,
            activeSequence: null
        };
        var activeSeq = project.activeSequence;
        if (activeSeq) {
            info.activeSequence = {
                name: activeSeq.name,
                id: activeSeq.sequenceID,
                videoTracks: activeSeq.videoTracks.numTracks,
                audioTracks: activeSeq.audioTracks.numTracks
            };
        }
        return __result(info);
    """)


def save_project():
    return run("""
        var project = app.project;
        if (!project) return __error("No project is open");
        project.save();
        return __result({ saved: true, name: project.name, path: project.path });
    """)


def save_project_as(path: str):
    return run(f"""
        var project = app.project;
        if (!project) return __error("No project is open");
        project.saveAs("{esc(path)}");
        return __result({{ saved: true, path: "{esc(path)}" }});
    """)


def open_project(path: str):
    return run(f"""
        app.openDocument("{esc(path)}");
        var project = app.project;
        return __result({{ opened: true, name: project.name, path: project.path }});
    """)


def create_project(path: str):
    return run(f"""
        app.newProject("{esc(path)}");
        var project = app.project;
        if (!project) return __error("Failed to create project");
        return __result({{ created: true, name: project.name, path: project.path }});
    """)


def close_project(save_first: bool = True):
    save = "1" if save_first else "0"
    return run(f"""
        var project = app.project;
        if (!project) return __error("No project is open");
        var name = project.name;
        project.closeDocument({save}, 0);
        return __result({{ closed: true, name: name, saved: {"true" if save_first else "false"} }});
    """)


def list_project_items(bin_path: str = None):
    bin_arg = f'"{esc(bin_path)}"' if bin_path else "null"
    return run(f"""
        var rootItem = app.project.rootItem;
        var targetItem = rootItem;
        var binPath = {bin_arg};
        if (binPath) {{
            var parts = binPath.split("/");
            for (var p = 0; p < parts.length; p++) {{
                var found = false;
                for (var i = 0; i < targetItem.children.numItems; i++) {{
                    if (targetItem.children[i].name === parts[p] && targetItem.children[i].type === 2) {{
                        targetItem = targetItem.children[i];
                        found = true;
                        break;
                    }}
                }}
                if (!found) return __error("Bin not found: " + binPath);
            }}
        }}
        var items = [];
        for (var i = 0; i < targetItem.children.numItems; i++) {{
            var item = targetItem.children[i];
            var entry = {{
                nodeId: item.nodeId,
                name: item.name,
                type: item.type === 1 ? "clip" : item.type === 2 ? "bin" : item.type === 3 ? "sequence" : "unknown",
                mediaPath: ""
            }};
            try {{ if (item.getMediaPath) entry.mediaPath = item.getMediaPath(); }} catch(e) {{}}
            items.push(entry);
        }}
        return __result(items);
    """)


def import_media(file_paths: list, target_bin: str = None, suppress_ui: bool = True):
    paths_str = ", ".join(f'"{esc(p)}"' for p in file_paths)
    suppress = "true" if suppress_ui else "false"
    bin_lookup = (
        f'var targetBin = __findProjectItem("{esc(target_bin)}"); if (!targetBin) return __error("Bin not found");'
        if target_bin
        else "var targetBin = app.project.rootItem;"
    )
    return run(f"""
        {bin_lookup}
        var filePaths = [{paths_str}];
        var importSuccess = app.project.importFiles(filePaths, {suppress}, targetBin, false);
        if (!importSuccess) return __error("Import failed");
        return __result({{ imported: filePaths.length, files: filePaths }});
    """)


def import_folder(folder_path: str):
    return run(f"""
        var folder = new Folder("{esc(folder_path)}");
        if (!folder.exists) return __error("Folder not found");
        var files = folder.getFiles();
        var filePaths = [];
        for (var i = 0; i < files.length; i++) {{
            if (files[i] instanceof File) filePaths.push(files[i].fsName);
        }}
        if (filePaths.length === 0) return __error("No files found in folder");
        var importSuccess = app.project.importFiles(filePaths, true, app.project.rootItem, false);
        if (!importSuccess) return __error("Import failed");
        return __result({{ imported: filePaths.length, folder: "{esc(folder_path)}" }});
    """)


def create_bin(name: str, parent_bin: str = None):
    parent_lookup = (
        f'var parent = __findProjectItem("{esc(parent_bin)}"); if (!parent) return __error("Parent bin not found");'
        if parent_bin
        else "var parent = app.project.rootItem;"
    )
    return run(f"""
        {parent_lookup}
        var newBin = parent.createBin("{esc(name)}");
        return __result({{ created: true, name: "{esc(name)}", nodeId: newBin.nodeId }});
    """)


def undo(count: int = 1):
    return run(f"""
        for (var i = 0; i < {count}; i++) {{ app.project.undo(); }}
        return __result({{ undone: {count} }});
    """)
