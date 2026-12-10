# fault_desk — local evidence desk for broadcast kit (token-free).
.PHONY: setup run test clean verify-ui doctor smoke pilot-uat
setup:
	@bash scripts/run.sh setup
run:
	@bash scripts/run.sh run
test:
	@bash scripts/run.sh test
clean:
	@bash scripts/run.sh clean
verify-ui:
	@bash scripts/run.sh verify-ui
doctor:
	@bash scripts/doctor.sh
smoke:
	@bash scripts/smoke_block3.sh
pilot-uat:
	@bash scripts/pilot_uat.sh