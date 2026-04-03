CC          = gcc
CFLAGS      = -O2 -Wall -Wextra
INSTALL_DIR = $(HOME)/.local/bin

# Override at make time:  make PROJECT_DIR=/some/other/path
PROJECT_DIR = /home/axa230262/programs/slurm-analyzer

.PHONY: all install install-shell clean

all: sla

sla: sla.c
	$(CC) $(CFLAGS) -DSLA_PROJECT_DIR='"$(PROJECT_DIR)"' -o sla sla.c
	@echo "Built: bin/sla  (project=$(PROJECT_DIR))"

install: sla
	@mkdir -p $(INSTALL_DIR)
	install -m 755 sla $(INSTALL_DIR)/sla
	@echo ""
	@echo "Installed: $(INSTALL_DIR)/sla"
	@echo "Make sure $(INSTALL_DIR) is on your PATH:"
	@echo '  echo '\''export PATH="$$HOME/.local/bin:$$PATH"'\'' >> ~/.bashrc && source ~/.bashrc'

# Alternative: install the shell script (bin/sla) instead of compiled binary
install-shell:
	@mkdir -p $(INSTALL_DIR)
	install -m 755 sla $(INSTALL_DIR)/sla
	@echo "Installed shell wrapper: $(INSTALL_DIR)/sla"

clean:
	rm -f sla
