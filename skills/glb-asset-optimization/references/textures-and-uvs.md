# Textures and UV cleanup

## Texture conversions

- Inspect actual dimensions and MIME types from embedded image bytes. Asset names such as `_4096` can be misleading. A 1024-pixel cap normally means the longest dimension, preserving aspect ratio and avoiding upscaling. Use an exact square only when asked.
- On macOS, `sips -z HEIGHT WIDTH -s format jpeg -s formatOptions 85 INPUT --out OUTPUT` is a practical preview encoder. Verify dimensions and JPEG signature. Quality 85 and the 1024 cap were settings tested in this workflow and can be changed when requested.
- For core glTF materials, only the base-color map can supply texture alpha for `MASK` and `BLEND`. Normal, ORM, and emissive maps do not supply coverage. ORM stores occlusion in red, roughness in green, and metallic in blue. JPEG can change these values, so compare shaded previews when quality is in doubt.
- Resolve each image through its texture and all material bindings. Protect an image shared by any alpha-dependent base-color slot. For an opaque-alpha pass, decode actual alpha values and convert only when all texels are 255 or the format has no alpha. A blended material can still be translucent because of its base-color factor. Leave its material settings intact.
- A separate mask-specific optimization is possible when the minimum alpha multiplied by the applicable alpha factors clears the cutoff at every sample. Account for vertex colors and any other relevant alpha source before treating a varying-alpha map as redundant. Keep it if the proof is incomplete. In this workflow four ivy bark PNGs were left in place during the fully opaque-only pass.

## Lossless PNG compression

Use an available `pngcrush`, for example `pngcrush -q -noreduce input.png output.png`. Use `-brute` on a small comparison when the extra time is justified. Deduplicate identical input images by hash across the batch so each unique PNG is compressed once. Accept a candidate only if it is smaller and has identical decoded pixels, including alpha, with the original color profile and other relevant PNG metadata preserved.

## Lossless JPEG compression

Try `jpegtran -copy all -optimize input.jpg > optimized.jpg`. Also test `-progressive` if compatible with the target viewer. This changes JPEG coding without requantizing coefficients. Choose the smallest compatible file, decode both with the same deterministic decoder, and require byte-identical RGB pixels at the original dimensions. Verify relevant metadata such as ICC and Exif is retained. Cache candidates by original image hash, and count each embedded buffer view once when computing actual savings.

Evaluate any subsequent lossy JPEG candidate against the lossless result as well as against the original. A lossy encode that is larger than the lossless result offers no benefit.

## Measured texture resizing

Test 512 and 256 independently from the original 1K map. Avoid cascading resizes. Encode candidates at the desired quality, decode before and after consistently, then bilinearly sample the smaller image back onto the original pixel grid to measure resolution and codec error together. Keep the original ICC behavior and verify that orientation did not change. Compare normal maps as decoded unit directions, and measure only channels that the material uses. A packed map may need all of its channel limits. Apply every applicable role limit when several materials or slots share an image. Leave unknown or unmeasured bindings alone.

The tested conservative preview used these starting limits on decoded 8-bit values. These are calibration examples. Adjust them from shaded comparisons at the intended viewing distance, with moving light for roughness and normal maps.

| Map role | RMSE limit | 99th-percentile limit | 99.9th-percentile limit |
|---|---:|---:|---:|
| Base color, RGB | 3.2 | 10 | 23 |
| Emissive, RGB | 2.55 | 6 | 22 |
| Roughness, green | 4.5 | 16 | 35 |
| Metallic, blue | 3.2 | 8 | 24 |
| Occlusion, red | 4.0 | 12 | 30 |
| Normal direction | — | 8° | 18° |

With an available C compiler and `djpeg`, use the bundled comparator from the skill directory. It reads RGB PPMs, uses pixel-center bilinear sampling with clamped borders, and reports RMSE, PSNR, p99, and p99.9 for RGB and each individual channel. The last argument enables normal-angle statistics.

