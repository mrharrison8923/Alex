.PHONY: all install run run-html run-sphinx terminal clean

all: install

install:
	sudo apt update
	sudo apt install -y python3-pyqt5
	@echo "✅ Залежності встановлено!"

run:
	python3 app.py

run-html:
	xdg-open index.html

run-sphinx:
	python3 sphinx_app.py

terminal:
	./interface.sh

clean:
	rm -rf __pycache__ *.pyc
	@echo "🧹 Чисто!"
