import unittest

from duel import (
    ALL_KEYS, COOP, DRAW, HIT_SCORE, MISS_PENALTY, P1, P1_KEYS, P2, P2_KEYS,
    PLAYERS, VERSUS, DuelSession, owner,
)
from piano import KEYS


class ZoneTests(unittest.TestCase):
    def test_zones_do_not_overlap(self):
        self.assertEqual(P1_KEYS & P2_KEYS, frozenset())

    def test_zones_cover_all_26_white_keys(self):
        self.assertEqual(len(KEYS), 26)
        self.assertEqual(len(set(KEYS)), 26)
        self.assertEqual(P1_KEYS | P2_KEYS, set(KEYS))
        self.assertEqual(ALL_KEYS, set(KEYS))
        self.assertEqual(len(P1_KEYS) + len(P2_KEYS), 26)

    def test_zone_rows_match_the_split(self):
        self.assertEqual(P1_KEYS, frozenset("ZXCVB" + "ASDFG" + "QWERT"))
        self.assertEqual(P2_KEYS, frozenset("NM" + "HJKL" + "YUIOP"))
        self.assertEqual(len(P1_KEYS), 15)
        self.assertEqual(len(P2_KEYS), 11)

    def test_owner_routes_every_key(self):
        for key in KEYS:
            with self.subTest(key=key):
                self.assertEqual(owner(key), P1 if key in P1_KEYS else P2)
        self.assertEqual(owner("Q"), P1)
        self.assertEqual(owner("T"), P1)
        self.assertEqual(owner("Y"), P2)
        self.assertEqual(owner("N"), P2)
        self.assertEqual(owner("z"), P1)
        self.assertEqual(owner("n"), P2)
        self.assertEqual(DuelSession(VERSUS).owner("G"), P1)
        self.assertEqual(DuelSession(COOP).owner("p"), P2)

    def test_unknown_key_raises_value_error(self):
        session = DuelSession(VERSUS)
        for key in ("1", ";", "ZA", "", " ", "é", "ı", None, 5, ["Z"]):
            with self.subTest(key=key):
                with self.assertRaises(ValueError):
                    owner(key)
                with self.assertRaises(ValueError):
                    session.owner(key)


class InputTests(unittest.TestCase):
    def test_unknown_player_raises_value_error(self):
        session = DuelSession(VERSUS)
        for player in ("p3", "P1", "p1 ", "", None, 1, True, [], {}):
            with self.subTest(player=player):
                with self.assertRaises(ValueError):
                    session.record_hit(player)
                with self.assertRaises(ValueError):
                    session.record_miss(player)
                with self.assertRaises(ValueError):
                    session.stats(player)
                with self.assertRaises(ValueError):
                    session.claim_step(0, player)
        summary = session.summary()
        self.assertEqual(summary[P1]["attempts"], 0)
        self.assertEqual(summary[P2]["attempts"], 0)

    def test_unknown_mode_raises_value_error(self):
        for mode in ("duet", "COOP", "", None, 1, []):
            with self.subTest(mode=mode):
                with self.assertRaises(ValueError):
                    DuelSession(mode)


