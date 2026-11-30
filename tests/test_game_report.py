"""0x24FF 결과 보고: 태조왕건은 첫 바이트가 결과가 아니라 'Results:' 글자로 판단한다 (서버 2.3)."""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import dummyserver as ds  # noqa: E402


def body(user, result, gametype="Normal Game", first=1):
    return bytes([first, 1, 0, 0x0A, 0, 0, 0]) + f"ID:{user}\nGameType: {gametype}\nResults:{result}\n\0".encode()


class GameReportTests(unittest.TestCase):
    def test_real_win_packet(self):
        raw = bytes.fromhex("01 01 00 0a 00 00 00 49 44 3a 4e 79 61 69 0a 47 61 6d 65 54 79 70 65 3a 20 4e 6f 72 6d "
                            "61 6c 20 47 61 6d 65 0a 52 65 73 75 6c 74 73 3a 57 69 6e 0a 00")   # 2026-11-29 Nyai
        self.assertEqual(ds.parse_game_report(raw), (1, "Win"))

    def test_loser_first_byte_is_ignored(self):
        self.assertEqual(ds.parse_game_report(body("japanox", "Lose"))[0], 2)
        self.assertEqual(ds.parse_game_report(body("japanox", "Loss"))[0], 2)
        self.assertEqual(ds.parse_game_report(body("a", "Draw"))[0], 3)
        self.assertEqual(ds.parse_game_report(body("a", "Disconnected"))[0], 0)    # Dis
        self.assertEqual(ds.parse_game_report(body("a", "Win", "Ladder Game"))[0], 0x81)
        self.assertEqual(ds.parse_game_report(bytes([2]))[0], 2)                     # 글자 없음 → 첫 바이트

    def test_fix_old_record(self):
        tmp = tempfile.mkdtemp()
        ds.MATCHES_FILE = os.path.join(tmp, "matches.json")
        ds.ACCOUNTS_FILE = os.path.join(tmp, "accounts.json") if hasattr(ds, "ACCOUNTS_FILE") else None
        ds.matches[:] = [{"id": "27e750c75ec14d78", "time": "2026-11-29 21:35:40", "players": ["Nyai", "japanox"],
                          "results": {"japanox": {"code": 1, "at": "x"}, "Nyai": {"code": 1, "at": "y"}}}]
        ds.accounts.clear()
        ds.accounts["japanox"] = {"password": "", "score": 1010, "wins": 1, "losses": 0, "draws": 0, "dis": 0}
        orig = ds.save_accounts
        ds.save_accounts = lambda: None
        try:
            self.assertEqual(ds.apply_result_fixes(), 1)
            self.assertEqual(ds.apply_result_fixes(), 0)                              # 한 번만
        finally:
            ds.save_accounts = orig
        self.assertEqual(ds.matches[0]["results"]["japanox"]["code"], 2)
        self.assertEqual(ds.matches[0]["results"]["Nyai"]["code"], 1)
        a = ds.accounts["japanox"]
        self.assertEqual((a["score"], a["wins"], a["losses"]), (990, 0, 1))
        with open(ds.MATCHES_FILE, encoding="utf-8") as f:
            self.assertEqual(json.load(f)[0]["results"]["japanox"]["code"], 2)


class UserListStatsTests(unittest.TestCase):
    def test_user_record_carries_stats(self):
        """게임 로비에서 이름에 마우스를 올리면 보이는 승전·패전 (예전엔 0 고정)."""
        import struct
        ds.accounts.clear()
        ds.accounts["Nyai"] = {"password": "", "score": 1020, "wins": 3, "losses": 1, "draws": 0, "dis": 0}
        rec = ds.make_channel_user_record({"user_id": "Nyai"})
        score, w, l, d, rate = struct.unpack("<IIIIH", rec[:18])
        self.assertEqual((score, w, l, d, rate), (1020, 3, 1, 0, 750))
        self.assertTrue(rec[18:].startswith(b"Nyai"))
        rec = ds.make_channel_user_record({"user_id": "new"})                    # 처음 보는 계정
        self.assertEqual(struct.unpack("<IIIIH", rec[:18]), (1000, 0, 0, 0, 0))


if __name__ == "__main__":
    unittest.main()
