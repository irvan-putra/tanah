"""What the model must say, including the cases where it must refuse."""

import itertools
import unittest

from tanah.model import (
    Ambiguous,
    Focus,
    ModelError,
    NoSession,
    Open,
    Overlap,
    Resolution,
    Revoke,
    RevokeAccount,
    SessionClosed,
    Tenancy,
    UnknownSession,
    WrongDevice,
    concurrent,
    overlaps,
    resolve_background,
    resolve_interactive,
)


def signed_in(*events: object) -> Tenancy:
    tenancy = Tenancy()
    for event in events:
        tenancy.apply(event)
    return tenancy


class OneAccountOneDevice(unittest.TestCase):
    def test_the_focused_session_answers_the_device(self) -> None:
        tenancy = signed_in(
            Open("s1", "irvan", "phone", "mail"),
            Focus("phone", "s1"),
        )
        state = tenancy.state
        answer = Resolution("s1", "irvan", "phone", "mail")
        self.assertEqual(resolve_interactive(state, "phone"), answer)
        self.assertEqual(resolve_background(state, "phone", "mail"), answer)
        self.assertEqual(overlaps(state), ())

    def test_a_device_showing_nothing_answers_nothing(self) -> None:
        tenancy = signed_in(Open("s1", "irvan", "phone", "mail"))
        with self.assertRaises(NoSession):
            resolve_interactive(tenancy.state, "phone")


class TwoDevicesOneAccount(unittest.TestCase):
    def test_both_devices_stay_live_and_the_overlap_is_reported(self) -> None:
        tenancy = signed_in(
            Open("s1", "irvan", "phone", "mail"),
            Open("s2", "irvan", "laptop", "mail"),
            Focus("phone", "s1"),
            Focus("laptop", "s2"),
        )
        state = tenancy.state
        self.assertEqual(resolve_interactive(state, "phone").session, "s1")
        self.assertEqual(resolve_interactive(state, "laptop").session, "s2")
        self.assertEqual(
            overlaps(state),
            (Overlap("mail", ("s1", "s2"), ("laptop", "phone")),),
        )
        self.assertTrue(concurrent(state, "s1", "s2"))

    def test_revoking_one_device_leaves_the_account_live_on_the_other(self) -> None:
        tenancy = signed_in(
            Open("s1", "irvan", "phone", "mail"),
            Open("s2", "irvan", "laptop", "mail"),
            Focus("phone", "s1"),
            Focus("laptop", "s2"),
            Revoke("s1"),
        )
        state = tenancy.state
        self.assertEqual(resolve_interactive(state, "laptop").session, "s2")
        with self.assertRaises(NoSession):
            resolve_interactive(state, "phone")
        self.assertEqual(overlaps(state), ())
        self.assertEqual(state.sessions["s1"].closed_by, "revoke")
        self.assertIsNone(state.sessions["s2"].closed_at)
        self.assertTrue(concurrent(state, "s1", "s2"))

    def test_revoking_the_account_closes_every_device(self) -> None:
        tenancy = signed_in(
            Open("s1", "irvan", "phone", "mail"),
            Open("s2", "irvan", "laptop", "mail"),
            Open("s3", "irvan", "phone", "work"),
            Focus("phone", "s3"),
            RevokeAccount("mail"),
        )
        state = tenancy.state
        self.assertEqual(state.sessions["s1"].closed_by, "revoke-account")
        self.assertEqual(state.sessions["s2"].closed_by, "revoke-account")
        self.assertTrue(state.sessions["s3"].live)
        self.assertEqual(resolve_interactive(state, "phone").session, "s3")
        self.assertEqual(overlaps(state), ())

    def test_sessions_that_never_shared_a_step_are_not_concurrent(self) -> None:
        tenancy = signed_in(
            Open("s1", "irvan", "phone", "mail"),
            Revoke("s1"),
            Open("s2", "irvan", "phone", "mail"),
        )
        state = tenancy.state
        self.assertFalse(concurrent(state, "s1", "s2"))
        self.assertEqual(overlaps(state), ())


class TwoAccountsOnOneDevice(unittest.TestCase):
    def test_a_request_without_an_account_is_ambiguous(self) -> None:
        tenancy = signed_in(
            Open("s1", "irvan", "phone", "mail"),
            Open("s2", "irvan", "phone", "work"),
            Focus("phone", "s1"),
        )
        with self.assertRaises(Ambiguous) as raised:
            resolve_background(tenancy.state, "phone")
        self.assertEqual(raised.exception.candidates, ("s1", "s2"))
        self.assertIsNone(raised.exception.account)
        self.assertEqual(raised.exception.device, "phone")

    def test_a_request_that_names_the_account_resolves(self) -> None:
        tenancy = signed_in(
            Open("s1", "irvan", "phone", "mail"),
            Open("s2", "irvan", "phone", "work"),
            Focus("phone", "s2"),
        )
        self.assertEqual(resolve_background(tenancy.state, "phone", "mail").session, "s1")
        self.assertEqual(resolve_interactive(tenancy.state, "phone").session, "s2")

    def test_two_sessions_of_one_account_on_one_device_are_ambiguous(self) -> None:
        tenancy = signed_in(
            Open("s1", "irvan", "phone", "mail"),
            Open("s2", "irvan", "phone", "mail"),
        )
        with self.assertRaises(Ambiguous) as raised:
            resolve_background(tenancy.state, "phone", "mail")
        self.assertEqual(raised.exception.account, "mail")

    def test_a_device_with_nothing_live_answers_nothing(self) -> None:
        tenancy = signed_in(Open("s1", "irvan", "phone", "mail"), Revoke("s1"))
        with self.assertRaises(NoSession):
            resolve_background(tenancy.state, "phone")
        with self.assertRaises(NoSession):
            resolve_background(tenancy.state, "phone", "mail")
        with self.assertRaises(NoSession):
            resolve_background(tenancy.state, "laptop", "mail")


