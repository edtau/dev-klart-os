.PHONY: test iso boot lint
# unittest -b hides output from passing tests, so test doubles never print PASS or METRIC lines
# into a CI log, and without GITHUB_STEP_SUMMARY they cannot add to the job summary either.
test:
	node tests/contracts.cjs
	node scripts/whitepaper.cjs --check
	env -u GITHUB_STEP_SUMMARY python3 -B -m unittest discover -s tests -v -b
	bash -n scripts/build
	bash -n scripts/check-iso
	bash -n scripts/publish-iso
	bash -n scripts/publish-channel
	bash -n scripts/setup-signing
	bash -n scripts/sign-checksum
	bash -n scripts/latest-iso
	bash -n scripts/fetch-iso
	sh -n live/config/includes.chroot/etc/profile.d/klart.sh
	sh -n live/config/includes.chroot/etc/xdg/labwc/autostart
	sh -n live/config/hooks/normal/9100-klart-start.hook.chroot
	sh -n live/config/hooks/normal/9200-klart-smal.hook.chroot

iso: test
	mkdir -p dist .cache/ollama .cache/codium
	test -z "$$(ls -A dist)" || { echo "Move previous output out of dist/ first"; exit 1; }
	docker run --rm --privileged --platform linux/amd64 \
	  -v "$(CURDIR)/live:/src/live:ro" -v "$(CURDIR)/scripts:/src/scripts:ro" \
	  -v "$(CURDIR)/applications:/src/applications:ro" -v "$(CURDIR)/desktop:/src/desktop:ro" -v "$(CURDIR)/packaging:/src/packaging:ro" -v "$(CURDIR)/vendor:/src/vendor:ro" \
	  -v "$(CURDIR)/docs:/src/docs:ro" -v "$(CURDIR)/README.md:/src/README.md:ro" \
	  -v "$(CURDIR)/.cache/ollama:/src/.cache/ollama" -v "$(CURDIR)/.cache/codium:/src/.cache/codium" -v "$(CURDIR)/dist:/out" -e REVISION="$$(git rev-parse HEAD)" -e KLART_BUILD="$${KLART_BUILD:-}" \
	  debian:trixie bash /src/scripts/build

.PHONY: install-test disk-test
boot:
	python3 scripts/vm live
install-test:
	python3 scripts/vm install
disk-test:
	python3 scripts/vm disk

include cloud/targets.mk

.PHONY: desktop-deb
desktop-deb:
	python3 scripts/desktop-deb

# Python without a .py ending is listed by hand. Ruff is not in CI: run this before a commit.
SCRIPTS = scripts/install-smoke scripts/smoke scripts/cloud scripts/ollama-deb scripts/desktop-deb \
  scripts/codium-deb scripts/make-wallpaper-packs scripts/licenses scripts/inventory scripts/check-photos packaging/klart-update packaging/klart-program \
  packaging/klart-install packaging/klart-ai packaging/klart-spela packaging/klart-matning packaging/emu packaging/flutter/klart-flutter \
  live/config/includes.chroot/usr/local/bin/klart
lint:
	ruff check --select F,E9,B904 desktop tests packaging/flow $(SCRIPTS)
