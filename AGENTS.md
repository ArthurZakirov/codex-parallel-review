# Developing Parallel Review hooks

## One-time setup

Run `./install parallel-review` once to install the hook entry point, [`entry.py`](src/parallel-review/hooks/python/entry.py).

## Editing hook Python or prompts

1. Run `./develop` from the worktree you will edit.
   - On this thread’s next hook event, `entry.py` loads the handler from that checkout.
   - Each thread has its own selection.
2. Save your changes and trigger the relevant event.
   - For submission prompts, start a new user turn to trigger `UserPromptSubmit`.
   - For reviewer or handoff prompts, make a reviewable edit and let the turn reach `Stop`.
   - The handler loads saved changes regardless of which editing tool wrote them.
3. Before removing the worktree, run `./develop --off` or select another worktree with `./develop` in the same chat.

## Testing installed registration

Use an isolated installation when changing any of these installed components:

- The hook entry point in [`entry.py`](src/parallel-review/hooks/python/entry.py)
- Event registrations or matchers in [`hooks.json`](src/parallel-review/hooks/hooks.json)
- Plugin metadata in [`plugin.json`](src/parallel-review/.codex-plugin/plugin.json)

Changes to the installed registration may require renewed trust.
