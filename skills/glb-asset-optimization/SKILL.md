---
name: glb-asset-optimization
description: Convert, split, inspect, and optimize self-contained GLBs. Use for FBX, Blender, or glTF conversion, material transparency fixes, texture and triangle reduction, and verified GLB exports.
---

The goal of this skill is optimizing GLB files.

# Main Workflow

## General rules

- Put the reduced assets in a separate folder, visible to the user. After approval of the optimization, ask if you can delete the old files.
- If the format is FBX, Blend or any other, convert to GLB.
- If the archive is zipped or in a folder, check what's inside.
- Always keep attribution and copyright in the file.
- If you can't reach a good size budget, DISCUSS WITH THE OPERATOR.

## Convert and split

- Inventory archives before optimizing. An FBX can contain many separate props, and one model can contain multiple meshes. Check names, hierarchy, and placement. Keep assembled parts together, separate independent props into named GLBs in one folder, and exclude cameras, display lights, and helper objects unless needed. Report actual model counts when a listing count differs.
- Notify the user if you find any of those so they can inspect and tell you if a splitting should be done.
- When splitting, put the split assets in a separate folder.

## Texture optimization

- The goal is to make game-ready textures.
- Start with textures. If the user provides a size ceiling, apply it. Example: 1024x1024.
- Convert textures without transparency to JPEG.
- Try to use downscaling to reduce texture size, and check for errors: if we can downscale without introduce too much difference in the image, do it. Pick a margin of error compatible with the material. Try going down: 4096x, 2048x, 1024x, 512x, 256x. Let's stop at 256x.
- Always run pngcrush and jpegtran to get the smallest size possible.

## Mesh Optimization

- The goal is to make game-ready meshes. Imagine a game will have thousands of those.
- Target 15k triangles for meshes above 30k, 10k for meshes above 15k, and 8k for meshes above 10k. Use a fast available tool and keep models good-looking and watertight.
- Ask the user if they want to see previews. You might need previews 
- Delete assets 1933, 1980, and 1976 from all folders.
- Assemble the final set from decimated models and the 1024 px models that didn’t need decimation. Match the existing Models categories and move the files there only after you approve the categorization.

# Pitfalls and Other Instructions

Choose the shortest workflow that meets the user's request. A format conversion, a fixed texture cap, a measured quality pass, and a triangle reduction have different acceptance checks. Use available tools and keep source files intact unless replacement is requested. Write per-asset outputs into the requested destination and verify each one. An approved batch can use the approved settings directly.

- Use Blender in background mode for FBX and .blend conversion. Open downloaded Blender files with automatic script execution disabled. Resolve and relink missing image files from supplied or authorized companion archives before exporting. For glTF packaging, see [pack-and-split](references/pack-and-split.md) for a way to retain the original binary data. Center split props when requested, preserving component placement and scale.
- Carry through existing creator, credit, license, source, and modification notices. A publisher can differ from the original creator. Use the supplied or verified license, preserve its link, and record the actual changes. Store new provenance in `asset.extras`. Preserve existing `asset.copyright`. Verify images are embedded and report missing textures or source effects that did not transfer to glTF.

## Check transparency FOR REAL

After every texture optimization, export, or split, audit transparency per primitive. For each BLEND or MASK material, inspect the alpha values in the UV regions the primitive actually uses. If a material is shared by solid and transparent surfaces, assign an OPAQUE variant to the solid parts and preserve the intended blending or cutoff on the transparent parts. Render the source and output from matching views in the target viewer when available. Fix visible regressions and repeat the check before reporting completion. For ambiguous surfaces, ask one consolidated question. If visual verification is unavailable, report it as pending.

## Check UVs FOR REAL

Complete the GLB optimization and verify each output before delivery. Check that every texture uses the intended UV channel on every primitive. Flag all-zero or degenerate UVs. Verify that solid parts render opaque and glass retains its intended transparency. Compare source and output in Quick Look or Apple Preview when available. Fix failures and rerun the checks. If visual verification is blocked, report that explicitly.

## Check transparency before delivery

Run `python3 scripts/audit_glb.py <file-or-folder> --materials --alpha` from the skill folder. Inspect the exported material's `alphaMode`, base-color factor and texture alpha, vertex alpha if present, and transmission settings. A valid GLB can still display holes or bands when an exporter assigns `BLEND` to an opaque object. Inspect the material named in the affected primitive, then choose its mode by intended appearance.

| Intended surface | GLB treatment |
|---|---|
| Solid surface such as fruit, wood, or metal | Use `OPAQUE` when the entire surface is intended to be solid. A base-color image can contain an alpha channel that this material ignores. |
| Cutout such as foliage or a perforated sheet | Use `MASK`. Preserve the alpha-capable map and the authored cutoff. Use 0.5 as a starting point if no cutoff exists, then check edges. |
| Partial coverage or actual glass | Preserve intentional translucency. Use the source's supported blending or transmission settings and check the target viewer when available. |

