# Feature checks

Use the probes that match the project. Record the precise scope of each verdict.

| Promise | Evidence to look for | Edge case |
| --- | --- | --- |
| Save a record | Create a unique synthetic record, reload, and independently read it back through an approved test interface | Invalid input must not leave a record. Browser storage alone cannot establish server persistence |
| Search or filter | Compare matching and excluded IDs against a fixture, then clear the query | No matches, case rules, multiple pages |
| Export | Compare downloaded data to the independently filtered source | Equal totals with swapped IDs, duplicated rows, zero matches |
| Button works | Check a concrete state transition, route or file | Repeat action, disabled or empty state |
| Responsive layout | Check at narrow and desktop widths with the actual controls | Overlap, horizontal overflow, inaccessible navigation |
| Dashboard | Recompute one KPI with the correct time range, denominator and units | Missing days, refunds, excluded statuses |
| Login | Use a provided test account and verify the expected session behaviour | Sign out and confirm the signed-out view |
| Cart | Add a synthetic item, adjust quantity and verify the subtotal | Reload if persistence is promised, remove the item and inspect the empty state |

For a code-only review, name the exact file and symbol. A stub or hardcoded value may be intentional. Check the brief and runtime before calling it a bug. Never exercise real payments or third-party actions to confirm a demo.

For regression tests, preserve the inputs, exact assertion and reproduction command. Run against the original issue before claiming that a new test catches it.
