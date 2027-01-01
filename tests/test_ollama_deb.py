"""klart-ollama: Ollama's release without GPU vendor libraries, checked before unpacking."""
import io
import os
from pathlib import Path
import runpy
import subprocess
import tarfile
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
O = runpy.run_path(str(ROOT / "scripts/ollama-deb"))


class OllamaPackage(unittest.TestCase):
    def test_pinned_version(self):
        self.assertRegex(O["pinned"](), r"^v\d+\.\d+\.\d+$")

    def test_only_program_and_cpu_libraries_are_kept(self):
        keep = O["keep"]
        for name in ("bin/ollama", "./bin/ollama", "lib/ollama/libggml-base.so", "lib/ollama/libggml-cpu-haswell.so",
                     "lib/ollama/vulkan/libggml-vulkan.so", "lib/ollama", "lib"):
            self.assertTrue(keep(name), name)
        for name in ("lib/ollama/cuda_v12/libcublas.so.12", "lib/ollama/cuda_v13", "lib/ollama/rocm/libhipblas.so",
                     "lib/ollama/mlx_cuda_v13/libmlx.so", "bin/other", "share/doc/x", "lib/other.so"):
            self.assertFalse(keep(name), name)

    def test_digest_comes_from_the_release_list(self):
        digest = "a" * 64
        sums = f"{'b' * 64}  ollama-darwin.tgz\n{digest}  ./ollama-linux-amd64.tar.zst\n"
        self.assertEqual(O["expected_digest"](sums), digest)
        with self.assertRaises(ValueError):
            O["expected_digest"]("nonsense ollama-linux-amd64.tar.zst\n")

    def test_build_from_a_small_release(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            archive = tmp / "release.tar"
            with tarfile.open(archive, "w") as tar:
                for name, data in (("bin/ollama", b"#!/bin/sh\n"), ("lib/ollama/libggml-cpu-x64.so", b"cpu"),
                                   ("lib/ollama/cuda_v12/libcublas.so", b"x" * 1000), ("lib/ollama/libggml-vulkan.so", b"v")):
                    info = tarfile.TarInfo(name)
                    info.size = len(data)
                    info.mode = 0o755
                    tar.addfile(info, io.BytesIO(data))
            # Stand-in for zstd: the test archive is plain tar.
            tools = tmp / "tools"
            tools.mkdir()
            (tools / "zstd").write_text('#!/bin/sh\nexec cat "$2"\n')
            (tools / "zstd").chmod(0o755)
            with patch.dict(os.environ, {"PATH": f"{tools}:{os.environ['PATH']}"}):
                deb = O["build"]("v0.40.21", tmp / "out", archive)
            listing = subprocess.run(["dpkg-deb", "-c", str(deb)], capture_output=True, text=True, check=True).stdout
            control = subprocess.run(["dpkg-deb", "-f", str(deb)], capture_output=True, text=True, check=True).stdout
        self.assertIn("./usr/lib/klart-ollama/bin/ollama", listing)
        self.assertIn("./usr/lib/klart-ollama/lib/ollama/libggml-cpu-x64.so", listing)
        self.assertNotIn("cuda", listing)
        self.assertIn("./usr/bin/ollama -> /usr/lib/klart-ollama/bin/ollama", listing)
        self.assertIn("./usr/lib/systemd/user/ollama.service", listing)
        self.assertIn(f"Version: 0.40.21-{O['REVISION']}klart", control)
        self.assertIn("libvulkan1", control)

    def test_a_changed_package_has_a_new_number(self):
        """A computer that already has this version would never get the change."""
        import hashlib
        text = (ROOT / "scripts/ollama-deb").read_text()
        inside = text[text.index("GPU_VENDOR ="):text.index("def pinned")] + text[text.index("def keep"):text.index("def fetch")]
        self.assertEqual((O["REVISION"], hashlib.sha256(inside.encode()).hexdigest()[:16]), (1, "f530eaf9b3148685"),
                         "raise REVISION in scripts/ollama-deb, and write both here")

    def test_service_listens_on_this_computer_only(self):
        self.assertIn("OLLAMA_HOST=127.0.0.1:11434", O["SERVICE"])
        self.assertNotIn("0.0.0.0", O["SERVICE"])


if __name__ == "__main__":
    unittest.main()
