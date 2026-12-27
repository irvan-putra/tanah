# tanah

The smallest system that can hold several people, several devices and several accounts at
once, while they are all in use.

The question: what is the least a machine has to do before a phone, a laptop and a shared
kiosk can be signed into the same accounts, by different people, at the same time, without
any of them quietly acting as one of the others?

Nothing here is a kernel. There is no boot, no image, no process table. What exists is a
written model of the tenancy and session semantics, a design note that fixes the words, and
a roadmap of what has to be decided before any of it could be built.

## What tanah is not

- Not a Linux distribution, and not a fork of one.
- Not a container runtime, a hypervisor or a browser sandbox.
- Not an account system for one product: accounts here are the thing being held, not the
  thing being sold.
- Not a claim that a smaller kernel is easy, or that this one exists.

## What is here

- `tanah/model.py`: the model. Sessions, focus, overlap, revocation, and what a request is
  allowed to resolve to. Standard library only, no I/O, no clock, no network.
- `docs/terms.md`: the terms the model uses, precisely: person, device, account, session,
  focus, overlap, and what "same time" means for each.
- `tests/`: what the model must say, including every case where it must refuse.
- `tools/check.sh`: every check, in one command.

The research note that works the question through, and where the kernel line actually falls,
is on Kaji: [The smallest kernel, and what carries people and accounts](https://vanipy.com/kaji/smallest-multi-user-kernel/).

The model is a model. It proves what the rules say about a written log of events. It does
not prove anything about memory protection, scheduling, drivers or a real device.

## What the model says

- A session is one person, signed into one account, on one device, from one step in the log
  to another. It is the unit of revocation.
- A device shows one of its live sessions at a time, and an action made on the device itself
  answers to that session.
- A request arriving without a screen must name the account, or there must be exactly one
  live session that fits. Two candidates and the model refuses: it does not pick the
  focused one, the newest one, or the first one.
- Two devices on one account are normal. The model reports the overlap and keeps both
  sessions live.
- Revoking a session ends that session only. Ending every session of an account is a
  separate event, on every device.
- A closed session never answers again, and the log keeps every step, so what a request
  would have resolved to before a revocation is still answerable.

## Checks

One command, no dependencies beyond a shell and python3:

```sh
sh tools/check.sh
```

It runs the tests under the standard library's own tracer and fails if any line of this
repository's Python was not executed. The tests include an exhaustive walk of every event
sequence of length three over the model's events, checking the rules on every state it
reaches: no closed session answers, a live session's account and device are the ones it was
opened with, and the reported overlaps are exactly the accounts with more than one live
session.
The same command is what CI runs. No check reaches the network or any other project's site.

## Roadmap

Open:

Tenancy and the session model first:

- [Persist the session log and replay it on start](https://github.com/irvan-putra/tanah/issues/2)
- [Say who may open a session](https://github.com/irvan-putra/tanah/issues/3)
- [Decide who holds an account](https://github.com/irvan-putra/tanah/issues/4)
- [Deliver a revocation to a device that is offline](https://github.com/irvan-putra/tanah/issues/5)
- [Expiry and idle timeout, and the clock they need](https://github.com/irvan-putra/tanah/issues/6)
- [Order two live sessions writing to one account](https://github.com/irvan-putra/tanah/issues/7)

Then the isolation boundary:

- [Draw the isolation boundary](https://github.com/irvan-putra/tanah/issues/8)
- [Put each session's secrets behind the boundary](https://github.com/irvan-putra/tanah/issues/9)

Then what a smallest kernel would have to provide, and what tanah refuses to be:

- [Write down what the smallest kernel must provide](https://github.com/irvan-putra/tanah/issues/10)
- [Keep tanah out of the things it says it is not](https://github.com/irvan-putra/tanah/issues/11)
- [Mutation testing: mutmut, the gate and the first measurement](https://github.com/irvan-putra/tanah/issues/12)

Each issue says what has to be decided and what closing it means. None of them is built.

## Licence

AGPL-3.0. See [LICENSE](LICENSE).

---

Built with AI assistance. Not everything by Irvan.
