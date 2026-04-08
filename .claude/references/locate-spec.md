# Locate Active Spec

To find the active spec folder:

1. If `.claude/active_spec` exists → read the path from it
2. Else if `specs/${BRANCH}/` exists → that's the active spec
3. Else → create `specs/${BRANCH}/sessions/` and write the path to `.claude/active_spec`

```bash
if [ -f .claude/active_spec ]; then
  SPEC_DIR=$(cat .claude/active_spec)
else
  BRANCH=$(git branch --show-current)
  SPEC_DIR="specs/${BRANCH}"
fi
```

- If on `main`/`master` → no active spec, ask the user what they're working on
- When switching specs, update `.claude/active_spec`

All spec-dependent skills use `${SPEC_DIR}` to reference files within the active spec folder.
