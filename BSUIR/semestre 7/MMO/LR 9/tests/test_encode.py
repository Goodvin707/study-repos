import unittest

from lab.data import encode_tokens


class EncodeTests(unittest.TestCase):
    def test_pad_keeps_start_token(self):
        vocab = {"good": 4}
        sequence = encode_tokens(["good"], vocab, maxlen=4)
        self.assertEqual(sequence, [0, 0, 1, 4])

    def test_truncation_keeps_tail(self):
        vocab = {"a": 4, "b": 5, "c": 6, "d": 7}
        sequence = encode_tokens(["a", "b", "c", "d"], vocab, maxlen=3)
        self.assertEqual(sequence, [5, 6, 7])

    def test_unknown_word_is_oov(self):
        sequence = encode_tokens(["nope"], {}, maxlen=2)
        self.assertEqual(sequence, [1, 2])


if __name__ == "__main__":
    unittest.main()
