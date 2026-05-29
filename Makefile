# sysguard — build/deploy helpers
#
#   make check                 # syntax + smoke test locally
#   make deploy HOST=user@host # rsync to remote /tmp and run install.sh via ssh
#   make tarball               # build sysguard.tar.gz for manual scp

PKG     := sysguard
REMOTE_TMP := /tmp/sysguard

.PHONY: check tarball deploy clean

check:
	python3 -m compileall -q sysguard
	@echo "syntax OK"

tarball:
	tar czf $(PKG).tar.gz sysguard etc install.sh README.md
	@echo "built $(PKG).tar.gz"

deploy:
ifndef HOST
	$(error set HOST, e.g. make deploy HOST=user@server)
endif
	rsync -az --delete \
		--exclude '__pycache__' --exclude '*.pyc' \
		sysguard etc install.sh README.md \
		$(HOST):$(REMOTE_TMP)/
	@echo ">> files copied to $(HOST):$(REMOTE_TMP)"
	@echo ">> running installer (needs sudo on remote)"
	ssh -t $(HOST) "sudo sh $(REMOTE_TMP)/install.sh"

clean:
	rm -f $(PKG).tar.gz
	find sysguard -name __pycache__ -type d -prune -exec rm -rf {} +
