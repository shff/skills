---
name: unreal-asset-export
description: Extract and convert cooked Unreal Engine game assets from Pak or IoStore containers into usable files outside Unreal. Use for .pak, .utoc/.ucas, and cooked .uasset/.ubulk exports involving textured GLB models, animations, images, sound, or readable package data.
---

# Unreal asset export

Deliver assets that open in ordinary tools and carry the data needed to use them. Inventory the input before choosing formats. Cover the asset classes present that suit the request, including meshes, textures, animation, audio, localization, fonts, and structured data. Read [the extraction and conversion reference](references/conversion.md) for tool choices and validation.

1. Identify the engine version, package format, encryption, compression, and companion containers. Inventory asset classes from the asset registry where available. Check local tools and mappings first. Keep intermediate data and originals available until the final exports are verified.
2. Read the original containers with a version-compatible parser. Preserve package paths and IDs so similarly named assets and shared dependencies resolve correctly. Use a matching property mapping when required. If the parser cannot resolve a class, try a supported alternate reader or validate a focused decoder against the cooked bytes.
3. Export meshes as GLB with material slots, per-section primitives and embedded textures. Include skins, joint weights, and bound animation clips when recoverable. Separate animation-only GLBs and identify their target skeleton. Export other assets in formats appropriate to their contents.
4. Verify both file integrity and practical usability. Compare counts and material or animation bindings with the source and open representative outputs with an independent reader when available. Count complete, partial, and unresolved assets separately. Give the user final paths and concrete limitations.

Treat archive extraction, conversion, and usability as separate milestones. A cooked package is an intermediate. A model next to several PNGs still needs texture assignments. An animation that only moves bones is a skeleton preview. An asset manifest is metadata. Name each output according to what it actually contains.

Place verified final files in a separate export directory when the user requests it. An embedded GLB should work when copied by itself. Use source-qualified names for collisions. Preserve source and intermediate files unless the user asks to remove them.
