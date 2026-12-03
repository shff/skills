# Package and split GLBs

## glTF and resources from ZIPs

List archive members before writing. Select actual glTF 2.0 JSON documents. Resolve resource URIs relative to the document inside the archive, including percent-encoded paths and supported data URIs. Reject paths that leave the archive and do not treat a server error body with a glTF, BIN, or JPEG suffix as valid input.

For a glTF with one external geometry buffer, keep its existing byte offsets. Embed that buffer first, append each image at a four-byte boundary, and point the image entry to a new buffer view with its verified MIME type. Remove embedded resource URIs and write consistent GLB and chunk lengths. For multiple buffers, remap all offsets and extension references before consolidating, or use a converter whose transformations can be verified. Preserve materials, samplers, extensions, nodes, and animations during a packaging-only pass.

After writing, read the GLB and compare embedded images and original geometry bytes. Keep archive naming variants distinguishable. If authorized to recover a missing resource from the original provider, match unaffected files to the provider's manifest and verify the replacement's size and checksum before mixing it with the local files. Record what was recovered or skipped.

## Separate objects and assemblies

Inspect scene nodes and meshes before splitting. A scene node may be an empty placement helper, a complete object, or one component of an assembled object. Keep attached components together when the placement makes the relationship clear, such as a bottle and its lid or the stand and heads of one light. Keep loose variants and accessories separate when the requested split includes them. Do not select by root-node count alone.

For a centered export, compute the bounding box of the selected object or assembly after its node transforms. Subtract the center from the exported positions or from an assembly parent transform. For a single centered mesh pivot, bake the transform into vertices. Rotate normals and tangents with the appropriate normal transform if baking rotations or scale. Preserve component placements relative to one another and keep movable nodes when the user needs them.

Each split GLB should contain the selected meshes and only their needed materials, texture and sampler entries, accessors, and buffer views. Remap references, preserve decoded geometry and texture payloads other than deliberate position transforms, and check index bounds, centered bounds, and triangle coverage. Verify every output before moving a combined source to `Junk` if requested. Splitting can increase aggregate storage because each independent GLB embeds its own copy of any shared images.
