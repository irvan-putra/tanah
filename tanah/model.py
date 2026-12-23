"""Who is signed in where, and what a request is allowed to resolve to.

This is a model, not a kernel. It has no processes, no address spaces and no
scheduler. It keeps the events a multi-tenant system would have to keep, and
answers what state those events leave behind: which sessions are live, which
one a device is showing, which accounts are in use from more than one device at
once, and what a request may resolve to.

The terms are defined in docs/terms.md.
"""

from dataclasses import dataclass, replace
from types import MappingProxyType
from typing import Dict, List, Mapping, Optional, Tuple

_NEVER = float("inf")


class ModelError(Exception):
    """The model refused an event or a request."""


class UnknownSession(ModelError):
    """No session with that id was ever opened."""


class SessionClosed(ModelError):
    """The session exists and is already closed."""


class WrongDevice(ModelError):
    """The session belongs to another device."""


class NoSession(ModelError):
    """Nothing live can answer this request."""


class Ambiguous(ModelError):
    """More than one live session could answer, so none of them does."""

    def __init__(self, device: str, account: Optional[str], candidates: Tuple[str, ...]) -> None:
        wanted = "any account" if account is None else repr(account)
        super().__init__(
            f"{len(candidates)} live sessions on device {device!r} for {wanted}: "
            f"{', '.join(candidates)}; name the session"
        )
        self.device = device
        self.account = account
        self.candidates = candidates


@dataclass(frozen=True)
class Open:
    """One person signs one account in on one device, which opens a session."""

    session: str
    person: str
    device: str
    account: str


@dataclass(frozen=True)
class Focus:
    """The device brings one of its live sessions to the front."""

    device: str
    session: str


@dataclass(frozen=True)
class Revoke:
    """One session ends, on one device. The account's other sessions stay live."""

    session: str


@dataclass(frozen=True)
class RevokeAccount:
    """Every live session of one account ends, on every device."""

    account: str


@dataclass(frozen=True)
class Session:
    id: str
    person: str
    device: str
    account: str
    opened_at: int
    closed_at: Optional[int] = None
    closed_by: Optional[str] = None

    @property
    def live(self) -> bool:
        return self.closed_at is None


@dataclass(frozen=True)
class State:
    """The state after one event: the sessions so far and what each device shows."""

    seq: int
    sessions: Mapping[str, Session]
    focus: Mapping[str, str]


@dataclass(frozen=True)
class Resolution:
    """The session a request resolved to, and what that session is."""

    session: str
    person: str
    device: str
    account: str


@dataclass(frozen=True)
class Overlap:
    """One account with more than one live session, which is overlap by construction."""

    account: str
    sessions: Tuple[str, ...]
    devices: Tuple[str, ...]


def _live(sessions: Mapping[str, Session], session_id: str) -> Session:
    session = sessions.get(session_id)
    if session is None:
        raise UnknownSession(f"no session {session_id!r}")
    if not session.live:
        raise SessionClosed(f"session {session_id!r} closed at {session.closed_at}")
    return session


def _forget_focus(focus: Dict[str, str], session_id: str) -> None:
    for device, focused in list(focus.items()):
        if focused == session_id:
            del focus[device]


class Tenancy:
    """An event log, and the state after each event."""

    def __init__(self) -> None:
        initial = State(0, MappingProxyType({}), MappingProxyType({}))
        self._state = initial
        self._history: List[State] = [initial]

    @property
    def state(self) -> State:
        return self._state

    @property
    def history(self) -> Tuple[State, ...]:
        return tuple(self._history)

    def state_at(self, step: int) -> State:
        """The state after `step` events; step 0 is before any of them."""
        if step < 0 or step >= len(self._history):
            raise IndexError(f"no state at step {step}; the log holds 0..{len(self._history) - 1}")
        return self._history[step]

    def apply(self, event: object) -> State:
        seq = self._state.seq + 1
        sessions = dict(self._state.sessions)
        focus = dict(self._state.focus)
        if isinstance(event, Open):
            if event.session in sessions:
                raise ModelError(f"session {event.session!r} was already opened")
            sessions[event.session] = Session(
                event.session, event.person, event.device, event.account, seq
            )
        elif isinstance(event, Focus):
            session = _live(sessions, event.session)
            if session.device != event.device:
                raise WrongDevice(
                    f"session {session.id!r} is on device {session.device!r}, not {event.device!r}"
                )
            focus[event.device] = session.id
        elif isinstance(event, Revoke):
            session = _live(sessions, event.session)
            sessions[session.id] = replace(session, closed_at=seq, closed_by="revoke")
            _forget_focus(focus, session.id)
        elif isinstance(event, RevokeAccount):
            live = [s for s in sessions.values() if s.account == event.account and s.live]
            if not live:
                raise NoSession(f"no live session for account {event.account!r}")
            for session in live:
                sessions[session.id] = replace(
                    session, closed_at=seq, closed_by="revoke-account"
                )
                _forget_focus(focus, session.id)
        else:
            raise ModelError(f"not an event of this model: {event!r}")
        self._state = State(seq, MappingProxyType(sessions), MappingProxyType(focus))
        self._history.append(self._state)
        return self._state


def resolve_interactive(state: State, device: str) -> Resolution:
    """A request made on the device itself, answered by the session it is showing."""
    session_id = state.focus.get(device)
    if session_id is None:
        raise NoSession(f"device {device!r} is showing no session")
    session = state.sessions[session_id]
    return Resolution(session.id, session.person, session.device, session.account)


def resolve_background(state: State, device: str, account: Optional[str] = None) -> Resolution:
    """A request that arrives without a screen: it may not guess between sessions."""
    candidates = [
        session
        for session in state.sessions.values()
        if session.device == device
        and session.live
        and (account is None or session.account == account)
    ]
    if not candidates:
        wanted = "any account" if account is None else repr(account)
        raise NoSession(f"device {device!r} has no live session for {wanted}")
    if len(candidates) > 1:
        raise Ambiguous(device, account, tuple(sorted(s.id for s in candidates)))
    session = candidates[0]
    return Resolution(session.id, session.person, session.device, session.account)


def overlaps(state: State) -> Tuple[Overlap, ...]:
    """Every account with more than one live session, newest state only."""
    by_account: Dict[str, List[Session]] = {}
    for session in state.sessions.values():
        if session.live:
            by_account.setdefault(session.account, []).append(session)
    found: List[Overlap] = []
    for account in sorted(by_account):
        live = sorted(by_account[account], key=lambda s: s.id)
        if len(live) > 1:
            found.append(
                Overlap(
                    account,
                    tuple(s.id for s in live),
                    tuple(sorted({s.device for s in live})),
                )
            )
    return tuple(found)


def concurrent(state: State, first: str, second: str) -> bool:
    """Whether two sessions were open at the same time, by the log's own order.

    A session occupies the half-open interval [opened_at, closed_at), and an
    open session has no end. Two sessions are concurrent when those intervals
    share a step. Wall clocks play no part.
    """
    a = state.sessions[first]
    b = state.sessions[second]
    a_end = a.closed_at if a.closed_at is not None else _NEVER
    b_end = b.closed_at if b.closed_at is not None else _NEVER
    return a.opened_at < b_end and b.opened_at < a_end