class VersusTests(unittest.TestCase):
    def test_hits_and_misses_score_each_player_separately(self):
        session = DuelSession(VERSUS)
        session.record_hit(P1)
        session.record_hit(P1)
        session.record_miss(P1)
        session.record_hit(P2)

        p1 = session.stats(P1)
        self.assertEqual(p1["score"], 2 * HIT_SCORE - MISS_PENALTY)
        self.assertEqual((p1["hits"], p1["misses"], p1["attempts"]), (2, 1, 3))
        self.assertAlmostEqual(p1["accuracy"], 200.0 / 3)
        self.assertEqual((p1["combo"], p1["max_combo"]), (0, 2))

        p2 = session.stats(P2)
        self.assertEqual(p2["score"], HIT_SCORE)
        self.assertEqual((p2["hits"], p2["misses"], p2["attempts"]), (1, 0, 1))
        self.assertAlmostEqual(p2["accuracy"], 100.0)
        self.assertEqual((p2["combo"], p2["max_combo"]), (1, 1))

    def test_miss_breaks_combo_but_keeps_max_combo(self):
        session = DuelSession(VERSUS)
        for _ in range(4):
            session.record_hit(P2)
        session.record_miss(P2)
        self.assertEqual(session.stats(P2)["combo"], 0)
        self.assertEqual(session.stats(P2)["max_combo"], 4)

        session.record_hit(P2)
        session.record_hit(P2)
        stats = session.stats(P2)
        self.assertEqual((stats["combo"], stats["max_combo"]), (2, 4))
        self.assertEqual(stats["score"], 6 * HIT_SCORE - MISS_PENALTY)
        self.assertAlmostEqual(stats["accuracy"], 600.0 / 7)

    def test_score_can_go_below_zero(self):
        session = DuelSession(VERSUS)
        session.record_miss(P1)
        session.record_miss(P1)
        stats = session.stats(P1)
        self.assertEqual(stats["score"], -2 * MISS_PENALTY)
        self.assertEqual(stats["accuracy"], 0.0)

    def test_summary_names_the_winner(self):
        session = DuelSession(VERSUS)
        session.record_hit(P1)
        session.record_hit(P1)
        session.record_miss(P2)
        summary = session.summary()
        self.assertEqual(set(summary), {"mode", P1, P2, "winner"})
        self.assertEqual(summary["mode"], VERSUS)
        self.assertEqual(summary["winner"], P1)
        self.assertEqual(summary[P1]["score"], 2 * HIT_SCORE)
        self.assertEqual(summary[P2]["score"], -MISS_PENALTY)

        for _ in range(4):
            session.record_hit(P2)
        self.assertEqual(session.summary()["winner"], P2)

    def test_equal_scores_are_a_draw(self):
        session = DuelSession(VERSUS)
        self.assertEqual(session.summary()["winner"], DRAW)

        session.record_hit(P1)
        session.record_miss(P1)
        for _ in range(2):
            session.record_hit(P2)
        for _ in range(3):
            session.record_miss(P2)
        summary = session.summary()
        self.assertEqual(summary[P1]["score"], HIT_SCORE - MISS_PENALTY)
        self.assertEqual(summary[P2]["score"], 2 * HIT_SCORE - 3 * MISS_PENALTY)
        self.assertEqual(summary[P1]["score"], summary[P2]["score"])
        self.assertEqual(summary["winner"], DRAW)

    def test_claim_step_awards_the_step_to_the_first_player(self):
        session = DuelSession(VERSUS)
        self.assertTrue(session.claim_step(0, P2))
        self.assertFalse(session.claim_step(0, P1))
        self.assertTrue(session.claim_step(1, P1))
        self.assertFalse(session.claim_step(1, P2))
        self.assertTrue(session.claim_step(2, P1))

        p1 = session.stats(P1)
        p2 = session.stats(P2)
        self.assertEqual((p1["hits"], p1["score"], p1["max_combo"]), (2, 2 * HIT_SCORE, 2))
        self.assertEqual((p2["hits"], p2["score"], p2["max_combo"]), (1, HIT_SCORE, 1))

        # Looping back to an earlier step is a new race.
        self.assertTrue(session.claim_step(0, P2))
        self.assertEqual(session.stats(P2)["hits"], 2)

        session.reset()
        self.assertTrue(session.claim_step(0, P1))
        self.assertEqual(session.stats(P1)["hits"], 1)

    def test_claim_step_rejects_bad_steps_and_coop(self):
        session = DuelSession(VERSUS)
        for step in (-1, 1.0, "0", None, True):
            with self.subTest(step=step):
                with self.assertRaises(ValueError):
                    session.claim_step(step, P1)
        self.assertEqual(session.stats(P1)["attempts"], 0)
        with self.assertRaises(ValueError):
            DuelSession(COOP).claim_step(0, P1)


