#!/usr/bin/env python3
"""Read-only inventory of embedded GLB geometry, textures, and atlas candidates."""

import argparse
import collections
import hashlib
import json
import math
import struct
import sys
import zlib
from pathlib import Path


PNG = b"\x89PNG\r\n\x1a\n"
JPEG_FRAMES = set(range(0xC0, 0xD0)) - {0xC4, 0xC8, 0xCC}
ATLAS_SLOTS = {"baseColorTexture", "normalTexture", "occlusionTexture", "metallicRoughnessTexture"}


def read_glb(path):
    with path.open("rb") as file:
        magic, version, length = struct.unpack("<4sII", file.read(12))
        if (magic, version, length) != (b"glTF", 2, path.stat().st_size):
            raise ValueError("Invalid GLB header")
        n, kind = struct.unpack("<I4s", file.read(8))
        if kind != b"JSON":
            raise ValueError("Missing JSON chunk")
        doc = json.loads(file.read(n))
        binary = b""
        while header := file.read(8):
            n, kind = struct.unpack("<I4s", header)
            chunk = file.read(n)
            if len(chunk) != n:
                raise ValueError("Truncated chunk")
            if kind == b"BIN\0":
                binary = chunk
    return doc, memoryview(binary)


def view_bytes(doc, binary, index):
    view = doc["bufferViews"][index]
    offset = view.get("byteOffset", 0)
    if view.get("buffer", 0) != 0 or offset+view["byteLength"] > len(binary):
        raise ValueError(f"Unavailable embedded buffer view {index}")
    return binary[offset:offset+view["byteLength"]]


def dimensions(data):
    if data[:8] == PNG:
        return struct.unpack_from(">II", data, 16)
    if data[:2] != b"\xff\xd8":
        return None
    offset = 2
    while offset < len(data) and data[offset] == 255:
        while offset < len(data) and data[offset] == 255:
            offset += 1
        marker = data[offset]
        if marker in JPEG_FRAMES:
            height, width = struct.unpack_from(">HH", data, offset+4)
            return width, height
        if marker in {0xD9, 0xDA}:
            break
        offset += 1+struct.unpack_from(">H", data, offset+1)[0]
    return None


def png_alpha(data):
    if data[:8] != PNG:
        return None
    width,height,depth,kind,_,_,interlaced = struct.unpack_from(">IIBBBBB",data,16)
    payloads = []
    offset = 8
    while offset < len(data):
        size, tag = struct.unpack_from(">I4s", data, offset)
        if tag == b"tRNS":
            return None
        if tag == b"IDAT":
            payloads.append(data[offset+8:offset+8+size])
        offset += size+12
    if kind in {0, 2, 3}:
        return 255, 255
    if kind not in {4, 6} or depth != 8 or interlaced:
        return None
    channels = 4 if kind == 6 else 2
    raw = zlib.decompress(b"".join(payloads))
    stride = width*channels+1
    if len(raw) != stride*height:
        raise ValueError("Unexpected PNG scanline length")
    previous = bytes(width)
    lo, hi = 255, 0
    for offset in range(0,len(raw),stride):
        mode = raw[offset]
        row = bytearray(raw[offset+channels:offset+stride:channels])
        if mode not in range(5):
            raise ValueError("Invalid PNG row filter")
        if mode:
            for i, current in enumerate(row):
                a = row[i-1] if i else 0
                b = previous[i]
                c = previous[i-1] if i else 0
                if mode == 1:
                    prediction = a
                elif mode == 2:
                    prediction = b
                elif mode == 3:
                    prediction = (a+b)//2
                else:
                    da, db, dc = abs(b-c), abs(a-c), abs(a+b-2*c)
                    prediction = a if da<=db and da<=dc else b if db<=dc else c
                row[i] = (current+prediction)&255
        lo,hi = min(lo,min(row)),max(hi,max(row))
        if (lo,hi) == (0,255):
            break
        previous = row
    return lo,hi


def maps(material):
    return {name: info for group in (material, material.get("pbrMetallicRoughness", {}))
            for name,info in group.items() if name.endswith("Texture")}


def accessor_rows(doc, binary, index, layouts):
    accessor = doc["accessors"][index]
    layout = layouts.get((accessor["type"], accessor["componentType"]))
    if not layout or "sparse" in accessor:
        return None
    view = doc["bufferViews"][accessor["bufferView"]]
    raw = view_bytes(doc,binary,accessor["bufferView"])
    size = struct.calcsize(layout)
    stride = view.get("byteStride",size)
    start = accessor.get("byteOffset",0)
    return [struct.unpack_from(layout,raw,start+i*stride) for i in range(accessor["count"])]


