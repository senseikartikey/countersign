# M5: the console and the public site

## What it does
- **Console** (`make start`, http://localhost:3100/console): the queue, and for each incident the alert, the agent's steps, the patch, the numbers
  before and after, every check, and Approve or Refuse.
- **Public site** (`make site`): the same components, reading recorded cases from `console/data/`. The visitor signs first and sees the truth after.

```
browser ─► Next.js on this Mac ─► control plane (Java) ─► Postgres, Temporal
            holds the session        decides who may do what
```

## Choices worth defending
- **Two builds, one codebase.** Console pages are named `*.console.tsx`. The public build does not know that extension, so it cannot contain
  them. It is static files with no server, so there is nothing to attack and nothing to pay for.
- **The browser never holds the password.** It gets a random id in a cookie that scripts cannot read. The Next.js process keeps the login and
  forwards only three paths to the control plane.
- **The screen decides nothing.** Hiding a button is a courtesy. The API checks the role, and the database refuses self-approval.
- **Approve sends the binding.** That is the hash of the exact verdict on the screen. If anything moved while the person was reading, the answer
  is 409 and they have to look again.
- **Asking every two seconds instead of a live stream.** One person, one local page. A stream would add reconnecting and ordering to get wrong.
  This differs from the plan.
- **Text from the agent is only ever shown as text.** Its words can come from data that someone else controls.

## Questions to expect
**What about cross-site requests?** The cookie is `SameSite=Strict`. Another port on localhost counts as the same site, so the
route also compares the `Origin` header.

**Sessions in memory?** Yes: restarting signs people out. Real use would have the organisation's sign-in in front, and the control plane would check
its tokens instead of passwords.

**Why does the public site not run the real system?** A server would cost money, and a visitor learns more from a recorded case with the truth
attached than from a live one without it.

**How do you know the recordings are not hand-picked?** Until the full run is published, the site shows all eight runs of gpt-oss:20b from the
model comparison, five of them wrong.
