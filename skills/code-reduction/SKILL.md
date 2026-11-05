---
name: code-reduction
description: Rules for keeping code small, and a procedure for shrinking a file without changing behavior. Covers when to extract or inline methods, tiny delegating methods, type changes that remove code, and test deduplication. Use when writing or reviewing code, when a change made a file grow, or when asked to simplify, shrink or reduce the size of code.
---

# Code reduction

## Extraction and inlining

- Extracting a method, file or struct must clear a very high bar, much higher than common practice. Extract only real abstractions, never just to follow a rule.
- The bar for inlining is much lower than industry habit. A one-line private helper must earn its place.
- A tiny method that only delegates to a bigger method is a code smell. Either inline the bigger method into it, or change the external API (only with authorization).
- Be suspicious of tiny methods. Each one must earn its place, and plain delegation does not.
- Encapsulation is still good. Inlining is about private helpers, not about exposing internals.

Examples:
- `fn is_leaf(self) -> bool { self.left == NULL }`: inline it at the call sites.
- `fn children(idx) -> (u32, u32) { (left.unwrap(), right.unwrap()) }`: remove it by changing the type (see below).
- `new()` and `impl Default` delegating to each other: replace both with `#[derive(Default)]`.
- `query()` → `query_recursive()`: merge them into one function with an explicit stack.

## Procedure

1. Get a baseline: line count, tests, formatter and linter all clean.
2. List the candidates. Mark each one: **same behavior** or **changes behavior/API**.
3. Do the same-behavior ones without asking. Ask before any that change behavior or the public API. Dropping a feature is a design decision, not a cleanup.
4. Apply **one change at a time**. Run the formatter, then the tests, then count lines. Keep the change if the count went down. Undo it if not.
   - Estimates are often wrong because the formatter reflows lines. Example: a `cube(min, max)` test helper was predicted at −10 and measured +1.
5. After an undo, check the diff. Undoing with reverse edits can delete things nearby, such as blank lines.
6. Decide the metric first: the size of this file, or the total size. Moving helpers to another type makes this file smaller but not the total.
7. Report a table: change, before → after, kept or undone.

## Patterns that remove code

- **Types that hold the invariant.** If two fields are always both set or both empty, make them one field. `children: Option<[u32; 2]>` in place of `left: Option<u32>, right: Option<u32>`: "leaf" becomes one fact, the unwrap helpers disappear, and `stack.extend(children)` and `children.map(...)` work. This gave the biggest single cut.
- **`#[derive(Default)]` with `..Default::default()`.** This removes struct literals that only repeat default values.
- **`let … else`.** It replaces `if let … { … } else { …; return }` and guard-then-unwrap pairs.
- **Guards and resets made dead by a pattern match.** Remove an optimization guard (`if height < 2 { return }`) when `let Some(..) = x else { return }` already covers it with the same result. Remove a reset (`parent = None`) when the value is already in that state on every path.
- **`Vec::from_iter(option)`.** It starts a stack with zero or one items and removes the empty-case early return.
- **`is_some_and(...)`** in place of `match x { Some(t) if cond => {}, _ => continue }`.
- **Parameters that are `mut`** in place of `let mut x = param;`.
- **Comments that repeat the code.** Delete them.

## Tests

- When an API change touches many test call sites, add a helper at once (for example `hits(&tree, query) -> Vec<u32>` that collects and sorts). Do not copy the new boilerplate into every test.
- After an API change, look for tests that now overlap. Example: when `insert` took a margin, one margin test became a copy of another.
- Write one invariant checker (structure, links, bounds, balance) and call it from a churn test. It replaces many special-case tests.
- Merge tests that use the same setup: a hit test and a miss test become one test with two asserts.
- Remove asserts that another test already covers.
- Make sure no assertion is lost. Merging tests is fine; dropping coverage is not.

## Watch while writing

A fix pass can easily grow a file a lot. In one case a set of bug fixes added 245 lines, 184 of them in tests. Most of that went away again with the rules above. Apply these rules while writing, not only afterwards.