def atlas_check(doc, binary, scene_meshes):
    if len(doc.get("meshes",[])) != 1 or sum(scene_meshes.values()) != 1 or doc.get("extensionsUsed"):
        return None
    parts = doc["meshes"][0]["primitives"]
    if any(part.get("mode",4)!=4 or "indices" not in part or "targets" in part for part in parts):
        return None
    material_indices = {p.get("material") for p in parts}
    if None in material_indices or len(material_indices) < 2:
        return None
    attrs = {frozenset(p["attributes"]) for p in parts}
    if len(attrs)!=1 or "TEXCOORD_0" not in next(iter(attrs)):
        return None
    signatures, sampler_states, slots = set(), set(), set()
    for i in material_indices:
        material = doc["materials"][i]
        textures = maps(material)
        if textures.keys()!=ATLAS_SLOTS or material.get("alphaMode","OPAQUE")!="OPAQUE":
            return None
        if doc["textures"][textures["occlusionTexture"]["index"]]["source"] != doc["textures"][textures["metallicRoughnessTexture"]["index"]]["source"]:
            return None
        signature = {key:value for key,value in material.items()
                     if key not in {"name","pbrMetallicRoughness"} and not key.endswith("Texture")}
        signature["pbrMetallicRoughness"] = {key:value for key,value in material["pbrMetallicRoughness"].items()
                                              if not key.endswith("Texture")}
        image_tuple = []
        for key in sorted(textures):
            info = textures[key]
            if info.get("texCoord",0) or info.get("extensions"):
                return None
            signature[key] = {k:v for k,v in info.items() if k not in {"index","texCoord"}}
            texture = doc["textures"][info["index"]]
            image = doc["images"][texture["source"]]
            if image.get("mimeType")!="image/jpeg" or "bufferView" not in image:
                return None
            image_tuple.append(texture["source"])
            sampler = doc["samplers"][texture["sampler"]] if "sampler" in texture else {}
            sampler_states.add((sampler.get("wrapS",10497),sampler.get("wrapT",10497),
                                sampler.get("magFilter"),sampler.get("minFilter")))
        signatures.add(json.dumps(signature,sort_keys=True))
        slots.add(tuple(image_tuple))
    if len(signatures)!=1 or len(sampler_states)!=1:
        return None
    if len(slots)==1:
        return {"method":"merge shared materials", "primitives":len(parts)}
    if next(iter(sampler_states))[:2]!=(10497,10497):
        return None
    crossings = 0
    for part in parts:
        uv = accessor_rows(doc,binary,part["attributes"]["TEXCOORD_0"],{("VEC2",5126):"<2f"})
        index = accessor_rows(doc,binary,part["indices"],
                              {("SCALAR",5121):"<B",("SCALAR",5123):"<H",("SCALAR",5125):"<I"})
        if uv is None or index is None or len(index)%3:
            return None
        flat = (v[0] for v in index)
        for tri in zip(flat,flat,flat):
            for axis in (0,1):
                coord = [uv[i][axis] for i in tri]
                if max(coord)>math.floor(min(coord)+1e-6)+1+1e-6:
                    crossings += 1
                    break
    return {"method":"split UV repeat seams" if crossings else "direct remap",
            "primitives":len(parts), "crossing_triangles":crossings}


