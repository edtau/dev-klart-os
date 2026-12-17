.PHONY: test iso boot
test:
	python3 -B -m unittest discover -s tests -v
	bash -n scripts/build
	bash -n scripts/check-iso
	sh -n live/config/includes.chroot/etc/profile.d/klart.sh
	sh -n live/config/includes.chroot/etc/xdg/labwc/autostart

iso: test
	mkdir -p dist
	test -z "$(ls -A dist)" || { echo "Move previous output out of dist/ first"; exit 1; }
	docker run --rm --privileged --platform linux/amd64 \
	  -v "$(CURDIR)/live:/src/live:ro" -v "$(CURDIR)/scripts:/src/scripts:ro" \
	  -v "$(CURDIR)/dist:/out" -e REVISION="$$(git rev-parse HEAD)" \
	  debian:trixie bash /src/scripts/build

boot:
	qemu-system-x86_64 -m 4096 -smp 2 -machine accel=kvm:tcg -device virtio-vga \
	  -nic none -boot d -cdrom dist/klart-os-trixie-amd64.iso
