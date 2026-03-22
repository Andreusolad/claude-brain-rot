.PHONY: install run stop uninstall

install:
	@bash install.sh

run:
	@source .venv/bin/activate && python brain_rot.py

stop:
	@pkill -f brain_rot.py || echo "No estaba corriendo"

uninstall:
	@bash uninstall.sh
