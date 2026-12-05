# 02 — Month-End Time Bug (Illustrative Example, JS / Vitest)

> **Note:** This is an **illustrative example** showing the failure pattern and fix structure—not a link to an external PR.

- **Archetype:** Time / Timezone / Clock (`references/archetypes.md` #1)
- **Fix patterns:** `references/fix-patterns.md` #2, #12, #13

## Failure Pattern

A test uses `new Date()` (wall-clock time) and adds 1 month or 30 days. It passes most of the year and fails on the 31st of a month or across DST/UTC midnight boundaries.

### Before

```ts
it("sets invoice due date to next month", () => {
  const invoice = createInvoice({ amount: 100 }); // calls new Date() internally
  const expected = new Date();
  expected.setMonth(expected.getMonth() + 1); // overflows on Jan 31 -> Mar 2/3
  expect(invoice.dueDate.getMonth()).toBe(expected.getMonth());
});
```

### After

```ts
it("sets invoice due date from a pinned UTC clock", () => {
  const clock = () => new Date("2026-01-15T12:00:00Z");
  const invoice = createInvoice({ amount: 100, now: clock });
  expect(invoice.dueDate.toISOString()).toBe("2026-02-14T12:00:00.000Z");
});

it("handles month-end edge case (Jan 31)", () => {
  const clock = () => new Date("2026-01-31T12:00:00Z");
  const invoice = createInvoice({ amount: 100, now: clock });
  expect(invoice.dueDate.toISOString()).toBe("2026-03-02T12:00:00.000Z");
});
```

## How to Verify

```bash
TZ=Pacific/Kiritimati ./scripts/repro-loop.sh "npx vitest run tests/invoice.test.ts" 20
TZ=UTC ./scripts/repro-loop.sh "npx vitest run tests/invoice.test.ts" 20
```

