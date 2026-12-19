.PHONY: test iso boot
test:
	node tests/contracts.cjs
	node scripts/whitepaper.cjs --check
	python3 -B -m unittest discover -s tests -v
	bash -n scripts/build
	bash -n scripts/check-iso
	bash -n scripts/publish-iso
	bash -n scripts/publish-channel
	bash -n scripts/setup-signing
	bash -n scripts/sign-checksum
	bash -n scripts/fetch-iso
	sh -n live/config/includes.chroot/etc/profile.d/klart.sh
	sh -n live/config/includes.chroot/etc/xdg/labwc/autostart

iso: test
	mkdir -p dist
	test -z "$$(ls -A dist)" || { echo "Move previous output out of dist/ first"; exit 1; }
	docker run --rm --privileged --platform linux/amd64 \
	  -v "$(CURDIR)/live:/src/live:ro" -v "$(CURDIR)/scripts:/src/scripts:ro" \
	  -v "$(CURDIR)/applications:/src/applications:ro" -v "$(CURDIR)/desktop:/src/desktop:ro" -v "$(CURDIR)/packaging:/src/packaging:ro" -v "$(CURDIR)/vendor:/src/vendor:ro" \
	  -v "$(CURDIR)/dist:/out" -e REVISION="$$(git rev-parse HEAD)" \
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
