"""RGB video-track source contract (Agent-Voice next_frame shape).

next_frame(width, height, pts, fps) -> ndarray (height, width, 3) uint8 RGB.
Placeholder-honest: static deterministic raster, no claimed reconstruction.
Renderer mode accepts only raw RGB24 frames — anything else fails closed.
Skipped wholesale where numpy is absent (core package is stdlib-only).
"""
import unittest

try:
    import numpy as np
except ImportError:  # pragma: no cover - environment dependent
    np = None

from sid_character_engine import (
    RAW_RGB_CONTENT_TYPE,
    AvatarFrame,
    GenomeError,
    build_genome,
    make_avatar_frame_source,
)

RAW = {"schema_version": "sid-character-genome/1.0",
       "sid": "did:sid:avatar-test-1", "age": 30}


def rgb_renderer(genome, width, height, frame_index):
    data = bytes((i * 7 + frame_index) % 256 for i in range(width * height * 3))
    return AvatarFrame(RAW_RGB_CONTENT_TYPE, data, width, height,
                       frame_index, False, "0" * 64, None)


@unittest.skipUnless(np is not None, "numpy not installed (extra: [video])")
class VideoSourceTests(unittest.TestCase):
    def test_placeholder_shape_dtype_and_determinism(self):
        src = make_avatar_frame_source(build_genome(RAW))
        a = src.next_frame(64, 48, pts=0, fps=30)
        b = src.next_frame(64, 48, pts=99, fps=30)  # static placeholder
        self.assertEqual(a.shape, (48, 64, 3))
        self.assertEqual(a.dtype, np.uint8)
        self.assertTrue(np.array_equal(a, b))

    def test_placeholder_is_genome_bound(self):
        a = make_avatar_frame_source(build_genome(RAW)).next_frame(32, 32, 0, 30)
        other = build_genome({**RAW, "sid": "did:sid:other-2", "age": 41})
        c = make_avatar_frame_source(other).next_frame(32, 32, 0, 30)
        self.assertFalse(np.array_equal(a, c))

    def test_callable_shape_and_bad_dims(self):
        src = make_avatar_frame_source(build_genome(RAW))
        arr = src(16, 16, 0, 30)  # plain-callable form also works
        self.assertEqual(arr.shape, (16, 16, 3))
        with self.assertRaises(GenomeError):
            src.next_frame(0, 16, 0, 30)

    def test_renderer_rgb24_passthrough_exact(self):
        src = make_avatar_frame_source(build_genome(RAW), renderer=rgb_renderer)
        arr = src.next_frame(4, 3, pts=5, fps=30)
        expected = np.array([((i * 7 + 5) % 256) for i in range(36)],
                            dtype=np.uint8).reshape(3, 4, 3)
        self.assertTrue(np.array_equal(arr, expected))

    def test_renderer_non_rgb_refused_not_faked(self):
        def png_renderer(genome, width, height, frame_index):
            return AvatarFrame("image/png", b"notpixels", width, height,
                               frame_index, False, "0" * 64, None)
        src = make_avatar_frame_source(build_genome(RAW), renderer=png_renderer)
        with self.assertRaises(GenomeError):
            src.next_frame(4, 4, 0, 30)


if __name__ == "__main__":
    unittest.main()
