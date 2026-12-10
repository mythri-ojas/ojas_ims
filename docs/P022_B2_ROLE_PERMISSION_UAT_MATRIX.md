# P022-B2 Role Permission UAT Matrix

Source: `common.permissions` — no permission expansion.

| Capability | Director | Admin | Manager | Finance | Counsellor |
| --- | :---: | :---: | :---: | :---: | :---: |
| Collect payments | Y | Y | N | Y | N |
| Reverse payments | Y | N | N | N | N |
| Request fee change | Y | Y | — | — | Y |
| Approve fee change | Y | Y | N | N | N |
| View/print receipts | Y | Y | view* | Y | view* |
| Configure fee schedules | Y | Y | — | — | Y |
| Resolve schedule review | Y | Y | N | N | N |
| Create/manage fee follow-ups | Y | Y | Y | view* | owner* |
| Decide follow-up closure | Y | Y | Y | N | N |

\* per helper object-scope rules. Technical samples: UAT-PAY-037…040 PASS.