class Refusals(unittest.TestCase):
    def test_focus_cannot_cross_devices(self) -> None:
        tenancy = signed_in(Open("s1", "irvan", "phone", "mail"))
        with self.assertRaises(WrongDevice):
            tenancy.apply(Focus("laptop", "s1"))

    def test_focus_on_an_unknown_session_is_refused(self) -> None:
        tenancy = Tenancy()
        with self.assertRaises(UnknownSession):
            tenancy.apply(Focus("phone", "s1"))

    def test_focus_on_a_closed_session_is_refused(self) -> None:
        tenancy = signed_in(Open("s1", "irvan", "phone", "mail"), Revoke("s1"))
        with self.assertRaises(SessionClosed):
            tenancy.apply(Focus("phone", "s1"))

    def test_revoking_twice_is_refused(self) -> None:
        tenancy = signed_in(Open("s1", "irvan", "phone", "mail"), Revoke("s1"))
        with self.assertRaises(SessionClosed):
            tenancy.apply(Revoke("s1"))

    def test_revoking_an_unknown_session_is_refused(self) -> None:
        with self.assertRaises(UnknownSession):
            Tenancy().apply(Revoke("s9"))

    def test_revoking_an_account_with_nothing_live_is_refused(self) -> None:
        with self.assertRaises(NoSession):
            Tenancy().apply(RevokeAccount("mail"))

    def test_a_session_id_is_opened_once(self) -> None:
        tenancy = signed_in(Open("s1", "irvan", "phone", "mail"))
        with self.assertRaises(ModelError):
            tenancy.apply(Open("s1", "irvan", "laptop", "work"))

    def test_an_event_of_another_model_is_refused(self) -> None:
        with self.assertRaises(ModelError):
            Tenancy().apply("open s1")


class History(unittest.TestCase):
    def test_every_step_is_kept(self) -> None:
        tenancy = signed_in(
            Open("s1", "irvan", "phone", "mail"),
            Focus("phone", "s1"),
            Revoke("s1"),
        )
        self.assertEqual(len(tenancy.history), 4)
        self.assertEqual(tenancy.state_at(0).seq, 0)
        self.assertEqual(tenancy.state_at(0).sessions, {})
        self.assertEqual(tenancy.state_at(1).sessions["s1"].opened_at, 1)
        self.assertEqual(tenancy.state_at(2).focus["phone"], "s1")
        self.assertIsNone(tenancy.state_at(2).sessions["s1"].closed_at)
        self.assertEqual(tenancy.state_at(3).sessions["s1"].closed_at, 3)

    def test_a_step_outside_the_log_is_refused(self) -> None:
        tenancy = Tenancy()
        with self.assertRaises(IndexError):
            tenancy.state_at(-1)
        with self.assertRaises(IndexError):
            tenancy.state_at(1)


class EveryStateKeepsTheModelHonest(unittest.TestCase):
    """Walk every event sequence of length three and check the rules on each state."""

    OPEN = (
        Open("s1", "irvan", "phone", "mail"),
        Open("s1", "irvan", "laptop", "mail"),
        Open("s2", "irvan", "phone", "mail"),
        Open("s2", "irvan", "phone", "work"),
    )
    EVENTS = OPEN + (
        Focus("phone", "s1"),
        Focus("laptop", "s1"),
        Focus("phone", "s2"),
        Focus("laptop", "s2"),
        Revoke("s1"),
        Revoke("s2"),
        RevokeAccount("mail"),
        RevokeAccount("work"),
    )

    def test_no_state_lets_a_closed_session_answer(self) -> None:
        states = 0
        for length in range(4):
            for sequence in itertools.product(self.EVENTS, repeat=length):
                tenancy = Tenancy()
                for event in sequence:
                    try:
                        tenancy.apply(event)
                    except ModelError:
                        continue
                state = tenancy.state
                states += 1
                self.check_state(state)
        self.assertEqual(states, 1 + 12 + 144 + 1728)

    def check_state(self, state) -> None:
        live = {s.id: s for s in state.sessions.values() if s.live}
        for session in state.sessions.values():
            if session.live:
                self.check_live(state, session)
            else:
                self.check_closed(state, session)
        reported = {overlap.account: overlap for overlap in overlaps(state)}
        accounts = {}
        for session in live.values():
            accounts.setdefault(session.account, []).append(session.id)
        self.assertEqual(set(reported), {a for a, ids in accounts.items() if len(ids) > 1})
        for account, ids in accounts.items():
            if account in reported:
                self.assertEqual(reported[account].sessions, tuple(sorted(ids)))
        for device, session_id in state.focus.items():
            self.assertIn(session_id, live)
            self.assertEqual(live[session_id].device, device)

    def check_live(self, state, session) -> None:
        try:
            answer = resolve_background(state, session.device, session.account)
        except Ambiguous as refused:
            self.assertIn(session.id, refused.candidates)
        else:
            self.assertEqual(answer.device, session.device)
            self.assertEqual(answer.account, session.account)
            self.assertTrue(state.sessions[answer.session].live)

    def check_closed(self, state, session) -> None:
        try:
            answer = resolve_background(state, session.device, session.account)
        except NoSession:
            return
        self.assertNotEqual(answer.session, session.id)
        self.assertTrue(state.sessions[answer.session].live)