def inspect(path, decode_alpha, alpha_cache, include_materials=False):
    doc,binary = read_glb(path)
    meshes = doc.get("meshes",[])
    accessors = doc.get("accessors",[])
    materials = doc.get("materials",[])
    primitives = [p for mesh in meshes for p in mesh["primitives"]]
    scene_meshes = collections.Counter()
    nodes = doc.get("nodes",[])
    scenes = doc.get("scenes",[])
    pending = list(scenes[doc.get("scene",0)].get("nodes",[])) if scenes else []
    seen = set()
    while pending:
        index = pending.pop()
        if index in seen:
            continue
        seen.add(index)
        node = nodes[index]
        if "mesh" in node:
            instanced = node.get("extensions",{}).get("EXT_mesh_gpu_instancing",{}).get("attributes",{})
            counts = {accessors[i]["count"] for i in instanced.values()}
            if len(counts)>1:
                raise ValueError(f"Instance accessor count mismatch on node {index}")
            scene_meshes[node["mesh"]] += next(iter(counts),1)
        pending.extend(node.get("children",[]))

    def triangles(part):
        index = part["indices"] if "indices" in part else part["attributes"]["POSITION"]
        count = accessors[index]["count"]
        return {4:count//3, 5:max(0,count-2), 6:max(0,count-2)}.get(part.get("mode",4),0)

    usage = collections.defaultdict(list)
    color_materials = {p.get("material") for p in primitives if "COLOR_0" in p["attributes"]}
    material_primitives = collections.Counter(p.get("material") for p in primitives)
    material_records = []
    for m, material in enumerate(materials):
        mode = material.get("alphaMode","OPAQUE")
        pbr = material.get("pbrMetallicRoughness",{})
        base = pbr.get("baseColorTexture")
        factor = pbr.get("baseColorFactor",[1,1,1,1])[3]
        cutoff = material.get("alphaCutoff",.5)
        texture = doc["textures"][base["index"]] if base else {}
        image = texture.get("source")
        if mode in {"MASK","BLEND"} and image is not None:
            usage[image].append((mode,factor,cutoff,m in color_materials))
        if include_materials:
            transmission = material.get("extensions",{}).get("KHR_materials_transmission",{})
            material_records.append({
                "index": m,
                "name": material.get("name",str(m)),
                "primitive_count": material_primitives[m],
                "alpha_mode": mode,
                "alpha_cutoff": cutoff if mode=="MASK" else None,
                "base_color_factor_alpha": factor,
                "base_color_image": image,
                "base_color_alternative_images": {
                    key: extension["source"]
                    for key, extension in texture.get("extensions",{}).items()
                    if key in {"KHR_texture_basisu","EXT_texture_webp","EXT_texture_avif"}
                    and "source" in extension
                },
                "has_vertex_color": m in color_materials,
                "transmission_factor": transmission.get("transmissionFactor",0),
                "has_transmission_texture": "transmissionTexture" in transmission,
            })
    images, hashes, image_views = [],collections.Counter(),set()
    for i,image in enumerate(doc.get("images",[])):
        record = {"name":image.get("name",str(i)), "mime":image.get("mimeType"), "embedded":False}
        if "bufferView" in image:
            index = image["bufferView"]
            image_views.add(index)
            data = view_bytes(doc,binary,index)
            digest = hashlib.sha256(data).hexdigest()
            hashes[digest] += 1
            record.update(embedded=True, bytes=len(data), dimensions=dimensions(data), sha256=digest)
            if data[:8] == PNG:
                status = "no masked or blended base-color binding" if not usage[i] else "check alpha"
                if decode_alpha:
                    if digest not in alpha_cache:
                        alpha_cache[digest] = png_alpha(data)
                    alpha = alpha_cache[digest]
                    record["alpha_range"] = alpha
                    if alpha == (255,255):
                        status = "fully opaque"
                    elif alpha is not None and usage[i]:
                        low,_ = alpha
                        safe = all((mode=="BLEND" and factor==0) or
                                   (mode=="MASK" and (factor<cutoff or
                                    (not color and factor*low/255>cutoff)))
                                   for mode,factor,cutoff,color in usage[i])
                        status = "alpha does not change current coverage" if safe else "keep alpha"
                    elif alpha is None and usage[i]:
                        status = "alpha not decoded"
                record["png_status"] = status
        images.append(record)
    stored = [sum(triangles(p) for p in mesh["primitives"]) for mesh in meshes]
    position_accessors = {p["attributes"]["POSITION"] for p in primitives if "POSITION" in p["attributes"]}
    result = {
        "path": str(path),
        "file_bytes": path.stat().st_size,
        "non_image_buffer_view_bytes": sum(v["byteLength"] for i,v in enumerate(doc.get("bufferViews",[]))
                                           if i not in image_views),
        "embedded_image_bytes": sum(doc["bufferViews"][i]["byteLength"] for i in image_views),
        "stored_triangles": sum(stored),
        "scene_triangles": sum(stored[i]*n for i,n in scene_meshes.items()),
        "scene_draws": sum(len(meshes[i]["primitives"])*n for i,n in scene_meshes.items()),
        "stored_position_vertices": sum(accessors[i]["count"] for i in position_accessors),
        "primitive_count": len(primitives),
        "mesh_instances": dict(scene_meshes),
        "material_count": len(materials),
        "duplicate_embedded_image_entries": sum(n-1 for n in hashes.values()),
        "required_extensions": doc.get("extensionsRequired",[]),
        "atlas_candidate": atlas_check(doc,binary,scene_meshes),
        "images": images,
    }
    if include_materials:
        result["materials"] = material_records
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path",type=Path)
    parser.add_argument("--alpha",action="store_true",help="Decode supported PNG alpha channels")
    parser.add_argument("--materials",action="store_true",help="Report material alpha and transmission bindings")
    args = parser.parse_args()
    paths = sorted(p for p in args.path.rglob("*") if p.is_file() and p.suffix.lower()==".glb") if args.path.is_dir() else [args.path]
    if not paths:
        parser.error("No GLB files found")
    cache = {}
    failed = False
    for path in paths:
        try:
            print(json.dumps(inspect(path,args.alpha,cache,args.materials),ensure_ascii=False))
        except (OSError,ValueError,TypeError,KeyError,IndexError,struct.error,zlib.error) as error:
            failed = True
            print(f"{path}: {error}",file=sys.stderr)
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
