# Installation

Use the release `.img.gz` for a fresh microSD card. Flashing replaces the contents of the selected card. Verify the checksum, write the image with an image writer, then put it in the Duo Lite. The first boot prepares the writable data partition; the OS root remains immutable.

OpenABL must be installed on the handheld. Choose **Retroid Pocket Duo Lite** as the device tree. Enter Wi-Fi using the on-device keyboard. ROMs, saves, settings and update downloads live on the writable data partition.

## SD-only distribution

This trial assumes a working external SD boot setup. It never installs or modifies the Android bootloader or internal storage. See [Windows SD setup](INSTALL-WINDOWS-KO.md).

## Recovery

After an update, choose **Previous version** in BananaOS or the recovery entry in OpenABL. These select the other root slot without replacing games or saves. If neither OS starts, a spare freshly written card can boot independently of the failed card.
