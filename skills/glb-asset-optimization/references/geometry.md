# Geometry and topology

## Audit

Count stored primitives and triangles, then multiply by the number of scene placements to estimate the triangles and draws submitted. A repeated node referencing the same mesh at another transform is already sharing geometry. Compare scene placement transforms before calling nodes duplicates. Compare primitive geometry and material bindings, not filenames or triangle counts alone. For exact vertex deduplication compare the full tuple of position, normal, tangent, UV, and any other attributes. Position-only matches often represent intentional seams.

If repeat geometry is baked inside a large primitive, test connected components after position welding. Canonicalizing translated component geometry can identify candidates, but require matching topology, attributes, and materials before instancing. Compare triangle winding when checking for coincident faces. Opposite winding can affect rendering.

## Simplification preview

Use an available `gltfpack` with the target ratio and error budget suited to the model. Triangle reduction changes geometry and is not lossless. Do not use mesh compression for this workflow. The following conservative preview preset uses uncompressed geometry:

```sh
gltfpack -i input.glb -o preview.glb -si 0.25 -se 0.0004 -slb -noq -kn -km -ke -kv
```

`-si` is a target ratio of the input triangle count, not a result guarantee. `-se` limits simplification error, `-slb` locks open mesh borders, and `-noq` disables quantization. The `-k` flags retain names, extras, and attributes where supported. When selecting by triangle threshold, define whether the threshold and ratio refer to the current or original GLB. The tree and plant comparisons selected by current count, but applied their ratios to the original geometry with the current textures carried forward.

Create separate previews for a representative set and have their appearance reviewed before applying the same settings across a batch. Check thin features, silhouettes, UV alignment, and alpha-masked foliage. Do not use `-sa` or `-sp` without a separate reviewed preview. Accept a higher count if the error limit or border locks stop early. Border locking does not prevent every artifact.

For triangulated hard-surface panels, a Blender background script can test the Decimate modifier in Planar/Dissolve mode with UV, seam, and material delimiters. Count triangles after export because polygons will be triangulated for GLB. An automated planar pass may still leave substantial geometry. For a dramatically lower count, test remeshing with new UVs and texture baking as a distinct preview. An aggressive simplification that distorts an existing UV layout is not a substitute for retopology and baking.

When geometry alone is intended to change, preserve `asset.extras`, `asset.copyright`, and all other attribution and license data. Verify texture bytes by hash and preserve the original material settings and image bindings. If gltfpack changes attribution or materials, restore the original asset metadata and material definitions, mapping materials by unique names and textures by image hashes; skip ambiguous mappings or texture-transform cases that cannot be verified. Preserve the relevant material extensions. Check hierarchy, transforms, material assignments, attribute and index ranges, actual triangle counts, and required extensions. Skip animated or skinned models unless their behavior can be verified. Keep the original when no triangles are saved or a required invariant fails. The reviewed preview does not establish visual quality for every batch item; report which models were not individually inspected or measured.

## Measured near-lossless reductions

Generate several candidate ratios with a small simplifier error budget and locked borders. Follow the candidate with an independent surface comparison. A tested starting search used ratios 0.25, 0.50, 0.75, and 0.90 with `-se 0.0004 -slb -noq`. When several meshes share a GLB, measure each mesh separately and keep the original mesh at any position in the scene where its candidate fails. Choose a smaller file only after measuring the proposed replacements.

1. Use a nearest-triangle acceleration structure such as Blender's `mathutils.bvhtree.BVHTree`. Compare each source material to the same material on the candidate. Sample both directions with deterministic interior points on triangles. Include small faces where feasible so the sample can catch missing details. Record sample counts.
2. Measure nearest-surface distances in model units and as a fraction of the mesh's bounding-box diagonal. Interpolate source and nearest-triangle normals and UVs barycentrically. Compare normal directions in degrees and UV differences in texels, applying each bound texture's wrap mode and actual resolution.
3. Use the worse direction's percentile for each measure. The reviewed sample used limits of 0.04% diagonal at p99, 0.15% diagonal for the maximum sampled distance, 6° normal error at p99, and 2.5 texels UV error at p99. These are example gates, not guarantees. A strict triangle cap is a separate constraint. Report when no candidate satisfies both.
4. Preserve source material settings, texture bytes, and scene transforms during repacking. Stable temporary names can map optimizer output back to original nodes and material indices. If comparing in local coordinates, check the unchanged transform and uniform scale assumptions. Keep meshes unchanged when skinning, morph targets, vertex colors, or other relevant fields require comparisons the pass does not perform.

Report the worst sampled values and separate automated screening from visual review. Sampling can miss an error. Verify close silhouettes, thin parts, and texture seams on a representative subset before applying a calibrated batch.