class CoopTests(unittest.TestCase):
    def test_total_score_adds_both_players(self):
        session = DuelSession(COOP)
        session.record_hit(P1)
        session.record_hit(P1)
        session.record_miss(P1)
        session.record_hit(P2)
        summary = session.summary()
        self.assertEqual(
            set(summary),
            {"mode", P1, P2, "total_score", "team_combo", "team_max_combo", "synergy"},
        )
        self.assertEqual(summary["mode"], COOP)
        self.assertEqual(summary["total_score"], 3 * HIT_SCORE - MISS_PENALTY)
        self.assertEqual(
            summary["total_score"], summary[P1]["score"] + summary[P2]["score"]
        )

    def test_synergy_is_team_accuracy_once_both_players_hit(self):
        session = DuelSession(COOP)
        session.record_hit(P1)
        session.record_hit(P1)
        session.record_hit(P2)
        self.assertAlmostEqual(session.summary()["synergy"], 100.0)

        session.record_miss(P2)
        self.assertAlmostEqual(session.summary()["synergy"], 75.0)

        session.record_miss(P1)
        self.assertAlmostEqual(session.summary()["synergy"], 60.0)

    def test_synergy_is_zero_until_both_players_land_a_hit(self):
        session = DuelSession(COOP)
        self.assertEqual(session.summary()["synergy"], 0.0)

        session.record_hit(P1)
        session.record_hit(P1)
        self.assertEqual(session.summary()["synergy"], 0.0)

        session.record_miss(P2)
        self.assertEqual(session.summary()["synergy"], 0.0)

        session.record_hit(P2)
        self.assertAlmostEqual(session.summary()["synergy"], 75.0)

    def test_any_miss_breaks_the_team_combo_only(self):
        session = DuelSession(COOP)
        session.record_hit(P1)
        session.record_hit(P2)
        session.record_hit(P1)
        summary = session.summary()
        self.assertEqual((summary["team_combo"], summary["team_max_combo"]), (3, 3))

        session.record_miss(P2)
        summary = session.summary()
        self.assertEqual((summary["team_combo"], summary["team_max_combo"]), (0, 3))
        self.assertEqual(summary[P1]["combo"], 2)
        self.assertEqual(summary[P2]["combo"], 0)

        session.record_hit(P2)
        summary = session.summary()
        self.assertEqual((summary["team_combo"], summary["team_max_combo"]), (1, 3))


class SessionTests(unittest.TestCase):
    def test_mode_is_kept(self):
        self.assertEqual(DuelSession(COOP).mode, COOP)
        self.assertEqual(DuelSession(VERSUS).mode, VERSUS)

    def test_stats_and_summary_are_snapshots(self):
        session = DuelSession(VERSUS)
        session.record_hit(P1)
        stats = session.stats(P1)
        summary = session.summary()
        stats["score"] = 999
        summary[P1]["hits"] = 999
        summary["winner"] = P2

        session.record_hit(P1)
        self.assertEqual(session.stats(P1)["score"], 2 * HIT_SCORE)
        self.assertEqual(session.summary()[P1]["hits"], 2)
        self.assertEqual(session.summary()["winner"], P1)

    def test_reset_clears_everything(self):
        for mode in (COOP, VERSUS):
            with self.subTest(mode=mode):
                session = DuelSession(mode)
                session.record_hit(P1)
                session.record_hit(P2)
                session.record_miss(P2)
                session.reset()
                summary = session.summary()
                self.assertEqual(summary["mode"], mode)
                for player in PLAYERS:
                    self.assertEqual(
                        summary[player],
                        {
                            "score": 0, "hits": 0, "misses": 0, "attempts": 0,
                            "accuracy": 0.0, "combo": 0, "max_combo": 0,
                        },
                    )
                if mode == COOP:
                    self.assertEqual(summary["total_score"], 0)
                    self.assertEqual(summary["team_combo"], 0)
                    self.assertEqual(summary["team_max_combo"], 0)
                    self.assertEqual(summary["synergy"], 0.0)
                else:
                    self.assertEqual(summary["winner"], DRAW)


if __name__ == "__main__":
    unittest.main()
