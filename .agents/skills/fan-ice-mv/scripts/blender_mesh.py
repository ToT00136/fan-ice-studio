#!/usr/bin/env python3
"""Export an evaluated Blender scene to the Stay voxel actor mesh format."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import random
import re
import sys
import traceback
from collections import Counter
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector


SCHEMA_PARTS = {0, 1, 3, 4, 5, 6, 7, 8, 9, 11, 12, 13}
PART_NAMES = {
    "vest": 0, "body": 0, "torso": 0,
    "head": 1, "face": 1,
    "ear.r": 3, "earright": 3, "rightear": 3,
    "ear.l": 4, "earleft": 4, "leftear": 4,
    "sleeve.r": 5, "sleeve_r": 5, "rightsleeve": 5,
    "sleeve.l": 6, "sleeve_l": 6, "leftsleeve": 6,
    "gaze": 7, "eye": 7, "eyes": 7, "eyelid": 7,
    "hair": 8, "hairback": 8, "hair.back": 8,
    "tail": 9, "skirt": 13,
    "leg.r": 11, "leg_r": 11, "rightleg": 11,
    "leg.l": 12, "leg_l": 12, "leftleg": 12,
}
PART_LABELS = {
    0: "torso", 1: "head", 3: "right ear", 4: "left ear",
    5: "right sleeve and glove", 6: "left sleeve and glove",
    7: "blink parts", 8: "hair", 9: "tail",
    11: "right leg", 12: "left leg", 13: "skirt",
}
HEX_MATERIAL = re.compile(r"^#?([0-9a-fA-F]{6})([!*]?)$")


def log(message):
    print("[blender_mesh] " + str(message), flush=True)


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(
        description="Export evaluated visible mesh geometry as 15-float voxel-MV triangles."
    )
    parser.add_argument("--out", required=True, type=Path,
                        help="Destination folder for the .bin, JSON report, and optional views.")
    parser.add_argument("--views", action="store_true",
                        help="Also render neutral studio front, side, and back PNG views.")
    parser.add_argument("--view-style", choices=("neutral", "dark"), default="neutral",
                        help="Studio background and key-light preset used with --views.")
    parser.add_argument("--unknown-part", choices=("error", "skip"), default="error",
                        help="Unknown or missing part IDs fail by default. 'skip' exports known parts with a report.")
    return parser.parse_args(argv)


def _normalise_part(value):
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, np.integer)):
        return int(value)
    if isinstance(value, float) and value.is_integer():
        return int(value)
    token = str(value).strip()
    if re.fullmatch(r"[+-]?d+(?:.0+)?", token):
        return int(float(token))
    token = token.lower().replace(" ", "")
    if token in PART_NAMES:
        return PART_NAMES[token]
    # Common Blender suffixes such as Head.001 and Sleeve.R.02.
    for suffix in (r".d+$", r"[_-]d+$"):
        token = re.sub(suffix, "", token)
        if token in PART_NAMES:
            return PART_NAMES[token]
    return None


def _resolve_part(original):
    """Read an explicit mesh/parent part property before a safe name alias."""
    current = original
    chain = []
    while current is not None:
        chain.append(current.name)
        for key in ("part", "part_id", "mv_part"):
            if key in current:
                raw = current[key]
                value = _normalise_part(raw)
                if value in SCHEMA_PARTS:
                    return value, {
                        "source": key, "property_value": raw, "inherited_from": current.name,
                        "parent_chain": chain,
                    }
                return None, {
                    "source": key, "property_value": raw, "inherited_from": current.name,
                    "parent_chain": chain,
                }
        named_group = _normalise_part(current.name)
        if named_group in SCHEMA_PARTS:
            return named_group, {
                "source": "canonical object/group name",
                "property_value": current.name,
                "inherited_from": current.name,
                "parent_chain": chain,
            }
        current = current.parent
    # Named existing rig collections use canonical names such as Head, Ear.R,
    # Sleeve.L, Hair back, Tail, Leg.R, Leg.L, and Skirt.
    value = _normalise_part(original.name)
    if value in SCHEMA_PARTS:
        return value, {"source": "canonical object name", "property_value": original.name,
                       "inherited_from": original.name, "parent_chain": chain}
    return None, {"source": None, "property_value": None, "inherited_from": None,
                  "parent_chain": chain}


def _srgb(c):
    c = min(1.0, max(0.0, float(c)))
    return 12.92 * c if c <= 0.0031308 else 1.055 * (c ** (1.0 / 2.4)) - 0.055


def _linear_rgba_to_hex(color):
    rgb = [int(round(min(1.0, max(0.0, _srgb(color[i]))) * 255)) for i in range(3)]
    return "".join("%02x" % x for x in rgb)


def _get_input(node, *names):
    for name in names:
        socket = node.inputs.get(name)
        if socket is not None:
            return socket
    return None


def _material_payload(material, cache, warnings):
    if material is None:
        return ("d0d0d0", 0.0, "missing material")
    key = material.as_pointer()
    if key in cache:
        return cache[key]

    name = material.name.strip()
    match = HEX_MATERIAL.fullmatch(name)
    if match:
        color_hex = match.group(1).lower()
        tag = match.group(2)
    else:
        tag = ""
        base = tuple(material.diffuse_color[:3])
        node = None
        if material.use_nodes and material.node_tree:
            node = next((n for n in material.node_tree.nodes
                         if n.type == "BSDF_PRINCIPLED"), None)
        if node:
            socket = _get_input(node, "Base Color")
            if socket is not None:
                base = tuple(socket.default_value[:3])
        color_hex = _linear_rgba_to_hex(base)
        warnings.add("Some materials use shader base colours because their material names are not six-digit sRGB hex.")

    em = 0.0
    if tag == "!":
        # Preserve the convention used by existing actor-building scripts.
        green = int(color_hex[2:4], 16) / 255.0
        em = 1.78 if green > 0.7 else 0.36
    elif material.use_nodes and material.node_tree:
        node = next((n for n in material.node_tree.nodes
                     if n.type == "BSDF_PRINCIPLED"), None)
        if node:
            strength = _get_input(node, "Emission Strength")
            emission = _get_input(node, "Emission Color", "Emission")
            if strength is not None and emission is not None:
                level = max(float(v) for v in emission.default_value[:3])
                em = max(0.0, min(8.0, float(strength.default_value) * level))

    result = (color_hex, em, material.name)
    cache[key] = result
    return result


def _color_from_material(mesh, material_index, cache, warnings):
    if 0 <= material_index < len(mesh.materials):
        return _material_payload(mesh.materials[material_index], cache, warnings)
    warnings.add("At least one face has no assigned Blender material; exported with neutral grey.")
    return "d0d0d0", 0.0, "unassigned"


def _components(mesh, matrix_world):
    """Return the transformed centroid for each edge-connected mesh island."""
    count = len(mesh.vertices)
    if not count:
        return np.empty((0, 3), dtype=np.float64), np.empty(0, dtype=np.int32)
    parents = list(range(count))
    sizes = [1] * count

    def find(i):
        while parents[i] != i:
            parents[i] = parents[parents[i]]
            i = parents[i]
        return i

    def union(a, b):
        a = find(a)
        b = find(b)
        if a == b:
            return
        if sizes[a] < sizes[b]:
            a, b = b, a
        parents[b] = a
        sizes[a] += sizes[b]

    for edge in mesh.edges:
        union(int(edge.vertices[0]), int(edge.vertices[1]))

    roots = np.fromiter((find(i) for i in range(count)), dtype=np.int32, count=count)
    coords = np.empty((count, 3), dtype=np.float64)
    mesh.vertices.foreach_get("co", coords.ravel())
    M = np.asarray(matrix_world, dtype=np.float64)
    coords = coords @ M[:3, :3].T + M[:3, 3]

    unique, inverse = np.unique(roots, return_inverse=True)
    sums = np.zeros((len(unique), 3), dtype=np.float64)
    nums = np.bincount(inverse)
    np.add.at(sums, inverse, coords)
    centers = sums / nums[:, None]
    centroid_by_root = centers[inverse]
    return centroid_by_root, roots


def _normal_matrix(matrix_world):
    linear = matrix_world.to_3x3()
    try:
        normal = linear.inverted().transposed()
    except ValueError:
        raise RuntimeError("A visible mesh has a singular transform and cannot yield valid normals.")
    parity = -1.0 if linear.determinant() < 0.0 else 1.0
    return normal, parity


def _instance_records(scene, depsgraph):
    """Yield every evaluated visible mesh, including collection instances once."""
    seen = set()
    for instance in depsgraph.object_instances:
        obj_eval = instance.object
        if obj_eval is None or obj_eval.type != "MESH":
            continue
        original = obj_eval.original
        if original.hide_render:
            continue
        if hasattr(original, "visible_get"):
            try:
                if not original.visible_get(view_layer=scene.view_layers[0]):
                    continue
            except TypeError:
                if not original.visible_get():
                    continue
        matrix = instance.matrix_world.copy()
        fingerprint = (
            original.as_pointer(),
            tuple(round(float(v), 7) for row in matrix for v in row),
        )
        if fingerprint in seen:
            continue
        seen.add(fingerprint)
        yield obj_eval, original, matrix, bool(instance.is_instance)


def _stable_seed(name, group, component, matrix):
    data = [name, str(group), str(int(component))]
    data.extend("%.6f" % float(v) for row in matrix for v in row)
    return int.from_bytes(hashlib.sha256("|".join(data).encode("utf8")).digest()[:4], "little")


def export_meshes(out_dir, unknown_policy):
    scene = bpy.context.scene
    depsgraph = bpy.context.evaluated_depsgraph_get()
    out_rows = []
    part_counts = Counter()
    object_records = []
    skipped_unknown = []
    warnings = set()
    material_cache = {}
    world_positions = []
    bad_triangles = 0
    tiny_objects = []
    armature_objects = [obj.name for obj in scene.objects if obj.type == "ARMATURE"]

    for obj_eval, original, matrix, is_instance in _instance_records(scene, depsgraph):
        part, part_resolution = _resolve_part(original)
        instance_name = original.name
        if is_instance:
            instance_name += " @ instance"
        if part not in SCHEMA_PARTS:
            item = {
                "object": original.name,
                "instance": is_instance,
                "part_property": part_resolution,
                "reason": ("missing part ID" if part_resolution["property_value"] is None else
                           "invalid part ID %r is outside the actor schema" %
                           part_resolution["property_value"]),
            }
            skipped_unknown.append(item)
            if unknown_policy == "error":
                continue
            log("SKIP %s (%s); supported part IDs are %s." %
                (instance_name, item["reason"], sorted(SCHEMA_PARTS)))
            continue

        try:
            mesh = obj_eval.to_mesh(preserve_all_data_layers=True, depsgraph=depsgraph)
        except TypeError:
            mesh = obj_eval.to_mesh()
        if mesh is None or len(mesh.vertices) == 0:
            if mesh is not None:
                obj_eval.to_mesh_clear()
            warnings.add("An empty mesh object was skipped.")
            continue

        object_row = {
            "object": original.name,
            "instance": is_instance,
            "part": part,
            "part_label": PART_LABELS.get(part, "unknown"),
            "part_property": part_resolution,
            "vertices": 0,
            "triangles": 0,
            "materials": Counter(),
            "armature_deformed": bool(original.find_armature()),
        }
        if object_row["armature_deformed"]:
            warnings.add(
                "Armature deformation is evaluated into the exported positions. Vertex weights and bone IDs are not stored in the 15-float format."
            )

        try:
            mesh.calc_loop_triangles()
            centroids, roots = _components(mesh, matrix)
            normal_matrix, parity = _normal_matrix(matrix)
            world_co = np.empty((len(mesh.vertices), 3), dtype=np.float64)
            mesh.vertices.foreach_get("co", world_co.ravel())
            M = np.asarray(matrix, dtype=np.float64)
            world_co = world_co @ M[:3, :3].T + M[:3, 3]
            world_positions.extend(world_co)

            # Tiny geometry is exported. It is listed in the report for inspection
            # instead of silently discarded.
            coords = world_co
            dims = coords.max(axis=0) - coords.min(axis=0)
            if float(np.max(dims)) < 0.025:
                tiny_objects.append({"object": original.name, "part": part,
                                     "dimensions_blender": [float(v) for v in dims]})

            corner_normals = getattr(mesh, "corner_normals", None)
            seed_matrix = matrix.copy()
            material_used = object_row["materials"]
            for tri in mesh.loop_triangles:
                verts = tuple(int(v) for v in tri.vertices)
                pts = world_co[list(verts)]
                face_normal = Vector(tri.normal)
                for axis in range(3):
                    if not math.isfinite(float(face_normal[axis])):
                        face_normal[axis] = 0.0
                if face_normal.length_squared < 1e-18:
                    bad_triangles += 1
                    continue
                area2 = (Vector(pts[1] - pts[0]).cross(Vector(pts[2] - pts[0]))).length
                if area2 < 1e-12:
                    bad_triangles += 1
                    continue
                mat_color, emission, material_name = _color_from_material(
                    mesh, int(tri.material_index), material_cache, warnings)
                R, G, B = (int(mat_color[i:i+2], 16) / 255.0 for i in (0, 2, 4))
                ids = [int(roots[v]) for v in verts]
                # Every connected mesh island shares a stable pivot and scatter seed.
                pivot_local_root = ids[0]
                pivot_blender = centroids[verts[0]]
                pivot = (float(pivot_blender[0]), float(pivot_blender[2]),
                         float(-pivot_blender[1]))
                rv = random.Random(_stable_seed(original.name, part, pivot_local_root, seed_matrix)).random()
                loop_indices = tuple(int(v) for v in tri.loops)
                for corner, v_index in enumerate(verts):
                    if corner_normals is not None and loop_indices:
                        entry = corner_normals[loop_indices[corner]]
                        local_n = getattr(entry, "vector", None)
                        if local_n is None:
                            local_n = getattr(entry, "normal", None)
                        if local_n is None:
                            local_n = face_normal
                        local_n = Vector(local_n)
                    else:
                        # Legacy fallback is a flat polygon normal.
                        local_n = face_normal
                    n = normal_matrix @ local_n
                    n *= parity
                    if n.length_squared < 1e-18:
                        n = normal_matrix @ face_normal * parity
                    n.normalize()
                    p = pts[corner]
                    # Keep the part-per-island renderer layout:
                    # Blender (x,y,z) becomes game (x,z,-y).
                    out_rows.append((
                        p[0], p[2], -p[1],
                        n.x, n.z, -n.y,
                        R, G, B, emission,
                        pivot[0], pivot[1], pivot[2],
                        float(part), rv,
                    ))
                    object_row["vertices"] += 1
                object_row["triangles"] += 1
                material_used[material_name] += 1
            part_counts[part] += object_row["vertices"]
            object_row["materials"] = dict(material_used)
            object_records.append(object_row)
        finally:
            obj_eval.to_mesh_clear()

    if skipped_unknown and unknown_policy == "error":
        names = ", ".join("%s (%s)" % (row["object"], row["reason"])
                          for row in skipped_unknown[:12])
        more = " and %d more" % (len(skipped_unknown) - 12) if len(skipped_unknown) > 12 else ""
        raise RuntimeError(
            "Refusing to guess part IDs for unknown meshes: %s%s. Set each mesh's custom "
            "'part' property (or a parent object's property) to one of %s. "
            "For a deliberate partial export use --unknown-part skip, which omits unknown meshes "
            "and lists them in the JSON report." % (names, more, sorted(SCHEMA_PARTS))
        )
    if not out_rows:
        raise RuntimeError("No supported visible triangles were exported. Check the part properties or use a different scene.")
    if bad_triangles:
        warnings.add("%d zero-area or degenerate triangles were skipped." % bad_triangles)

    array = np.asarray(out_rows, dtype="<f4")
    if array.ndim != 2 or array.shape[1] != 15:
        raise RuntimeError("Internal export error: expected an N x 15 float32 array.")
    if not np.isfinite(array).all():
        raise RuntimeError("Export contains NaN or infinity. The input scene may have invalid transforms or geometry.")

    game_co = array[:, :3]
    game_size = game_co.max(axis=0) - game_co.min(axis=0)
    if game_size[1] < 0.05:
        raise RuntimeError("Exported model is almost flat. Confirm the source model's vertical axis is Blender Z.")

    out_dir.mkdir(parents=True, exist_ok=True)
    stem = Path(bpy.data.filepath).stem or "scene"
    bin_path = out_dir / (stem + ".bin")
    tmp_path = out_dir / (stem + ".bin.tmp")
    array.tofile(str(tmp_path))
    os.replace(str(tmp_path), str(bin_path))

    blender_co = np.asarray(world_positions, dtype=np.float64)
    blender_min = blender_co.min(axis=0)
    blender_max = blender_co.max(axis=0)
    report = {
        "tool": "fan-ice-mv/scripts/blender_mesh.py",
        "format": "little-endian float32, 15 values per triangle vertex",
        "file": bin_path.name,
        "vertex_records": int(len(array)),
        "triangle_count": int(len(array) // 3),
        "part_schema": {str(k): PART_LABELS[k] for k in sorted(PART_LABELS)},
        "part_vertex_records": {str(k): int(v) for k, v in sorted(part_counts.items())},
        "dimensions_game_units_xyz": [float(v) for v in game_size],
        "bounds_game_units_xyz": {
            "min": [float(v) for v in game_co.min(axis=0)],
            "max": [float(v) for v in game_co.max(axis=0)],
        },
        "bounds_blender_xyz": {
            "min": [float(v) for v in blender_min],
            "max": [float(v) for v in blender_max],
        },
        "objects": object_records,
        "unknown_part_meshes": skipped_unknown,
        "tiny_mesh_objects_kept": tiny_objects,
        "material_palette": {
            f"{r:02x}{g:02x}{b:02x}": int(count)
            for (r, g, b), count in Counter(
                tuple(int(round(v*255)) for v in row[6:9]) for row in array[::3]
            ).items()
        },
        "armature_objects": armature_objects,
        "armature_bones": [
            {"armature": obj.name, "bones": [
                {"name": bone.name, "part_property": bone.get("part"),
                 "mapped_actor_part": _normalise_part(bone.get("part"))}
                for bone in obj.data.bones
            ]}
            for obj in scene.objects if obj.type == "ARMATURE"
        ],
        "mesh_vertex_groups": [
            {"object": obj.name, "groups": [group.name for group in obj.vertex_groups]}
            for obj in scene.objects if obj.type == "MESH" and obj.vertex_groups
        ],
        "deformation_note": (
            "Deformed vertex positions and inverse-transpose normals are baked from the evaluated scene. "
            "The 15-float actor format cannot retain vertex weights or bone animation."
        ),
        "normal_transform": "inverse-transpose of each evaluated object/instance world matrix, normalized; mirrored transforms include determinant parity",
        "warnings": sorted(warnings),
    }
    report_path = out_dir / (stem + ".json")
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    log("Exported %d triangles (%d vertex records) to %s" %
        (report["triangle_count"], report["vertex_records"], bin_path))
    for warning in report["warnings"]:
        log("WARNING: " + warning)
    return report, game_co


def _set_neutral_world(scene, style):
    old_world = scene.world
    world = old_world.copy() if old_world else bpy.data.worlds.new("mesh_inspection_world")
    world.name = "mesh_inspection_world"
    world.use_nodes = True
    background = next((n for n in world.node_tree.nodes if n.type == "BACKGROUND"), None)
    if background:
        background.inputs["Color"].default_value = (
            (0.84, 0.86, 0.88, 1.0) if style == "neutral" else (0.018, 0.022, 0.032, 1.0)
        )
        background.inputs["Strength"].default_value = 0.72 if style == "neutral" else 0.28
    scene.world = world
    return old_world, world


def render_views(out_dir, bounds_blender, style):
    scene = bpy.context.scene
    depsgraph = bpy.context.evaluated_depsgraph_get()
    center = Vector((np.asarray(bounds_blender["min"]) + np.asarray(bounds_blender["max"])) * 0.5)
    extent = np.asarray(bounds_blender["max"]) - np.asarray(bounds_blender["min"])
    span = max(0.6, float(np.max(extent)))
    distance = span * 3.0

    old_camera = scene.camera
    old_world, inspection_world = _set_neutral_world(scene, style)
    old_render = {
        "engine": scene.render.engine,
        "filepath": scene.render.filepath,
        "resolution_x": scene.render.resolution_x,
        "resolution_y": scene.render.resolution_y,
        "resolution_percentage": scene.render.resolution_percentage,
        "file_format": scene.render.image_settings.file_format,
        "color_mode": scene.render.image_settings.color_mode,
        "color_depth": scene.render.image_settings.color_depth,
        "view_transform": scene.view_settings.view_transform,
    }
    temp_objects = []
    old_lights = []
    try:
        render_engines = set(scene.render.bl_rna.properties["engine"].enum_items.keys())
        eevee = next((name for name in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE")
                      if name in render_engines), None)
        if eevee is None:
            raise RuntimeError("This Blender build exposes no Eevee engine for inspection views.")
        scene.render.engine = eevee
        scene.render.resolution_x = 800
        scene.render.resolution_y = 800
        scene.render.resolution_percentage = 100
        scene.render.image_settings.file_format = "PNG"
        scene.render.image_settings.color_mode = "RGB"
        scene.view_settings.view_transform = "AgX"
        for obj in scene.objects:
            if obj.type == "LIGHT":
                old_lights.append((obj, obj.hide_render))
                obj.hide_render = True

        key_specs = [
            (Vector((-2.6, -3.0, 3.5)), 430.0, 3.2, (1.0, 0.81, 0.66)),
            (Vector((2.8, -2.0, 1.3)), 270.0, 2.4, (0.64, 0.79, 1.0)),
            (Vector((0.0, 2.4, 3.0)), 520.0, 2.6, (0.48, 0.72, 1.0)),
        ]
        for i, (offset, power, size, color) in enumerate(key_specs):
            data = bpy.data.lights.new("inspection_key_%d" % i, "AREA")
            data.energy = power * span * span
            data.shape = "DISK"
            data.size = size * span
            data.color = color
            obj = bpy.data.objects.new("inspection_key_%d" % i, data)
            scene.collection.objects.link(obj)
            obj.location = center + offset * span
            obj.rotation_euler = (center - obj.location).to_track_quat("-Z", "Y").to_euler()
            temp_objects.append(obj)

        camera_data = bpy.data.cameras.new("inspection_camera")
        camera_data.type = "ORTHO"
        camera_data.lens = 50.0
        camera_obj = bpy.data.objects.new("inspection_camera", camera_data)
        scene.collection.objects.link(camera_obj)
        temp_objects.append(camera_obj)
        scene.camera = camera_obj

        # The actor convention looks toward Blender -Y. The side view is Blender
        # +X and the back view faces Blender +Y.
        views = [
            ("front", Vector((0, -1, 0))),
            ("side", Vector((1, 0, 0))),
            ("back", Vector((0, 1, 0))),
        ]
        for label, direction in views:
            direction.normalize()
            camera_obj.location = center + direction * distance
            camera_obj.rotation_euler = (center - camera_obj.location).to_track_quat("-Z", "Y").to_euler()
            camera_data.ortho_scale = span * 1.18
            scene.render.filepath = str(out_dir / (Path(bpy.data.filepath).stem + "_" + label + ".png"))
            bpy.ops.render.render(write_still=True)
            log("Rendered %s view to %s" % (label, scene.render.filepath))
    finally:
        scene.camera = old_camera
        for obj, value in old_lights:
            if obj.name in bpy.data.objects:
                obj.hide_render = value
        for obj in reversed(temp_objects):
            data = obj.data
            bpy.data.objects.remove(obj, do_unlink=True)
            if data is not None:
                if isinstance(data, bpy.types.Camera) and data.users == 0:
                    bpy.data.cameras.remove(data)
                elif isinstance(data, bpy.types.Light) and data.users == 0:
                    bpy.data.lights.remove(data)
        scene.world = old_world
        if inspection_world.users == 0:
            bpy.data.worlds.remove(inspection_world)
        scene.render.engine = old_render["engine"]
        scene.render.filepath = old_render["filepath"]
        scene.render.resolution_x = old_render["resolution_x"]
        scene.render.resolution_y = old_render["resolution_y"]
        scene.render.resolution_percentage = old_render["resolution_percentage"]
        scene.render.image_settings.file_format = old_render["file_format"]
        scene.render.image_settings.color_mode = old_render["color_mode"]
        scene.render.image_settings.color_depth = old_render["color_depth"]
        scene.view_settings.view_transform = old_render["view_transform"]


def main():
    args = parse_args()
    report, _ = export_meshes(args.out.resolve(), args.unknown_part)
    if args.views:
        render_views(args.out.resolve(), report["bounds_blender_xyz"], args.view_style)
    log("Input .blend remains unsaved and unchanged.")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        log("ERROR: " + str(exc))
        traceback.print_exc()
        # Blender otherwise logs the exception but may report a successful
        # process exit unless --python-exit-code was supplied by the caller.
        sys.exit(2)
