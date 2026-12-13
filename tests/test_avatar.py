"""Avatar presentation surface (Access layers / Presentation).

Consumes a genome as a video-call presence track: capability flag +
frames. Honesty invariants under test: without a bound renderer,
``available`` is False and frames are labeled placeholders (never a
reconstruction); renderer frames pass through with genome provenance
bound. Presentation only — nothing here mints or alters identity.
"""
import unittest

from sid_character_engine import (
    AvatarFrame,
    GenomeError,
    avatar_capabilities,
    build_genome,
    iter_avatar_frames,
    placeholder_svg,
    render_avatar_frame,
)

RAW = {
    "schema_version": "sid-character-genome/1.0",
    "sid": "did:sid:avatar-test-1",
    "age": 30,
}


class FakeRenderer:
    """Stand-in for a future licensed reconstruction renderer."""

    content_type = "image/png"

    def __call__(self, genome, width, height, frame_index):
        return AvatarFrame(
            content_type="image/png",
            data=b"\x89PNG-fake",
            width=width, height=height, frame_index=frame_index,
            placeholder=False, genome_hash="0" * 64, manifest_hash=None,
        )


class CapabilityTests(unittest.TestCase):
    def test_no_renderer_means_rendering_unavailable(self):
        caps = avatar_capabilities(build_genome(RAW))
        self.assertFalse(caps["available"])          # no real rendering
        self.assertTrue(caps["placeholder_available"])
        self.assertTrue(caps["placeholder"])
        self.assertEqual(caps["mode"], "placeholder-static")
        self.assertEqual(caps["content_types"], ["image/svg+xml"])
        self.assertFalse(caps["reconstruction"])
        self.assertTrue(caps["frames"] and caps["stream"])

    def test_bound_renderer_flips_capability(self):
        caps = avatar_capabilities(build_genome(RAW), renderer=FakeRenderer())
        self.assertTrue(caps["available"])
        self.assertFalse(caps["placeholder"])
        self.assertEqual(caps["mode"], "renderer")
        self.assertEqual(caps["content_types"], ["image/png"])


class PlaceholderTests(unittest.TestCase):
    def test_deterministic_and_genome_bound(self):
        g = build_genome(RAW)
        f1 = render_avatar_frame(g)
        f2 = render_avatar_frame(g)
        self.assertEqual(f1.data, f2.data)
        self.assertTrue(f1.placeholder)
        self.assertEqual(f1.content_type, "image/svg+xml")
        self.assertEqual(f1.genome_hash, g.genome_hash)
        self.assertEqual(f1.manifest_hash, g.manifest_hash)
        self.assertIn("PLACEHOLDER", f1.text)
        self.assertIn("did:sid:avatar-test-1", f1.text)

    def test_different_genome_different_frame(self):
        other = build_genome({**RAW, "sid": "did:sid:someone-else-2"})
        self.assertNotEqual(render_avatar_frame(build_genome(RAW)).data,
                            render_avatar_frame(other).data)

    def test_svg_escapes_sid(self):
        svg = placeholder_svg({"schema_version": "sid-character-genome/1.0",
                               "sid": "x<script>alert(1)</script>"})
        self.assertNotIn("<script>", svg)
        self.assertIn("&lt;script&gt;", svg)

    def test_tampered_stamped_genome_refused(self):
        g = build_genome(RAW).to_dict()
        g["age"] = 99  # breaks manifest_hash
        with self.assertRaises(GenomeError):
            render_avatar_frame(g)


class FrameStreamTests(unittest.TestCase):
    def test_iter_frames_count_and_indices(self):
        frames = list(iter_avatar_frames(build_genome(RAW), 3))
        self.assertEqual([f.frame_index for f in frames], [0, 1, 2])
        self.assertTrue(all(f.placeholder for f in frames))

    def test_renderer_frames_pass_through_with_provenance_bound(self):
        g = build_genome(RAW)
        frame = render_avatar_frame(g, 64, 48, 7, renderer=FakeRenderer())
        self.assertFalse(frame.placeholder)
        self.assertEqual(frame.content_type, "image/png")
        self.assertEqual((frame.width, frame.height, frame.frame_index), (64, 48, 7))
        self.assertEqual(frame.genome_hash, g.genome_hash)   # rebound, not renderer's "0"*64
        self.assertEqual(frame.manifest_hash, g.manifest_hash)

    def test_bad_renderer_return_refused(self):
        with self.assertRaises(GenomeError):
            render_avatar_frame(build_genome(RAW), renderer=lambda *a: b"raw")


if __name__ == "__main__":
    unittest.main()
