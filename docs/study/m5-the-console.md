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

**How do you know the recordings are not hand-picked?** A fixed rule picks them: the first run of the first history for each kind of fault. That gives eleven cases, and
the model got three right. Every other run is in `docs/results/agent-gpt-oss-20b.jsonl`.

**Did the verifier stop all the wrong answers?** It called none of the 38 proven. But it refused only 15. The other 23 go to a person with a warning, and
a tired person could approve one. That is why the warning, and not only the verdict, is on the screen where they sign.

**Why a 3D room?** Because "who may touch what" is easier to see than to read. Each part of the system is a thing in a hospital data room: the agent is an
arm that can only reach a glass box with a copy in it, the verifier is a gate, the decision is a desk with an empty chair. Orange is the agent, lime the verifier
and mint the person, on every page and in every diagram. The room is code (`console/scene/room.js`) and is path-traced to pictures ahead of time, so a visitor
downloads no 3D engine and it works without JavaScript. The layout follows congrue.ai, found on One Page Love; the room, words and drawings are ours. The
diagrams are drawn with Archify from `console/diagrams/*.json`.

**Can the home page quote something the model never said?** No. The build looks each quote up in the recording and fails if it is not there.
