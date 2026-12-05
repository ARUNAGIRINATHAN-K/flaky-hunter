# 03 — Shared State in Parallel (Illustrative Example, Go)

> **Note:** This is an **illustrative example** showing the failure pattern and fix structure—not a link to an external PR.

- **Archetype:** Test Order / Shared State (`references/archetypes.md` #3)
- **Fix patterns:** `references/fix-patterns.md` #4, #20

## Failure Pattern

Two tests insert a user with the same hardcoded email (`user@example.com`) into a shared database. Sequential runs pass if cleanup happens to run between them, but parallel runs (`go test -p 4` / `t.Parallel()`) fail intermittently with a unique-constraint violation.

### Before

```go
func TestCreateUser(t *testing.T) {
    t.Parallel()
    err := CreateUser(db, "user@example.com")
    require.NoError(t, err)
}
```

### After

```go
func TestCreateUser(t *testing.T) {
    t.Parallel()
    email := fmt.Sprintf("user-%s@example.com", uuid.NewString())
    err := CreateUser(db, email)
    require.NoError(t, err)
}
```

## How to Verify

```bash
./scripts/repro-loop.sh "go test -count=1 -p 4 ./..." 20
```

