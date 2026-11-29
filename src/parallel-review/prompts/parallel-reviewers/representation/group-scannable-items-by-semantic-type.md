# Group scannable items by semantic type

Follow these **grouping rules**:

- **Expose separate peers.** Give independently checkable requirements, behaviors or outcomes their own list items. Check comma-separated clauses for hidden peers. Keep each condition with its consequence and each action with its qualifications.
- **Separate different semantic types.** When adjacent items serve different purposes, give each type its own accurately named group, whether the types are changes, steps, reasons, alternatives, evidence, constraints, examples, decisions, or anything else. These are **examples, not a closed list**; derive the categories from the content.
- **Keep connected material together.** Do not create a new group merely because two sentences differ in wording. Split when readers need to recognize a change in semantic role, not simply to increase the number of headings.
- **Inspect each paragraph, including prose inside bullets.** Check clauses joined by commas, “and” or “or” for answers a reader might look for, verify, act on or reply to independently.
- **Choose a format for each reader question.** A design option can bury implementation steps, a benefit and a drawback in one paragraph. Number dependent actions. Give each trade-off a short label on its own line and put the explanation below it.
- **List each item on its own rendered line.** Use a bullet for each enumerated field, value, resource or other peer, even when all share a type or rule. Put the shared rule in the lead-in. In a Markdown table cell use `• item A<br>• item B` or give each item a row. Flag comma-separated inventories in prose and cells. Preserve literal syntax within a single expression such as a function call or composite key.
- **Check sentence breaks.** Give each complete prose sentence its own rendered line, including within bullets and table cells.<br>
  Use a hard break or separate paragraph in prose and `<br>` within table cells.<br>
  Preserve literal code.<br>
  Keep each numbered marker beside its action and start each step on a fresh line.<br>
  Give each independently useful detail an indented bullet beneath its step.<br>
  Keep a qualification or example with the item it explains.
- **Check the rendered result.** Use blank lines or native list formatting between blocks. Each bullet should read independently, and the sentence following the list should be complete.

##### Comparison example — updater behavior

The following examples show the same updater behavior with different information structures.

###### Negative example — Hard to scan

```markdown
The updater preserves staged versus unstaged changes, untracked and
ignored files, symlinks, executable modes, conflicted indexes, and
previous commits. Submodule copies receive independent Git metadata.
Interrupted-operation metadata is saved as evidence; archived
operations are not automatically resumed in recovery copies.
```

###### Positive example — Easier to scan

```markdown
The updater preserves:

- staged versus unstaged changes
- untracked and ignored files
- symlinks
- executable modes
- conflicted indexes
- previous commits

The following rules apply:

- Submodule copies receive independent Git metadata.
- Interrupted-operation metadata is saved as evidence.
- Archived operations are not automatically resumed in recovery copies.
```

**Illustration scope:** This particular example separates preserved items from operational rules. In another document, the distinct groups might be alternatives and trade-offs, completed work and open questions, or other types determined by the content—not by this example.

## Report a scanability finding

1. Quote the affected passage and name the reader questions it mixes.
2. Supply a paste-ready replacement for the affected block. Preserve facts, links, identifiers and voice. If the user requested a complete short message and it is within review scope, supply it in full.
3. List any optional cuts separately from the required restructuring.
