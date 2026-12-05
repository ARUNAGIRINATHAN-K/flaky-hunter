# 01 — Async Race (Illustrative Example, Python / pytest)

> **Note:** This is an **illustrative example** showing the failure pattern and fix structure—not a link to an external PR.

- **Archetype:** Async / Race (`references/archetypes.md` #2)
- **Fix patterns:** `references/fix-patterns.md` #1, #6

## Failure Pattern

A test triggers an asynchronous background handler (such as a webhook or queue consumer) and immediately asserts on database state without awaiting completion. It passes on fast local machines and fails intermittently on slower CI runners.

### Before

```python
def test_refund_updates_status(client, db, webhook_queue):
    client.post("/webhooks/refund", json={"id": "pay_1"})
    # Race: background worker may not have committed yet
    assert db.get_payment("pay_1").status == "refunded"
```

### After

```python
async def test_refund_updates_status(client, db, webhook_queue):
    await client.post("/webhooks/refund", json={"id": "pay_1"})
    await webhook_queue.drain(timeout=5.0)
    assert db.get_payment("pay_1").status == "refunded"
```

If an explicit queue drain is not available, poll the condition with a bounded timeout (`wait_for(..., timeout=5.0)`) rather than `time.sleep(...)`.

## How to Verify

```bash
./scripts/repro-loop.sh "pytest tests/test_payment.py::test_refund_updates_status -q" 50
```

Require `50/50` passes (or `20/20` for slow integration tests) plus a full-file and parallel run.

