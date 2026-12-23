# Terms

A system that holds several people, several devices and several accounts at once needs
words that do not move under it. These are the words `tanah/model.py` uses, and this file
is what each one means there. When the model and this file disagree, one of them is wrong
and the fix is a commit, not a footnote.

## person

A human principal. In the model a person is a string on an `Open` event; the model does not
say how a person proves that it is them, and it does not pretend to.

A person holds devices and accounts, and the sessions between them are theirs. Nothing in
the model lets one person act inside another person's session.

## device

One machine someone uses: a phone, a laptop, a shared kiosk at a counter. Devices are where
sessions live, and each device is where a focus exists.

The model does not trust devices. It records what a device is showing, not whether the
device may be believed. A device that has been stolen is a revocation problem, not a
property the model can check.

## account

A name under which some service holds state: a mailbox, a work identity, a bank account, a
game save. An account is not a person. One person can hold several accounts, and an account
can be held by several people; the model already allows the second (two `Open` events on one
account from different people) even though nothing yet decides who may do it.

## session

One person, signed into one account, on one device, from one step in the log to another.

A session is the unit of permission, of revocation and, later, of expiry. Two sessions on
one account are two different things, even on the same device, and a request that cannot
tell them apart is refused rather than guessed.

```
Open("s1", "irvan", "phone", "mail")
```

That is the whole record: the session id, the person, the device and the account. It is
opened at step 1 and has no end until an event ends it.

## focus

A device shows at most one of its live sessions at a time. The model calls that the focused
session, and it is set by a `Focus` event.

Focus is a display fact, not a permission. It decides one thing only: what an action made
on the device itself, by the person looking at it, answers to. It never decides what a
request arriving from somewhere else answers to.

## overlap

An account with more than one live session.

Overlap is the ordinary state of a person with a phone and a laptop, and it is the state a
family, an office or a shared kiosk produces all day. The model reports overlap
(`overlaps()`) and keeps both sessions live. It never merges them, hides one, or picks a
winner to make the state look tidy.

## same time

The model has no clock. Every event takes the next step number, and a session occupies the
half-open interval `[opened_at, closed_at)`; an open session has no end. Two sessions are
concurrent when those intervals share a step, which is what `concurrent()` answers.

Three consequences worth stating plainly:

- Two devices signed into one account are concurrent even when nobody is typing on either.
- A session revoked at step 7 and another opened at step 7 are not concurrent: the first
  ends exactly where the second begins.
- Wall-clock time, timezones and clock skew are out of scope. They become someone's problem
  the moment the model is attached to real machines, which is the expiry issue, not this
  one.

## what a request resolves to

A request is answered by a session or refused. There are two ways in, and they differ on
purpose.

- **On the device** (`resolve_interactive`): the focused session answers, because the person
  looking at the screen is the one asking. A device showing nothing has no answer.
- **From anywhere else** (`resolve_background`): the request names an account, and exactly
  one live session on that device may hold it. If the account is left out and the device
  holds two live sessions, the model refuses with `Ambiguous` and names the candidates. It
  does not take the focused one, the newest one, or the first one it finds.

The second rule is the point of the model. Picking a plausible session is how a background
job writes into the wrong account, and a wrong write is not something a person notices in
time.

A closed session never answers, on either path.

## what the model refuses

- `UnknownSession`: a session id that was never opened.
- `SessionClosed`: a session that exists and has ended.
- `WrongDevice`: a focus aimed at a session on another device.
- `NoSession`: nothing live can answer.
- `Ambiguous`: more than one live session could answer, so none does.
- `ModelError`: a session id opened twice, an event that is not an event of this model, and
  the base of everything above.

## what it leaves out

Each of these is an open issue, and none of them is solved by the model:

- how a person proves who they are at `Open`;
- where each session's secrets live, and what one compromised account exposes;
- delivering a revocation to a device that is offline when it happens;
- expiry and idle timeout, which need a clock the model does not have;
- ordering two live sessions' writes to one account;
- the isolation boundary itself: what two accounts on one device must not share;
- persistence, so a session survives a restart.

## where the kernel line falls

A kernel would have to provide the part that cannot be done above it: tasks or processes, an
address space per protection domain, a way to send a message across that boundary, and one
primitive it can refuse to violate, whether that is a capability, an identity, or a tagged
region of memory.

Everything in this file sits above that line: people, accounts, sessions, focus and
revocation are policy and bookkeeping over whatever the kernel can enforce. What the
smallest kernel must actually provide, and what tanah refuses to be, are the last two
issues on the roadmap.
