.PHONY: cloud-start cloud-install cloud-boot cloud-stop cloud-status cloud-reset cloud-refresh
cloud-start:
	python3 scripts/cloud live
cloud-install:
	python3 scripts/cloud install
cloud-boot:
	python3 scripts/cloud disk
cloud-stop:
	python3 scripts/cloud stop
cloud-status:
	python3 scripts/cloud status
cloud-reset:
	python3 scripts/cloud reset
cloud-refresh:
	python3 scripts/cloud refresh