Review every active `BLEND` binding introduced during conversion, especially solid objects and overlapping surfaces. For example, render an apple as opaque and retain a cutout ornament's mask. One model may have opaque, masked, and transmissive materials. Fix the affected material only. For a JSON-only correction, rewrite the GLB header and JSON chunk, preserve the BIN chunk byte-for-byte, and re-read the output. For downsampling, compare cutout coverage at the chosen cutoff. A metadata audit flags likely problems. A shaded check is needed to verify the visual result.

During FBX or Blender conversion, also check **intended transparent surfaces that exported as `OPAQUE`**. Procedural Glass BSDF and mixed transparent shaders may lose their glass behavior on export. Wear, damage, and alternative parts may be hidden by shader logic and appear as opaque geometry in the GLB. Inspect the active source preset, export only the geometry visible in that preset, and translate the intended glass to a supported glTF material. For a clock cover, preserve transmission if the target viewer renders it correctly. Use a low-alpha `BLEND` material as a compatibility approximation when needed. Render the exported GLB from the front and check that the dial and hands are visible. A clean clock preset should omit cracks, dust, shards, and alternate bent hands when the source preset hides them. Lossless optimization preserves existing material defects, so compare with the pre-optimization GLB before attributing a visual regression to the optimizer.

## Optimize for the requested goal

- **Size diagnosis.** Sort by actual file size and break down embedded images versus other buffer data. List triangle counts independently. Use `python3 scripts/audit_glb.py <file-or-folder> --alpha` from the skill folder for recursive, read-only inspection. For a transparency check, inspect the material bindings as well as the decoded PNG results.
- **Lossless texture compression.** Apply `pngcrush` to PNG and `jpegtran -copy all -optimize` to JPEG, retaining only smaller valid results. Confirm dimensions and preserve relevant image metadata. Use [textures-and-uvs](references/textures-and-uvs.md) for decoded equality checks, image repacking, UV cleanup, and measured resizing.
- **Fixed texture cap.** The library's reviewed fast profile uses a **1024 px longest edge**, preserves aspect ratio, and avoids upscaling. On macOS, use `sips -Z 1024` for direct resizing and JPEG quality 95 where alpha can be discarded. Keep PNG where any binding needs alpha. Run the lossless compressor for the resulting format if requested. Do this directly when the user approves a fixed cap. Use Blender for format conversion or pixel comparisons when needed. A texture-only pass should preserve geometry buffer payloads byte-for-byte.
- **Measured texture reduction.** When quality or size is still being decided, try 512 px and then 1024 px from the original image, compare candidates after upscaling, and report limits and failures. Compare normal maps by angle, cutouts by cutoff flips, and packed occlusion, roughness, and metallic by channel as needed. Keep originals when candidates miss the user's quality target. A size-capped pilot can include flagged candidates for visual review. Measurement thresholds in the references are starting points for that mode.
- **Triangle reduction.** For the library's approved tiered pass, use the original count and apply the first matching tier. Over 30,000 → at most 15,000, over 15,000 → at most 10,000, over 10,000 → at most 8,000. Assets at or below 10,000 stay as-is. Use an available simplifier such as Blender's Decimate modifier, preserve UVs, material assignments, embedded texture bytes, and attribution, then count actual exported triangles. Use [geometry](references/geometry.md) when measured near-lossless simplification or duplicate geometry analysis is requested.
- **Watertightness.** When required, check the exported mesh after reimport. Account for GLB vertex splits at UV and normal seams by welding coincident positions for the topology check. Check boundary and non-manifold edges and vertices, degenerate faces, and winding. Treat repaired or remeshed assets as candidates for separate visual review. Keep failed models out of a verified set and report them. A closed-edge check alone does not establish that the mesh is free of self-intersections.
- **Advanced packing.** Use [atlases](references/atlases.md) for requested atlas work and repeat UV handling.

## Verify and deliver

### Required material verification

- Before delivery after any conversion, optimization, or split, inspect every active primitive and record its intended surface type. Check both directions: solid parts must stay opaque, and glass, diffusers, and cutouts must retain their intended transparency. Check `OPAQUE` bindings on likely transparent parts as well as `BLEND` and `MASK` bindings on likely solid parts. A shared atlas or material name alone does not establish intent.
- Check the texture bindings and UV accessor each primitive actually uses. Flag missing, all-zero, or degenerate UVs. Sample texture alpha over the primitive’s UV region and check material factor alpha, vertex alpha, cutoff, and transmission. Give solid and transparent parts separate materials when they share an atlas and require different alpha modes.
- Compare the source and output from matching views in the target viewer when available. Resolve visible errors and rerun the checks before replacing a verified output or reporting completion. If intent is ambiguous, ask one consolidated question. If the target viewer cannot be checked, mark the output provisional and report which checks remain unverified. A valid GLB, matching alpha metadata, or an embedded texture preview does not qualify as visual verification.

Verify the results from disk. Check the requested counts or size cap, material settings, self-contained image bindings, and attribution. Compare untouched payloads to their inputs. Use representative previews when the user requests visual review or the appearance tradeoff is unresolved. Report output paths, actual counts or savings, exceptions, and which visual checks ran. Stage any approved replacements and verify them before replacing files atomically. Combine approved optimized variants with already compliant assets only when assembling a final collection.
