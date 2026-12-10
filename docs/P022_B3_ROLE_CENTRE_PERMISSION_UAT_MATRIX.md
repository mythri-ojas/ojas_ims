# P022-B3 Role and Centre Permission UAT Matrix

Source: `common.permissions` and Centre membership helpers. No permission expansion.

| Capability | Director | Admin | Manager | Finance | Counsellor |
| --- | :---: | :---: | :---: | :---: | :---: |
| View expenses / categories | Y | Y | Y | Y | N |
| Manage expense categories | Y | Y | N | N | N |
| Create / submit expenses | Y | Y | Y | Y | N |
| Edit own draft | Y | Y | Y | Y | N |
| Edit any draft | Y | Y | N | N | N |
| Approve / reject / cancel approved | Y | Y | N | N | N |
| Record expense payments | Y | Y | N | Y | N |
| Reverse expense payments | Y | N | N | N | N |
| Create / generate recurring | Y | Y | Y | Y | N |
| Pause / resume / skip / revise recurring | Y | Y | N | N | N |
| View faculty compensation | Y | Y | Y | Y | N |
| Manage agreements | Y | Y | Y | N | N |
| Draft / submit entitlements | Y | Y | Y | Y | N |
| Approve / reject / cancel entitlements | Y | Y | N | N | N |
| Record faculty payouts | Y | Y | N | Y | N |
| Reverse faculty payouts | Y | N | N | N | N |
| Backdate faculty payouts | Y | Y | N | N | N |

Centre rules verified: Director and Admin have organization-wide Centre access by role. Other roles require active membership. Finance scoped to Centre A cannot retrieve Centre B expenses. Multi-Centre membership sees both authorized Centres. No active membership returns an empty scoped set. Revoked membership loses Centre access. Inactive Centre creation is rejected. Direct URL access to another Centre returns 403 or 404. `is_staff` is not an implicit global grant.

Technical status: PASS. Human review: PENDING HUMAN REVIEW.
