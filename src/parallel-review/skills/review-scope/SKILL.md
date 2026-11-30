---
name: review-scope
description: Run Parallel Review retrospectively on user-selected files, recursive folders, or a whole repository, then verify and apply findings in the invoking chat.
---

## Run the review

1. **Resolve the selection.** Interpret paths in the user's intended workspace. For “this repository,” use its Git worktree root. Ask for the target if unspecified.
2. **Launch the reviewers.** Run [scripts/review.py](scripts/review.py) with Python 3, resolving the script relative to this installed skill. Pass the selection as arguments:
   - Resolve conversational references to paths and pass only the selection. The installed rule files supply all review criteria. Keep chat history, inferred priorities and additional instructions out of the reviewer invocation.
   - Directory selections include a sibling-coherence review throughout the current subtree, including existing paths.
   - Use `--tree-only` for a request limited to file and folder organization.
   - `--` precedes the selected paths, each passed as a separate argument.
3. **Read the report.** Announce when the runner starts, then link `review.md` as soon as it finishes. The reviewers need Codex login and network access. If the sandbox blocks access, use the host’s standard approval flow for the invocation.
4. **Verify the findings.** Compare each finding with the selected file. Apply confirmed fixes in the invoking chat. For a findings-only request, hand over the report.
5. **Verify the result.** Re-read changed passages from disk and check the diff. Give the user the report location, fixes applied, and reasons for skipping any findings.
