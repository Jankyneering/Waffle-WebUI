import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
COMPOSE = ROOT / "docker-compose.yml"
WORKFLOW = ROOT / ".github" / "workflows" / "webui.yml"


class ContainerPublishingTests(unittest.TestCase):
    def test_root_compose_pulls_ghcr_without_a_build(self):
        compose = COMPOSE.read_text(encoding="utf-8")
        self.assertIn(
            'image: "${WAFFLE_WEBUI_IMAGE:-ghcr.io/jankyneering/waffle-webui:latest}"',
            compose,
        )
        self.assertNotIn("build:", compose)
        self.assertIn(
            '"${WAFFLE_WEBUI_BIND_ADDRESS:-127.0.0.1}:${WAFFLE_WEBUI_PORT:-8000}:${WEBUI_PORT:-8000}"',
            compose,
        )
        self.assertIn('WEBUI_PORT: "${WEBUI_PORT:-8000}"', compose)
        self.assertIn('WEBUI_BASE_PATH: "${WEBUI_BASE_PATH:-}"', compose)
        self.assertIn("waffle-webui-data:/data", compose)
        self.assertIn("read_only: true", compose)
        self.assertIn("no-new-privileges:true", compose)
        self.assertIn('WEBUI_CHANNEL: "${WEBUI_CHANNEL:-release}"', compose)
        self.assertIn("WEBUI_ALLOWED_HOSTS", compose)

    def test_workflow_validates_before_multiarch_ghcr_publish(self):
        workflow = WORKFLOW.read_text(encoding="utf-8")
        for source in (
            "packages: write",
            "group: webui-${{ github.workflow }}-publish",
            "version_pattern='^v[0-9]+\\.[0-9]+\\.[0-9]+$'",
            "python tests/host/run_tests.py",
            "python tools/render_visual_guide.py --check-pixels",
            "mcr.microsoft.com/playwright/python:v1.66.1-noble",
            "actions/upload-artifact@v4",
            "name: visual-guide-${{ github.sha }}-${{ github.run_attempt }}",
            "python tools/render_visual_guide.py --output-dir",
            "docker/build-push-action@v6",
            "docker/setup-qemu-action@v3",
            "platform: linux/arm64",
            "platforms: linux/amd64,linux/arm64",
            "docker compose -f docker-compose.yml up --pull never -d",
            "grep -q 'Waffle POCSAG' /tmp/waffle-webui.html",
            "push: true",
            "registry: ghcr.io",
            "cache-from: type=gha,scope=waffle-webui",
            "cache-to: type=gha,scope=waffle-webui,mode=max",
            "container-smoke:",
            "      - container-smoke",
            "docker inspect --format '{{.State.Health.Status}}'",
            'tags+=("${image}:latest" "${image}:main")',
            'tags+=("${image}:nightly" "${image}:dev")',
            'tags+=("${image}:sha-${GITHUB_SHA}")',
        ):
            with self.subTest(source=source):
                self.assertIn(source, workflow)
        self.assertIn("if: ${{ github.event_name != 'pull_request' }}", workflow)
        self.assertIn("needs:", workflow)
        self.assertEqual(workflow.count("uses: docker/setup-qemu-action@v3"), 2)
        self.assertIn("WEBUI_PORT: ${{ matrix.container_port }}", workflow)
        self.assertIn("WEBUI_BASE_PATH: ${{ matrix.base_path }}", workflow)
        self.assertIn("container_port: 80", workflow)
        self.assertIn("base_path: /webui", workflow)
        self.assertLess(
            workflow.index("Install the pinned renderer"),
            workflow.index("Verify the pinned runtime"),
        )

    def test_renderer_dependency_is_pinned(self):
        requirements = (ROOT / "tools" / "requirements-visual-guide.txt").read_text(
            encoding="utf-8"
        )
        self.assertEqual(requirements.strip(), "playwright==1.66.1")


if __name__ == "__main__":
    unittest.main()