```sh
cc -O3 scripts/texel_diff.c -lm -o /tmp/glb-texel-diff
djpeg -strict -rgb -dct int original.jpg > original.ppm
djpeg -strict -rgb -dct int candidate.jpg > candidate.ppm
/tmp/glb-texel-diff original.ppm candidate.ppm 1
```

For approval, rank previews by actual GLB bytes saved after keeping only the smallest passing encode per image. Keep 1K maps when neither resize passes, and avoid reprocessing existing atlas tiles unless that is part of the task. Whole-image metrics are a screening tool. For charts, test fine text and highlights in shaded view. A model may sample only a small portion of the image, so prioritize UV coverage analysis when full-image error blocks savings on a simple mesh.

## Crop unused texture regions

After splitting assets, a small part may still embed the entire shared texture sheet. Inspect the part's UV bounds before downsampling it. If the bound textures use the same normalized UV rectangle, crop a padded region and remap UVs with the corresponding affine transform. Keep the existing texel density. Check all materials and bindings before changing a shared UV accessor. Leave an axis uncropped when repeat sampling or proximity to a tile boundary makes a safe crop unclear.

For JPEG, try an aligned coefficient crop with `jpegtran -copy all -optimize -crop WIDTHxHEIGHT+X+Y`. Verify the encoder's actual crop dimensions and origin, since unaligned offsets can be adjusted. Decode and compare the original and cropped texels needed for filtering, with a guard band around the object's UV range. Then verify that old and remapped coordinates resolve to the same pixel positions. An aligned power-of-two crop can preserve early mip alignment. Inspect distant shading because changing texture boundaries can still change coarser mip levels.

## Unused UV sets

Resolve each primitive's material texture slots, including the `texCoord` override in `KHR_texture_transform`. Preserve UV channels referenced by materials or extensions. In this viewer, retain `TEXCOORD_0` even on untextured materials if texture overrides need it. Preserve earlier UV sets when their removal would leave holes in an indexed attribute sequence, unless deliberately renumbering channels and all references.

Remove unused primitive attribute references first. Remove an accessor only after checking other primitives and references, including morph targets, animations, skins, and extensions when present. Remove its buffer view only if all accessor, image, and extension references are gone. Interleaved or shared views may save no binary bytes from dropping one attribute. Verify that retained geometry, active UVs, and textures still decode byte-for-byte identically.

## Share identical data within one GLB

Hash buffer payloads and compare the bytes before aliasing. For geometry, also compare view descriptors such as target, stride, and extension data. Remap all accessor and image view references to the retained data, including sparse indices and sparse values. Keep image entries, names, samplers, texture and material bindings, scene placements, and draw counts. Each file keeps its own embedded data. Cross-file hash matches only estimate potential savings from duplicate whole files or an explicitly requested external resource strategy. Moving duplicate files to an archive does not reclaim disk space.

Sharing bytes can leave duplicate cards in a viewer. When the task is to remove those entries, merge equivalent image entries first, then merge texture entries only when the image, sampler, and relevant extension behavior match. Remap all material texture slots, including extension slots. Verify that every slot still resolves to the same image bytes and sampling state. This usually saves little space after payload sharing, but exposes one logical texture in the viewer.

## GLB repacking

For a standard GLB, retain the semantic JSON document, replacing only the relevant references and metadata. Rebuild buffer views with four-byte alignment, update image MIME types when re-encoded, and remap all changed accessor, view, image, and texture indices. Update buffer length and the GLB and chunk headers. Pad JSON with spaces and BIN with zero bytes. Keep sampler and material settings when they still apply. Verify the resulting file from disk, including view spans, accessor counts, index bounds, image signatures, dimensions, and byte equality of untouched data. A large buffer view may contain several accessors with offsets or strides. Verify the accessor span rather than assuming one accessor occupies a whole view.
