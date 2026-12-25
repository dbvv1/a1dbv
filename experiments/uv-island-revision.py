"""Two UV islands, one approved atlas, one leaky synthetic revision. No image API."""
import tempfile
from pathlib import Path

import bpy

W, H = 16, 8
RECTS = ((1, 1, 7, 7), (9, 1, 15, 7))


def rect_uv(rect):
    x0, y0, x1, y1 = rect
    return [(x0 / W, y0 / H), (x1 / W, y0 / H),
            (x1 / W, y1 / H), (x0 / W, y1 / H)]


def raster_rect(uv):
    # Fixture only: non-rotated rectangular islands, pixel-centre ownership.
    u, v = zip(*uv)
    return {y * W + x for y in range(H) for x in range(W)
            if min(u) <= (x + 0.5) / W < max(u)
            and min(v) <= (y + 0.5) / H < max(v)}


def make_mesh():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    verts = [(x + 2 * i, y, 0) for i in range(2)
             for x, y in ((0, 0), (1, 0), (1, 1), (0, 1))]
    mesh = bpy.data.meshes.new("panel-fixture")
    mesh.from_pydata(verts, [], [(0, 1, 2, 3), (4, 5, 6, 7)])
    uv = mesh.uv_layers.new(name="UVMap").data
    for face, rect in zip(mesh.polygons, RECTS):
        for loop_index, coord in zip(face.loop_indices, rect_uv(rect)):
            uv[loop_index].uv = coord
    masks = [raster_rect([tuple(uv[k].uv) for k in face.loop_indices])
             for face in mesh.polygons]
    assert masks[0] and masks[1] and not (masks[0] & masks[1])
    obj = bpy.data.objects.new("panel-fixture", mesh)
    bpy.context.collection.objects.link(obj)
    mat = bpy.data.materials.new("approved-family")
    mat.use_nodes = True
    mesh.materials.append(mat)
    return mat, masks


def png(path, pixels):
    image = bpy.data.images.new(path.stem, width=W, height=H, alpha=True)
    image.pixels.foreach_set([v / 255 for pixel in pixels for v in pixel])
    image.file_format = "PNG"
    image.filepath_raw = str(path)
    image.save()
    bpy.data.images.remove(image)
    return bpy.data.images.load(str(path))


def roundtrip(mat, image, path):
    nodes = mat.node_tree.nodes
    tex = nodes.new("ShaderNodeTexImage")
    tex.image = image
    mat.node_tree.links.new(tex.outputs["Color"], nodes.get("Principled BSDF").inputs["Base Color"])
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(path))
    meshes = [obj.data for obj in bpy.context.scene.objects if obj.type == "MESH"]
    assert len(meshes) == 1 and meshes[0].uv_layers.active is not None
    mesh = meshes[0]
    groups = [set(), set()]
    for face in mesh.polygons:
        panel = int(mesh.vertices[face.vertices[0]].co.x > 1.5)
        assert all(int(mesh.vertices[k].co.x > 1.5) == panel for k in face.vertices)
        for k in face.loop_indices:
            groups[panel].add(tuple(round(v, 6) for v in mesh.uv_layers.active.data[k].uv))
    assert groups == [set(rect_uv(rect)) for rect in RECTS], "UV mapping changed on export/import"
    imported_mat = mesh.materials[0]
    link = imported_mat.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].links
    assert len(link) == 1 and link[0].from_node.type == "TEX_IMAGE"
    textures = [node.image for material in bpy.data.materials if material.use_nodes
                for node in material.node_tree.nodes if node.type == "TEX_IMAGE" and node.image]
    assert len(textures) == 1 and tuple(textures[0].size) == (W, H)
    data = list(textures[0].pixels[:])
    return [tuple(round(v * 255) for v in data[k:k + 4]) for k in range(0, len(data), 4)]


with tempfile.TemporaryDirectory() as d:
    tmp = Path(d)
    mat, (target, other) = make_mesh()
    all_pixels = range(W * H)
    base = [(30, 48, 58, 255) if i in target else (80, 90, 100, 255)
            if i in other else (18, 18, 18, 255) for i in all_pixels]
    # Synthetic negative: a generated-style flat label leaks into every other island.
    leaky = [(237, 185, 60, 255) for _ in all_pixels]
    guarded = [leaky[i] if i in target else base[i] for i in all_pixels]
    before = roundtrip(mat, png(tmp / "base.png", base), tmp / "base.glb")
    mat, _ = make_mesh()
    bad = roundtrip(mat, png(tmp / "leaky.png", leaky), tmp / "leaky.glb")
    mat, _ = make_mesh()
    after = roundtrip(mat, png(tmp / "guarded.png", guarded), tmp / "guarded.glb")
    assert all(bad[i] != before[i] for i in other), "negative must visibly change neighbour texels"
    assert all(after[i] != before[i] for i in target)
    assert all(after[i] == before[i] for i in all_pixels if i not in target)
    assert all(after[i] == bad[i] for i in target)
    print(f"GLB roundtrip: {len(target)} revised texels, {len(other)} neighbour texels preserved, "
          f"{W * H - len(target)} total non-target texels preserved; leaky negative rejected")
