# SPDX-License-Identifier: 0BSD
TARGET := duo_psp_qa_witness
OBJS := main.o
CFLAGS := -std=gnu11 -O2 -G0 -Wall -Wextra -Werror
EXTRA_TARGETS := EBOOT.PBP
PSP_EBOOT_TITLE := Duo PSP QA Witness
BUILD_PRX := 1

PSPSDK := $(shell psp-config --pspsdk-path)
ifeq ($(PSPSDK),)
$(error PSPDEV SDK missing: put the pinned PSPDEV bin directory on PATH)
endif
include $(PSPSDK)/lib/build.mak
